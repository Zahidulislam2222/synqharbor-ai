"""Help assistant: grounded, read-only, tenant-scoped, bounded and switchable."""
import json
import secrets
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from checks import expect
from fastapi.testclient import TestClient
from pydantic import BaseModel, SecretStr

from app.assistant import load_knowledge, retrieve
from app.database import migrate
from app.main import create_app
from app.provider_errors import AgentFailure
from app.settings import Settings

ORIGIN = "http://testserver"
PREFIX = "/api/v1"
PASSWORD = secrets.token_urlsafe(18)  # generated per run; never a stored credential
PAGES = Path(__file__).resolve().parents[2] / "src" / "content" / "pages.json"


class FakeModel:
    """Records what the model would see and returns a scripted reply."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.reply: dict[str, Any] | None = None
        self.fail = False
        self.gate: threading.Event | None = None

    def generate(self, model: str, system: str, data: dict[str, Any], schema: type[BaseModel]) -> str:
        self.calls.append(data)
        if self.gate:
            self.gate.wait(120)  # released by the test; generous so a loaded machine cannot time it out
        if self.fail:
            raise AgentFailure("inference_unavailable")
        sources = [s["id"] for s in data["public_sources"]][:1]
        return json.dumps(self.reply or {"answer": "I am an AI assistant. Here is what the docs say.",
                                         "sources": sources + ["invented#9"], "next_step": None,
                                         "escalate": False})


@pytest.fixture
def clients() -> Iterator[Callable[..., tuple[Any, FakeModel]]]:
    built: list[Any] = []

    def factory(**overrides: Any) -> tuple[Any, FakeModel]:
        model = FakeModel()
        values: dict[str, Any] = dict(
            _env_file=None, database_url=SecretStr("sqlite://"),
            session_secret=SecretStr(secrets.token_urlsafe(48)), public_origin=ORIGIN, secure_cookies=False,
            cookie_name="test-session", session_rate_limit=1000, auth_rate_limit=1000, write_rate_limit=1000,
            assistant_enabled=True, assistant_model="local-help", assistant_knowledge=PAGES,
            assistant_rate_limit=1000, assistant_visitor_rate_limit=1000)
        values.update(overrides)
        app = create_app(Settings(**values), provider=model)
        migrate(app.state.engine)
        built.append(app)
        return app, model

    yield factory
    for app in built:
        app.state.engine.dispose()


def csrf(client: TestClient) -> dict[str, str]:
    return {"Origin": ORIGIN, "X-CSRF-Token": client.get(PREFIX + "/auth/session").json()["csrf"]}


def ask(client: TestClient, message: str, **extra: Any) -> Any:
    return client.post(PREFIX + "/assistant/ask", headers=csrf(client), json={"message": message, **extra})


def register(client: TestClient, email: str) -> None:
    result = client.post(PREFIX + "/auth/register", headers=csrf(client),
                         json={"name": "Person", "email": email, "password": PASSWORD})
    expect(result.status_code == 201, result.text)


def test_knowledge_is_the_public_site_content() -> None:
    sections = load_knowledge(PAGES)
    expect(len(sections) > 20 and all(s.path.startswith("/") and s.path.endswith("/") for s in sections))
    found = retrieve(sections, "How are passwords stored?", 4, 6000)
    expect(found and any("password" in s.text.lower() for s in found), str([s.id for s in found]))
    expect(retrieve(sections, "the and for", 4, 6000) == [], "stopwords alone retrieve nothing")


def test_visitor_answer_cites_only_provided_sources(clients: Callable[..., Any]) -> None:
    app, model = clients()
    with TestClient(app) as client:
        result = ask(client, "How are passwords stored?")
        expect(result.status_code == 200, result.text)
        body = result.json()
        expect(body["ai"] is True and body["contact_path"] == "/contact/")
        provided = {s["id"] for s in model.calls[0]["public_sources"]}
        expect(body["sources"] and all(s["id"] in provided for s in body["sources"]), "invented ids dropped")
        expect("your_account" not in model.calls[0] and model.calls[0]["signed_in"] is False)


def test_member_state_is_own_and_membership_checked(clients: Callable[..., Any]) -> None:
    app, model = clients()
    with TestClient(app) as owner, TestClient(app) as other:
        register(owner, "owner@example.com")
        register(other, "other@example.com")
        mine = owner.post(PREFIX + "/workspaces", headers=csrf(owner), json={"name": "Mine"}).json()["id"]
        theirs = other.post(PREFIX + "/workspaces", headers=csrf(other), json={"name": "Theirs"}).json()["id"]
        expect(ask(owner, "What is my task status?", workspace_id=mine).status_code == 200)
        state = model.calls[-1]["your_account"]
        expect([w["name"] for w in state["workspaces"]] == ["Mine"] and state["selected_workspace"] == mine)
        expect(ask(owner, "What is my task status?", workspace_id=theirs).status_code == 200)
        state = model.calls[-1]["your_account"]
        expect("selected_workspace" not in state and "recent_tasks" not in state, "another tenant is never read")


def test_disabled_unavailable_busy_and_bounds(clients: Callable[..., Any]) -> None:
    app, _ = clients(assistant_enabled=False)
    with TestClient(app) as client:
        expect(client.get(PREFIX + "/assistant").json()["enabled"] is False)
        expect(ask(client, "hello").status_code == 503)
    app, model = clients()
    with TestClient(app) as client:
        model.fail = True
        result = ask(client, "How are passwords stored?")
        expect(result.status_code == 503 and result.json()["detail"]["code"] == "assistant_unavailable")
        expect(ask(client, "x" * 1001).status_code == 422, "message bound")
        expect(ask(client, "hi", history=[{"role": "user", "content": "a"}] * 7).status_code == 422, "history bound")
        expect(ask(client, "hi", history=[{"role": "system", "content": "a"}]).status_code == 422, "no system turns")
        expect(client.post(PREFIX + "/assistant/ask", json={"message": "hi"}).status_code in (401, 403), "CSRF")
    app, model = clients()
    model.gate = threading.Event()
    with TestClient(app) as first, TestClient(app) as second:
        headers = csrf(first)
        holder = threading.Thread(target=lambda: first.post(PREFIX + "/assistant/ask", headers=headers,
                                                            json={"message": "passwords"}))
        holder.start()
        deadline = time.monotonic() + 120
        while not model.calls and time.monotonic() < deadline:
            threading.Event().wait(0.05)
        expect(bool(model.calls), "the first question reached the model")
        busy = ask(second, "passwords")
        model.gate.set()
        holder.join()
        expect(busy.status_code == 503 and busy.json()["detail"]["code"] == "assistant_busy", busy.text)


def test_rate_limit_per_visitor(clients: Callable[..., Any]) -> None:
    app, _ = clients(assistant_rate_limit=2)
    with TestClient(app) as client:
        codes = [ask(client, "passwords").status_code for _ in range(3)]
        expect(codes == [200, 200, 429], str(codes))


def test_bad_knowledge_disables_only_the_assistant(clients: Callable[..., Any], tmp_path: Path) -> None:
    app, _ = clients(assistant_knowledge=tmp_path / "missing.json")
    with TestClient(app) as client:
        expect(client.get(PREFIX + "/health").status_code == 200, "the API still starts")
        expect(client.get(PREFIX + "/assistant").json()["enabled"] is False)
        expect(ask(client, "passwords").json()["detail"]["code"] == "assistant_disabled")


def test_schema_violating_model_output_is_unavailable_not_a_crash(clients: Callable[..., Any]) -> None:
    app, model = clients()
    model.reply = {"answer": "", "sources": [], "unexpected": True}
    with TestClient(app) as client:
        result = ask(client, "How are passwords stored?")
        expect(result.status_code == 503 and result.json()["detail"]["code"] == "assistant_unavailable", result.text)
        model.reply = None
        expect(ask(client, "How are passwords stored?").status_code == 200, "the slot was released")


def test_shared_budget_caps_rotating_visitors_but_not_members(clients: Callable[..., Any]) -> None:
    app, _ = clients(assistant_visitor_rate_limit=2)
    codes = []
    for _ in range(3):
        with TestClient(app) as fresh_visitor:
            codes.append(ask(fresh_visitor, "passwords").status_code)
    expect(codes == [200, 200, 429], str(codes))
    with TestClient(app) as signed_in:
        register(signed_in, "member@example.com")
        expect(ask(signed_in, "passwords").status_code == 200, "visitor traffic cannot lock members out")


def test_assistant_limits_must_be_positive() -> None:
    for name in ("assistant_concurrency", "assistant_timeout", "assistant_tokens"):
        try:
            Settings(_env_file=None, database_url=SecretStr("sqlite://"),
                     session_secret=SecretStr(secrets.token_urlsafe(48)), public_origin=ORIGIN, **{name: 0})
        except ValueError:
            continue
        raise AssertionError(name + " accepted 0")


def test_contact_items_are_part_of_the_knowledge() -> None:
    joined = " ".join(s.text for s in load_knowledge(PAGES)).lower()
    expect("rooms for shared context" in joined, "section items are included")
