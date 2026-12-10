"""Read-only help assistant (ASSIST-01 first release).

Answers come from two sources only: the versioned public site content (the same
file the website is built from) and, for a signed-in user, that user's own
workspaces and recent task/run state, read under the database tenant policy.
The assistant never writes, approves or runs anything: a suggested action only
names an existing control. It runs on the local model route, so no visitor or
member text leaves the host. Model output is validated and every cited source
must be one that was actually provided.
"""
import json
import logging
import re
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, NoReturn

from fastapi import Depends, FastAPI, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AgentRun, LoginSession, Membership, Task, User, Workspace
from .provider import OllamaProvider, Provider
from .provider_errors import AgentFailure
from .schemas import AssistantQuestion
from .security import token_hash
from .settings import Settings

# Output bounds are part of the reply contract; input bounds live in schemas.py.
ANSWER_MAX = 1500
NEXT_STEP_MAX = 300
SOURCES_MAX = 4
WORD = re.compile(r"[a-z0-9][a-z0-9-]{2,}")
STOPWORDS = frozenset(
    "the and for are you your with this that what how can does from have not into about which when "
    "who why will would should there their them they its it's was were been being our out use using "
    "get got any all may also just than then more most some such only very".split())


class AssistantReply(BaseModel):
    """What the model must return; extra keys are rejected."""
    model_config = ConfigDict(extra="forbid")
    answer: str = Field(min_length=1, max_length=ANSWER_MAX)
    sources: list[str] = Field(default_factory=list, max_length=SOURCES_MAX)
    next_step: str | None = Field(default=None, max_length=NEXT_STEP_MAX)
    escalate: bool = False


class AssistantContent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    system: str = Field(min_length=1)
    contact_path: str = Field(pattern=r"^/[a-z0-9/-]*$")


@dataclass(frozen=True)
class Section:
    id: str
    title: str
    path: str
    text: str
    words: frozenset[str]


def terms(text: str) -> list[str]:
    return [w for w in WORD.findall(text.lower()) if w not in STOPWORDS]


def load_knowledge(path: Path) -> list[Section]:
    """Sections of the public site content (src/content/pages.json format)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    pages = data if isinstance(data, list) else data.get("pages", data)
    entries = pages.values() if isinstance(pages, dict) else pages
    sections: list[Section] = []
    for page in entries:
        if not isinstance(page, dict) or "slug" not in page:
            continue
        slug, label = str(page["slug"]), str(page.get("label", page["slug"]))
        path_text = "/" + slug.strip("/") + "/"
        intro = " ".join(str(page.get(k, "")) for k in ("title", "accent", "description"))
        parts = [(label, intro)] + [
            (label + ": " + str(s.get("title", "")),
             " ".join([str(s.get("body", ""))] + [str(item) for item in s.get("items", []) or []]))
            for s in page.get("sections", []) if isinstance(s, dict)]
        for index, (title, text) in enumerate(parts):
            if text.strip():
                sections.append(Section(id=slug + "#" + str(index), title=title, path=path_text,
                                        text=text.strip(), words=frozenset(terms(title + " " + text))))
    if not sections:
        raise ValueError("Assistant knowledge file has no sections")
    return sections


def retrieve(sections: list[Section], question: str, limit: int, budget: int) -> list[Section]:
    """Keyword overlap ranking; small, versioned corpus, so no index service is needed."""
    query = set(terms(question))
    if not query:
        return []
    scored = []
    for position, section in enumerate(sections):
        title_words = set(terms(section.title))
        score = sum(2 if word in title_words else 1 for word in query if word in section.words)
        if score:
            scored.append((-score, position, section))
    chosen, used = [], 0
    for _, _, section in sorted(scored)[:limit]:
        if used + len(section.text) > budget:
            break
        chosen.append(section)
        used += len(section.text)
    return chosen


def member_state(db: Session, user: User, workspace_id: str | None, limit: int) -> dict[str, Any]:
    """The asking user's own state. Membership is checked here and by row-level security."""
    rows = db.execute(select(Workspace.id, Workspace.name, Membership.role).join(Membership)
                      .where(Membership.user_id == user.id).order_by(Workspace.created_at).limit(limit)).all()
    state: dict[str, Any] = {"name": user.name, "two_step_sign_in": user.mfa_enabled_at is not None,
                             "workspaces": [{"id": w, "name": n, "role": r} for w, n, r in rows]}
    if workspace_id and db.get(Membership, (workspace_id, user.id)) is not None:
        tasks = db.execute(select(Task.id, Task.title, Task.status).where(Task.workspace_id == workspace_id)
                           .order_by(Task.created_at.desc()).limit(limit)).all()
        runs = db.execute(select(AgentRun.task_id, AgentRun.mode, AgentRun.status, AgentRun.error_code)
                          .where(AgentRun.workspace_id == workspace_id)
                          .order_by(AgentRun.created_at.desc()).limit(limit)).all()
        state["selected_workspace"] = workspace_id
        state["recent_tasks"] = [{"id": i, "title": t, "status": s} for i, t, s in tasks]
        state["recent_runs"] = [{"task_id": t, "mode": m, "status": s, "error": e} for t, m, s, e in runs]
    return state


def load_content(settings: Settings) -> AssistantContent:
    return AssistantContent.model_validate_json((settings.data_directory / "assistant.json").read_text())


def install_assistant_routes(app: FastAPI, config: Settings, database: Callable[[], Iterator[Session]],
                             session_record: Callable[[Request, Session], LoginSession],
                             throttle: Callable[[str, int], None], reject: Callable[[int, str], NoReturn],
                             bind_tenant: Callable[..., None], provider: Provider | None) -> None:
    prefix = config.api_prefix
    content = load_content(config)
    knowledge: list[Section] = []
    if config.assistant_enabled and config.assistant_knowledge:
        try:
            knowledge = load_knowledge(config.assistant_knowledge)
        except (OSError, ValueError):
            # The assistant is optional: a bad knowledge file disables it, never the API.
            logging.getLogger(__name__).error("assistant knowledge unavailable; assistant disabled")
    # Short answers with a tighter per-read timeout bound how long one answer holds the model.
    model = provider or OllamaProvider(config.model_copy(update={
        "inference_tokens": config.assistant_tokens, "inference_timeout": config.assistant_timeout}))
    # A test stand-in is qualified by construction; the local route needs a pinned model digest.
    qualified = provider is not None or (config.assistant_model or "") in config.model_digests
    available = bool(knowledge and config.assistant_model and qualified)
    # Inference is slow and shared with the worker: bound concurrent answers, refuse the rest.
    slots = threading.BoundedSemaphore(config.assistant_concurrency)

    @app.get(prefix + "/assistant")
    def assistant_status() -> dict[str, Any]:
        return {"enabled": available, "contact_path": content.contact_path}

    @app.post(prefix + "/assistant/ask")
    def ask(payload: AssistantQuestion, request: Request,
            db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, Any]:
        if not available or not config.assistant_model:
            reject(503, "assistant_disabled")
        session = session_record(request, db)  # anonymous visitors hold a session too; CSRF checked
        user = db.get(User, session.user_id) if session.user_id else None
        who = ("user:" + user.id) if user else ("visitor:" + token_hash(request.cookies.get(config.cookie_name, "")))
        if user is None:
            # Visitors can obtain new cookies, so they also share one budget. Members are
            # excluded from it: visitor traffic must not lock signed-in users out.
            throttle("assistant:visitors", config.assistant_visitor_rate_limit)
        throttle("assistant:" + who, config.assistant_rate_limit)
        question = payload.message
        recent = [turn.content for turn in payload.history if turn.role == "user"][-2:]
        found = retrieve(knowledge, " ".join(recent + [question]), config.assistant_sections,
                         config.assistant_context_chars)
        data: dict[str, Any] = {
            "question": question,
            "conversation": [turn.model_dump() for turn in payload.history],
            "public_sources": [{"id": s.id, "title": s.title, "text": s.text} for s in found],
            "signed_in": user is not None,
        }
        if user:
            bind_tenant(db, user_id=user.id)
            data["your_account"] = member_state(db, user, payload.workspace_id, config.assistant_state_items)
        # End the read transaction before the slow model call; nothing is written afterwards.
        db.commit()
        if not slots.acquire(blocking=False):
            reject(503, "assistant_busy")
        try:
            raw = model.generate(config.assistant_model, content.system, data, AssistantReply)
            reply = AssistantReply.model_validate_json(raw)
        except (AgentFailure, ValidationError):
            reject(503, "assistant_unavailable")
        finally:
            slots.release()
        by_id = {s.id: s for s in found}
        cited = [by_id[i] for i in dict.fromkeys(reply.sources) if i in by_id]
        return {"ai": True, "answer": reply.answer, "next_step": reply.next_step,
                "escalate": reply.escalate or not found and user is None,
                "contact_path": content.contact_path,
                "sources": [{"id": s.id, "title": s.title, "path": s.path} for s in cited]}
