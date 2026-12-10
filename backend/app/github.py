"""GitHub delivery target: an approved patch becomes a review branch and a pull request.

The connector never writes to the target branch. Each release intent owns one branch,
``<prefix><intent id>``, created atomically from a commit whose single parent is the
snapshot commit the run was built and approved against. Creating that ref is the only
content write; failures before it leave nothing a person can see (unreferenced Git
objects are garbage-collected by GitHub). The pull request is the review handle for
that branch and is opened (idempotently) after the branch is verified, including during
reconciliation of an uncertain release.

Reconciliation never writes content: it finds the intent's branch and proves its commit
has the approved parent, touches only approved file paths and holds exactly the approved
bytes (each in-scope blob is read back and compared byte for byte).

Limits: the target branch can still advance between the precondition check and branch
creation (GitHub has no compare-and-create across refs); the pull request then shows the
difference and merging stays a human decision on GitHub. Repositories whose recursive tree
GitHub truncates are refused (``repository_context_limit``).
"""
from __future__ import annotations

import asyncio
import base64
import datetime as dt
import hashlib
import hmac
import json
import re
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Request
from sqlalchemy import Engine

from .provider_errors import AgentFailure
from .security import token_hash
from .settings import GitHubTarget, Settings

INTENT = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
# Protocol constants of the GitHub REST API and of this service's receipt contract.
API_VERSION = "2022-11-28"
USER_AGENT = "SynqHarbor-connector"
RECEIPT_TARGET = "github_test_repository"


class NotSent(AgentFailure):
    """The request never reached GitHub, so it cannot have changed anything there."""


def valid_signature(secret: str, body: bytes, header: str) -> bool:
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), header.encode())


@lru_cache(maxsize=4)
def pull_text(path: Path) -> dict[str, str]:
    data = json.loads((path / "github.json").read_text(encoding="utf-8"))
    if set(data) != {"pull_title", "pull_body"} or not all(isinstance(v, str) and v for v in data.values()):
        raise ValueError("github.json must define pull_title and pull_body")
    sample = {"intent": "i", "short": "s", "content_hash": "h"}
    try:
        for value in data.values():
            value.format(**sample)  # only the documented placeholders
    except (KeyError, IndexError, ValueError) as exc:
        raise ValueError("github.json uses an unknown placeholder") from exc
    return {k: str(v) for k, v in data.items()}


class GitHubRepository:
    def __init__(self, settings: Settings, name: str, client: httpx.Client | None = None) -> None:
        target: GitHubTarget | None = settings.github_targets.get(name)
        if target is None or settings.github_token is None:
            raise AgentFailure("repository_unavailable")
        self.settings, self.name, self.target = settings, name, target
        self.client = client
        try:
            # Checked before any write, so a broken text file can never strand a branch.
            self.text = pull_text(settings.data_directory)
        except (OSError, ValueError) as exc:
            raise AgentFailure("repository_unavailable") from exc
        self.deadline = 0.0

    # -- transport ---------------------------------------------------------------
    def request(self, method: str, path: str, json: dict[str, Any] | None = None,
                params: dict[str, str] | None = None, *, allow: tuple[int, ...] = ()) -> httpx.Response:
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise NotSent("repository_timeout")
        token = self.settings.github_token
        if token is None:
            raise NotSent("repository_unavailable")
        headers = {"Authorization": "Bearer " + token.get_secret_value(),
                   "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": API_VERSION,
                   "User-Agent": USER_AGENT}
        url = self.settings.github_api_url + "/repos/" + self.target.repository + path
        client = self.client or httpx.Client(follow_redirects=False)
        try:
            # httpx bounds each phase (connect, write, each read) by this value; the
            # operation deadline is checked again before every request.
            response = client.request(method, url, json=json, params=params, headers=headers,
                                      timeout=min(self.settings.github_timeout, remaining))
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise NotSent("repository_unavailable") from exc
        except httpx.TimeoutException as exc:
            raise AgentFailure("repository_timeout") from exc
        except httpx.HTTPError as exc:
            raise AgentFailure("repository_unavailable") from exc
        finally:
            if self.client is None:
                client.close()
        status = response.status_code
        if status in allow or response.is_success:
            return response
        if status == 429 or (status == 403 and (response.headers.get("x-ratelimit-remaining") == "0"
                                                or "retry-after" in response.headers)):
            raise AgentFailure("repository_rate_limited")
        if status in {401, 403}:
            raise AgentFailure("repository_permission_revoked")
        if status == 404:
            raise AgentFailure("repository_unavailable")
        if status >= 500:
            raise AgentFailure("repository_timeout")
        raise AgentFailure("repository_rejected")

    def start(self) -> None:
        self.deadline = time.monotonic() + self.settings.github_operation_seconds

    # -- reads -------------------------------------------------------------------
    def head(self, branch: str) -> str | None:
        response = self.request("GET", "/git/ref/heads/" + branch, allow=(404,))
        if response.status_code == 404:
            return None
        data = response.json()
        if data.get("object", {}).get("type") != "commit":
            raise AgentFailure("repository_unavailable")
        return str(data["object"]["sha"])

    def commit(self, sha: str) -> dict[str, Any]:
        return dict(self.request("GET", "/git/commits/" + sha).json())

    def tree(self, tree_sha: str) -> dict[str, dict[str, str]]:
        """Every non-folder entry (blobs, links, submodules) by path; folders are derived."""
        data = self.request("GET", "/git/trees/" + tree_sha, params={"recursive": "1"}).json()
        if data.get("truncated"):
            raise AgentFailure("repository_context_limit")
        return {entry["path"]: {"mode": entry["mode"], "type": entry["type"], "sha": entry["sha"]}
                for entry in data.get("tree", []) if entry.get("type") != "tree"}

    def read_files(self, commit_sha: str, paths: list[str]) -> dict[str, str]:
        entries = self.tree(self.commit(commit_sha)["tree"]["sha"])
        files: dict[str, str] = {}
        total = 0
        for path in paths:
            entry = entries.get(path)
            # Symbolic links (120000), submodules and missing paths are never in scope.
            if not entry or entry["type"] != "blob" or entry["mode"] not in {"100644", "100755"}:
                raise AgentFailure("invalid_release_path")
            text = self.blob(entry["sha"])
            total += len(text.encode())
            if total > self.settings.repository_context_bytes:
                raise AgentFailure("repository_context_limit")
            files[path] = text
        return files

    def blob(self, sha: str) -> str:
        blob = self.request("GET", "/git/blobs/" + sha).json()
        if blob.get("encoding") != "base64":
            raise AgentFailure("repository_unavailable")
        try:
            return base64.b64decode(blob["content"]).decode("utf-8")
        except (ValueError, UnicodeDecodeError) as exc:
            raise AgentFailure("invalid_release_path") from exc

    def snapshot_files(self, paths: list[str]) -> dict[str, Any]:
        self.start()
        commit = self.head(self.target.branch)
        if commit is None:
            raise AgentFailure("repository_unavailable")
        return {"commit": commit, "ref": "refs/heads/" + self.target.branch,
                "files": self.read_files(commit, paths), "kind": "github"}

    # -- verification -------------------------------------------------------------
    def branch(self, intent_id: str) -> str:
        if not INTENT.fullmatch(intent_id):
            raise AgentFailure("release_records_missing")
        return self.settings.github_branch_prefix + intent_id

    def pull_request(self, branch: str) -> dict[str, Any] | None:
        owner = self.target.repository.split("/")[0]
        pulls = self.request("GET", "/pulls", params={"head": owner + ":" + branch, "state": "all",
                                                       "base": self.target.branch}).json()
        if not pulls:
            return None
        pull = pulls[0]
        return {"number": int(pull["number"]), "url": str(pull["html_url"])}

    def verify(self, intent_id: str, snapshot: dict[str, Any], files: dict[str, str],
               digest: str) -> dict[str, Any] | None:
        branch = self.branch(intent_id)
        head = self.head(branch)
        if head is None:
            return None
        commit = self.commit(head)
        if "SynqHarbor release " + intent_id not in str(commit.get("message", "")).splitlines():
            raise AgentFailure("release_digest_mismatch")
        if [parent["sha"] for parent in commit.get("parents", [])] != [snapshot["commit"]]:
            raise AgentFailure("release_parent_mismatch")
        after = self.tree(commit["tree"]["sha"])
        before = self.tree(self.commit(snapshot["commit"])["tree"]["sha"])
        changed = {path for path in set(after) | set(before) if after.get(path) != before.get(path)}
        if not changed <= set(files):
            raise AgentFailure("release_scope_mismatch")
        hashes = {}
        for path, content in files.items():
            entry = after.get(path)
            if not entry or entry["type"] != "blob" or self.blob(entry["sha"]) != content:
                raise AgentFailure("release_digest_mismatch")
            hashes[path] = token_hash(content)
        return {"target": RECEIPT_TARGET, "repository": self.target.repository,
                "base_branch": self.target.branch, "branch": branch, "commit": head,
                "base_commit": snapshot["commit"], "content_hash": digest, "files": hashes,
                "pull_request": self.pull_request(branch)}

    def reconcile_files(self, intent_id: str, snapshot: dict[str, Any], files: dict[str, str],
                        digest: str) -> dict[str, Any] | None:
        """Never writes content. A verified branch without its pull request gets one: the
        branch was already published after both approvals; the pull request only adds the
        review handle (found by head first, so it is never duplicated)."""
        self.start()
        result = self.verify(intent_id, snapshot, files, digest)
        return self.ensure_pull_request(intent_id, result) if result else None

    # -- publication -------------------------------------------------------------
    def apply_files(self, intent_id: str, snapshot: dict[str, Any], files: dict[str, str],
                    digest: str) -> dict[str, Any]:
        self.start()
        previous = self.verify(intent_id, snapshot, files, digest)
        if previous:
            return self.ensure_pull_request(intent_id, previous)
        # The approved base must still be the branch head with the same bytes in scope.
        if self.head(self.target.branch) != snapshot["commit"]:
            raise AgentFailure("release_head_changed")
        if self.read_files(snapshot["commit"], list(files)) != snapshot["files"]:
            raise AgentFailure("release_head_changed")
        base = self.commit(snapshot["commit"])
        modes = self.tree(base["tree"]["sha"])
        tree = self.request("POST", "/git/trees", json={
            "base_tree": base["tree"]["sha"],
            "tree": [{"path": path, "mode": modes[path]["mode"], "type": "blob", "content": content}
                     for path, content in sorted(files.items())]}).json()
        commit = self.request("POST", "/git/commits", json={
            "message": "Deliver approved SynqHarbor patch\n\nSynqHarbor release " + intent_id,
            "tree": tree["sha"], "parents": [snapshot["commit"]]}).json()
        branch = self.branch(intent_id)
        try:
            created = self.request("POST", "/git/refs", json={"ref": "refs/heads/" + branch, "sha": commit["sha"]},
                                   allow=(422,))
        except NotSent:
            raise  # the create request never reached GitHub: a definite failure
        except AgentFailure as exc:
            # The ref may or may not exist now; only a later read can tell.
            raise AgentFailure("release_outcome_uncertain") from exc
        try:
            exists = created.status_code != 422 or self.head(branch) is not None
        except AgentFailure as exc:
            raise AgentFailure("release_outcome_uncertain") from exc
        if not exists:
            raise AgentFailure("repository_rejected")
        try:
            result = self.verify(intent_id, snapshot, files, digest)
        except AgentFailure as exc:
            raise AgentFailure("release_outcome_uncertain") from exc
        if result is None:
            raise AgentFailure("release_outcome_uncertain")
        return self.ensure_pull_request(intent_id, result)

    def ensure_pull_request(self, intent_id: str, result: dict[str, Any]) -> dict[str, Any]:
        """A delivery is complete only with its pull request. Without one the release stays
        uncertain (task not complete) and operator reconciliation opens it later."""
        if result.get("pull_request"):
            return result
        values = {"intent": intent_id, "short": intent_id[:8], "content_hash": result["content_hash"]}
        try:
            pull = self.request("POST", "/pulls", json={
                "title": self.text["pull_title"].format(**values), "head": result["branch"],
                "base": self.target.branch, "maintainer_can_modify": False,
                "body": self.text["pull_body"].format(**values)}, allow=(422,))
            if pull.status_code != 422:
                data = pull.json()
                return {**result, "pull_request": {"number": int(data["number"]), "url": str(data["html_url"])}}
        except AgentFailure:
            pass  # the request may still have opened it: look before deciding
        try:
            found = self.pull_request(result["branch"])
        except AgentFailure as exc:
            raise AgentFailure("release_outcome_uncertain") from exc
        if found is None:
            # Still an uncertain release (not in the definite-failure set), but an operator
            # can tell "branch published, pull request refused" from a lost response.
            raise AgentFailure("pull_request_unavailable")
        return {**result, "pull_request": found}


# -- signed webhooks -----------------------------------------------------------------
DELIVERY = re.compile(r"[A-Za-z0-9-]{1,64}")
STATES = {"opened": "open", "reopened": "open", "synchronize": "changed"}


def webhook_state(payload: dict[str, Any]) -> str | None:
    action = str(payload.get("action", ""))
    if action == "closed":
        return "merged" if payload.get("pull_request", {}).get("merged") else "closed"
    return STATES.get(action)


def event_time(pull: dict[str, Any], fallback: int) -> int:
    """GitHub's own change time orders events; delivery order is not guaranteed."""
    try:
        stamp = dt.datetime.fromisoformat(str(pull.get("updated_at", "")).replace("Z", "+00:00"))
        return int(stamp.timestamp())
    except ValueError:
        return fallback


def record_webhook(engine: Engine, settings: Settings, delivery: str, event: str, payload: dict[str, Any]) -> str:
    """Apply one verified event. Returns duplicate, ignored or updated."""
    from sqlalchemy import delete
    from sqlalchemy.exc import IntegrityError

    from .database import system_session
    from .models import GitHubDelivery, ReleaseIntent, now

    with system_session(engine) as db:
        try:
            with db.begin():
                db.add(GitHubDelivery(delivery_id=delivery, event=event[:40]))
                db.flush()
                db.execute(delete(GitHubDelivery).where(
                    GitHubDelivery.received_at < now() - settings.github_dedupe_seconds))
                if event != "pull_request":
                    return "ignored"
                pull = payload.get("pull_request") or {}
                repository = str((payload.get("repository") or {}).get("full_name", ""))
                head = pull.get("head") or {}
                head_ref = str(head.get("ref", ""))
                head_repository = str((head.get("repo") or {}).get("full_name", ""))
                base = str((pull.get("base") or {}).get("ref", ""))
                target = next((t for t in settings.github_targets.values()
                               if t.repository == repository and t.branch == base), None)
                state = webhook_state(payload)
                # A fork can name a branch like ours; only the repository's own branch counts.
                if (target is None or state is None or head_repository != repository
                        or not head_ref.startswith(settings.github_branch_prefix)):
                    return "ignored"
                intent_id = head_ref[len(settings.github_branch_prefix):]
                if not INTENT.fullmatch(intent_id):
                    return "ignored"
                intent = db.get(ReleaseIntent, intent_id, with_for_update=True)
                recorded = (intent.receipt.get("pull_request") or {}) if intent else {}
                # Only the pull request this connector opened and recorded can change state.
                if (not intent or intent.receipt.get("branch") != head_ref
                        or intent.receipt.get("repository") != repository
                        or recorded.get("number") != pull.get("number")
                        or intent.external_status == "merged"):
                    return "ignored"
                changed_at = event_time(pull, now())
                if intent.external_updated_at is not None and changed_at < intent.external_updated_at:
                    return "ignored"  # an older event delivered late
                intent.external_status, intent.external_updated_at = state, changed_at
                return "updated"
        except IntegrityError:
            return "duplicate"


def install_github_routes(app: FastAPI, settings: Settings, engine: Engine) -> None:
    @app.post(settings.api_prefix + "/integrations/github/webhook", status_code=202, include_in_schema=False)
    async def github_webhook(request: Request) -> dict[str, str]:
        secret = settings.github_webhook_secret
        if secret is None:
            raise HTTPException(status_code=404, detail={"code": "not_found"})
        body = await request.body()
        if not valid_signature(secret.get_secret_value(), body, request.headers.get("x-hub-signature-256", "")):
            raise HTTPException(status_code=401, detail={"code": "signature_invalid"})
        delivery = request.headers.get("x-github-delivery", "")
        event = request.headers.get("x-github-event", "")
        if not DELIVERY.fullmatch(delivery) or not re.fullmatch(r"[a-z_]{1,40}", event):
            raise HTTPException(status_code=422, detail={"code": "invalid_webhook"})
        try:
            payload = json.loads(body) if body else {}
        except ValueError as exc:
            raise HTTPException(status_code=422, detail={"code": "invalid_webhook"}) from exc
        if not isinstance(payload, dict):
            raise HTTPException(status_code=422, detail={"code": "invalid_webhook"})
        outcome = await asyncio.to_thread(record_webhook, engine, settings, delivery, event, payload)
        return {"result": outcome}
