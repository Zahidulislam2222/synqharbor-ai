"""GitHub delivery connector: review-branch publication, preconditions, uncertain outcomes,
read-only reconciliation and signed, deduplicated webhooks (against an in-memory fake API)."""
import hashlib
import hmac
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from checks import expect
from pydantic import SecretStr

import app.github as github
from app.agent_contracts import Patch, load_profiles
from app.database import system_session
from app.github import GitHubRepository
from app.models import ReleaseIntent, RepositoryGrant
from app.provider_errors import AgentFailure
from app.repositories import scope_hash
from app.runner import CodeRunner
from app.settings import GitHubTarget, Settings
from test_brain import core as core
from test_platform import PREFIX, make_task, register, share, state, workspace

REPO = "example-owner/example-repository"
FILES = ["store/pricing.py", "store/discounts.py"]
SECRET = "test-webhook-secret-" + "x" * 20


def blob_sha(content: str) -> str:
    """Fake content-addressed object id; the connector compares bytes, never computes ids."""
    return hashlib.sha256(b"blob:" + content.encode()).hexdigest()[:40]


class FakeGitHub:
    """Just enough of the Git Data and Pulls APIs, with fault injection."""

    def __init__(self) -> None:
        self.blobs: dict[str, str] = {}
        self.trees: dict[str, dict[str, dict[str, str]]] = {}
        self.commits: dict[str, dict[str, Any]] = {}
        self.refs: dict[str, str] = {}
        self.pulls: list[dict[str, Any]] = []
        self.writes: list[str] = []
        self.status: int | None = None          # answer every request with this status
        self.timeout_after_ref = False           # create the ref, then time out
        self.fail_pull = False                   # pull request creation answers 502
        self.race_ref = False                    # someone else creates our ref first (422)
        self.refuse_ref = False                  # the ref request cannot connect at all
        self.headers: dict[str, str] = {}
        self.main = self.commit({"README.md": "Test repository\n", **{p: "pass\n" for p in FILES}}, [], "init")
        self.refs["main"] = self.main

    def tree(self, files: dict[str, str], links: dict[str, str] | None = None) -> str:
        entries = {}
        for path, content in files.items():
            sha = blob_sha(content)
            self.blobs[sha] = content
            entries[path] = {"mode": "100644", "type": "blob", "sha": sha}
        for path, target in (links or {}).items():
            entries[path] = {"mode": "120000", "type": "blob", "sha": blob_sha(target)}
            self.blobs[blob_sha(target)] = target
        sha = hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()[:40]
        self.trees[sha] = entries
        return sha

    def commit(self, files: dict[str, str], parents: list[str], message: str,
               links: dict[str, str] | None = None) -> str:
        tree = self.tree(files, links)
        sha = hashlib.sha256((tree + ",".join(parents) + message).encode()).hexdigest()[:40]
        self.commits[sha] = {"sha": sha, "tree": {"sha": tree}, "parents": [{"sha": p} for p in parents],
                             "message": message}
        return sha

    def files(self, commit: str) -> dict[str, str]:
        return {p: self.blobs[e["sha"]] for p, e in self.trees[self.commits[commit]["tree"]["sha"]].items()}

    def handler(self, request: httpx.Request) -> httpx.Response:
        expect(request.headers["authorization"] == "Bearer test-token")
        if self.status:
            return httpx.Response(self.status, json={}, headers=self.headers)
        prefix = "/repos/" + REPO
        path = request.url.path
        expect(path.startswith(prefix))
        path = path[len(prefix):]
        body = json.loads(request.content) if request.content else {}
        if request.method == "GET" and path.startswith("/git/ref/heads/"):
            name = path[len("/git/ref/heads/"):]
            if name not in self.refs:
                return httpx.Response(404, json={})
            return httpx.Response(200, json={"object": {"type": "commit", "sha": self.refs[name]}})
        if request.method == "GET" and path.startswith("/git/commits/"):
            return httpx.Response(200, json=self.commits[path.rsplit("/", 1)[1]])
        if request.method == "GET" and path.startswith("/git/trees/"):
            tree = self.trees[path.rsplit("/", 1)[1]]
            # Like GitHub, a recursive listing includes folder entries whose hash changes
            # whenever anything inside them changes.
            folders = {"/".join(p.split("/")[:i]) for p in tree for i in range(1, p.count("/") + 1)}
            listing = [{"path": f, "mode": "040000", "type": "tree",
                        "sha": hashlib.sha256(json.dumps({p: e for p, e in tree.items() if p.startswith(f + "/")},
                                                         sort_keys=True).encode()).hexdigest()[:40]} for f in folders]
            return httpx.Response(200, json={"truncated": False,
                                             "tree": listing + [{"path": p, **e} for p, e in tree.items()]})
        if request.method == "GET" and path.startswith("/git/blobs/"):
            import base64
            content = self.blobs[path.rsplit("/", 1)[1]]
            return httpx.Response(200, json={"encoding": "base64", "content": base64.b64encode(content.encode()).decode()})
        if request.method == "POST" and path == "/git/trees":
            self.writes.append("tree")
            base = {p: self.blobs[e["sha"]] for p, e in self.trees[body["base_tree"]].items()}
            base.update({e["path"]: e["content"] for e in body["tree"]})
            return httpx.Response(201, json={"sha": self.tree(base)})
        if request.method == "POST" and path == "/git/commits":
            self.writes.append("commit")
            tree = body["tree"]
            sha = hashlib.sha256((tree + ",".join(body["parents"]) + body["message"]).encode()).hexdigest()[:40]
            self.commits[sha] = {"sha": sha, "tree": {"sha": tree}, "parents": [{"sha": p} for p in body["parents"]],
                                 "message": body["message"]}
            return httpx.Response(201, json={"sha": sha})
        if request.method == "POST" and path == "/git/refs":
            name = body["ref"][len("refs/heads/"):]
            if self.refuse_ref:
                raise httpx.ConnectError("refused")
            if self.race_ref:
                self.refs[name] = body["sha"]
            if name in self.refs:
                return httpx.Response(422, json={"message": "Reference already exists"})
            self.writes.append("ref")
            self.refs[name] = body["sha"]
            if self.timeout_after_ref:
                raise httpx.ReadTimeout("accepted, response lost")
            return httpx.Response(201, json={})
        if request.method == "GET" and path == "/pulls":
            head = request.url.params["head"].split(":", 1)[1]
            return httpx.Response(200, json=[p for p in self.pulls if p["head"] == head])
        if request.method == "POST" and path == "/pulls":
            if self.fail_pull:
                return httpx.Response(502, json={})
            self.writes.append("pull")
            pull = {"number": len(self.pulls) + 1, "head": body["head"],
                    "html_url": "https://github.com/" + REPO + "/pull/" + str(len(self.pulls) + 1)}
            self.pulls.append(pull)
            return httpx.Response(201, json=pull)
        return httpx.Response(404, json={})


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeGitHub:
    server = FakeGitHub()
    real = httpx.Client
    monkeypatch.setattr(github.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(server.handler), **kw))
    return server


def settings() -> Settings:
    return Settings(_env_file=None, database_url=SecretStr("sqlite://"), session_secret=SecretStr("test-key" * 8),
                    public_origin="http://testserver", secure_cookies=False, cookie_name="test-session", github_token=SecretStr("test-token"),
                    github_targets={"gh-test": GitHubTarget(repository=REPO)})


def patch() -> dict[str, str]:
    return {"store/pricing.py": "def quote(value):\n    return value\n", "store/discounts.py": "RATE = 0\n"}


INTENT = "0f0e0d0c-0b0a-4908-8706-050403020100"


def test_publishes_review_branch_and_pull_request_once(fake: FakeGitHub) -> None:
    repo = GitHubRepository(settings(), "gh-test")
    snapshot = repo.snapshot_files(FILES)
    expect(snapshot["commit"] == fake.main and snapshot["kind"] == "github")
    expect(repo.reconcile_files(INTENT, snapshot, patch(), "digest") is None)
    result = repo.apply_files(INTENT, snapshot, patch(), "digest")
    expect(result["branch"] == "synqharbor/" + INTENT and result["pull_request"]["number"] == 1, result)
    expect(fake.refs["main"] == fake.main, "the target branch is never written")
    expect(fake.commits[result["commit"]]["parents"] == [{"sha": fake.main}])
    expect(fake.files(result["commit"]) == {**fake.files(fake.main), **patch()})
    again = repo.apply_files(INTENT, snapshot, patch(), "digest")
    expect(again == result and fake.writes.count("ref") == 1 and fake.writes.count("pull") == 1)


def test_moved_base_branch_fails_before_any_visible_write(fake: FakeGitHub) -> None:
    repo = GitHubRepository(settings(), "gh-test")
    snapshot = repo.snapshot_files(FILES)
    fake.refs["main"] = fake.commit({**fake.files(fake.main), "store/pricing.py": "changed\n"}, [fake.main], "other")
    with pytest.raises(AgentFailure, match="release_head_changed"):
        repo.apply_files(INTENT, snapshot, patch(), "digest")
    expect("ref" not in fake.writes and not fake.pulls)


def test_lost_response_after_ref_is_uncertain_then_reconciled_read_only(fake: FakeGitHub) -> None:
    repo = GitHubRepository(settings(), "gh-test")
    snapshot = repo.snapshot_files(FILES)
    fake.timeout_after_ref = True
    with pytest.raises(AgentFailure, match="release_outcome_uncertain"):
        repo.apply_files(INTENT, snapshot, patch(), "digest")
    writes = list(fake.writes)
    proof = repo.reconcile_files(INTENT, snapshot, patch(), "digest")
    expect(proof is not None and proof["commit"] == fake.refs["synqharbor/" + INTENT])
    expect(fake.writes == writes + ["pull"], "reconciliation writes no content; it only opens the missing pull request")


def test_tampered_review_branch_is_not_accepted(fake: FakeGitHub) -> None:
    repo = GitHubRepository(settings(), "gh-test")
    snapshot = repo.snapshot_files(FILES)
    extra = fake.commit({**fake.files(fake.main), **patch(), "deploy.sh": "curl example.invalid\n"},
                        [fake.main], "x\n\nSynqHarbor release " + INTENT)
    fake.refs["synqharbor/" + INTENT] = extra
    with pytest.raises(AgentFailure, match="release_scope_mismatch"):
        repo.reconcile_files(INTENT, snapshot, patch(), "digest")


def test_review_branch_with_different_bytes_is_not_accepted(fake: FakeGitHub) -> None:
    repo = GitHubRepository(settings(), "gh-test")
    snapshot = repo.snapshot_files(FILES)
    altered = {**patch(), "store/discounts.py": "RATE = 1\n"}
    fake.refs["synqharbor/" + INTENT] = fake.commit({**fake.files(fake.main), **altered},
                                                    [fake.main], "x\n\nSynqHarbor release " + INTENT)
    with pytest.raises(AgentFailure, match="release_digest_mismatch"):
        repo.reconcile_files(INTENT, snapshot, patch(), "digest")


def test_revoked_token_and_symlinked_scope_are_refused(fake: FakeGitHub) -> None:
    files = {p: "pass\n" for p in FILES if p != "store/discounts.py"}
    fake.refs["main"] = fake.commit(files, [], "link", links={"store/discounts.py": "/etc/passwd"})
    with pytest.raises(AgentFailure, match="invalid_release_path"):
        GitHubRepository(settings(), "gh-test").snapshot_files(FILES)
    fake.status = 401
    with pytest.raises(AgentFailure, match="repository_permission_revoked"):
        GitHubRepository(settings(), "gh-test").snapshot_files(FILES)


def test_missing_pull_request_is_opened_by_reconciliation(fake: FakeGitHub) -> None:
    repo = GitHubRepository(settings(), "gh-test")
    snapshot = repo.snapshot_files(FILES)
    fake.fail_pull = True
    with pytest.raises(AgentFailure, match="pull_request_unavailable"):
        repo.apply_files(INTENT, snapshot, patch(), "digest")
    expect(fake.refs.get("synqharbor/" + INTENT) is not None and not fake.pulls)
    with pytest.raises(AgentFailure, match="pull_request_unavailable"):
        repo.reconcile_files(INTENT, snapshot, patch(), "digest")  # still no pull request
    fake.fail_pull = False
    later = repo.reconcile_files(INTENT, snapshot, patch(), "digest")
    expect(later is not None and later["pull_request"]["number"] == 1 and fake.writes.count("ref") == 1)


def test_ref_race_and_unsent_requests_have_honest_outcomes(fake: FakeGitHub) -> None:
    repo = GitHubRepository(settings(), "gh-test")
    snapshot = repo.snapshot_files(FILES)
    fake.race_ref = True  # 422 because the ref exists: verify it instead of guessing
    result = repo.apply_files(INTENT, snapshot, patch(), "digest")
    expect(result["commit"] == fake.refs["synqharbor/" + INTENT])
    other = "1f0e0d0c-0b0a-4908-8706-050403020100"
    fake.race_ref, fake.refuse_ref = False, True
    with pytest.raises(AgentFailure) as failure:
        repo.apply_files(other, snapshot, patch(), "digest")
    expect(str(failure.value) == "repository_unavailable", "a request that never reached GitHub is a definite failure")


def test_rate_limit_is_not_reported_as_revocation(fake: FakeGitHub) -> None:
    fake.status, fake.headers = 403, {"x-ratelimit-remaining": "0"}
    with pytest.raises(AgentFailure, match="repository_rate_limited"):
        GitHubRepository(settings(), "gh-test").snapshot_files(FILES)


def test_settings_refuse_unsafe_github_configuration() -> None:
    base: dict[str, Any] = dict(_env_file=None, database_url=SecretStr("sqlite://"),
                                session_secret=SecretStr("test-key" * 8), public_origin="http://testserver",
                                secure_cookies=False, cookie_name="test-session")
    Settings(**base, github_token=SecretStr("t"), github_targets={"t": {"repository": REPO}})  # valid baseline
    Settings(**base, github_token=SecretStr("t"), github_api_url="http://127.0.0.1:8080")
    for bad in [dict(github_targets={"t": {"repository": REPO}}),
                dict(github_token=SecretStr("t"), github_targets={"t": {"repository": "../x"}}),
                dict(github_token=SecretStr("t"), github_targets={"t": {"repository": REPO, "branch": "a/../b"}}),
                dict(github_token=SecretStr("t"), github_api_url="https://attacker.example"),
                dict(github_token=SecretStr("t"), github_api_url="http://127.0.0.1:@evil.example"),
                dict(github_token=SecretStr("t"), github_api_url="http://127.0.0.1:8080/x?y")]:
        with pytest.raises(ValueError, match="GitHub"):
            Settings(**base, **bad)


def signed(client: Any, delivery: str, payload: dict[str, Any], signer: str = SECRET,
           event: str = "pull_request") -> Any:
    body = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(signer.encode(), body, hashlib.sha256).hexdigest()
    return client.post(PREFIX + "/integrations/github/webhook", content=body, headers={
        "X-Hub-Signature-256": signature, "X-GitHub-Delivery": delivery, "X-GitHub-Event": event,
        "Content-Type": "application/json"})


def test_broken_pull_request_text_fails_before_any_write(fake: FakeGitHub, tmp_path: Path) -> None:
    (tmp_path / "github.json").write_text('{"pull_title": "{unknown}", "pull_body": "b"}')
    config = settings()
    config.data_directory = tmp_path
    with pytest.raises(AgentFailure, match="repository_unavailable"):
        GitHubRepository(config, "gh-test")
    expect(not fake.writes)


@pytest.mark.parametrize("pull_fails", [False, True])
def test_approved_delivery_becomes_pull_request_and_webhooks_track_review(
        core: Any, fake: FakeGitHub, monkeypatch: pytest.MonkeyPatch, pull_fails: bool) -> None:
    a, b, worker, provider = core
    config = worker.settings
    config.github_targets = {"gh-test": GitHubTarget(repository=REPO)}
    config.github_token = SecretStr("test-token")
    config.github_webhook_secret = SecretStr(SECRET)
    config.runner_binary, config.runner_rootfs, config.runner_directory = (
        Path("test-runner"), Path("test-rootfs"), Path("test-jobs"))
    monkeypatch.setattr(CodeRunner, "test_files", lambda *_: {"passed": 5, "total": 5, "runtime": "test-adapter"})
    approved = load_profiles(config)["order-quote"]
    ah, bh = register(a, "developer@example.com"), register(b, "client@example.com")
    wid = workspace(a, ah)
    share(a, b, ah, bh, wid, "client")
    with system_session(worker.engine) as db, db.begin():
        db.add(RepositoryGrant(workspace_id=wid, target="gh-test", profile="order-quote",
                               scope_hash=scope_hash(config, "gh-test", approved)))
    old_generate = provider.generate
    monkeypatch.setattr(provider, "generate", lambda model, system, data, schema: json.dumps(
        {"files": patch(), "summary": "Test adapter output"}) if schema is Patch else old_generate(model, system, data, schema))
    task = make_task(a, ah, wid)
    url = PREFIX + f"/workspaces/{wid}/tasks/{task['id']}"
    run = a.post(url + "/runs", headers=ah, json={"revision": 1, "request_key": "github-run-key-0001",
                                                  "mode": "code", "repository": "gh-test", "profile": "order-quote"})
    expect(run.status_code == 201, run.text)
    expect(worker.once())
    task = state(a, wid)["tasks"][0]
    body = {"revision": task["revision"], "version": task["version"], "content_hash": task["content_hash"]}
    expect(b.post(url + "/approvals", headers=bh, json={**body, "kind": "client"}).status_code == 201)
    body["revision"] = state(a, wid)["tasks"][0]["revision"]
    expect(a.post(url + "/approvals", headers=ah, json={**body, "kind": "developer"}).status_code == 201)
    body["revision"] = state(a, wid)["tasks"][0]["revision"]
    delivery = a.post(url + "/deliveries", headers=ah, json={**body, "request_key": "github-delivery-key-01"})
    expect(delivery.status_code == 201, delivery.text)
    fake.fail_pull = pull_fails
    expect(worker.once())
    if pull_fails:
        pending = a.get(PREFIX + f"/workspaces/{wid}/deliveries").json()[0]
        expect(pending["release"]["status"] == "uncertain", pending)
        expect(pending["release"]["error_code"] == "pull_request_unavailable", pending)
        expect(state(a, wid)["tasks"][0]["status"] != "complete", "no pull request, so not complete")
        fake.fail_pull = False
        reconcile = a.post(PREFIX + f"/workspaces/{wid}/deliveries/{delivery.json()['id']}/reconcile",
                           headers=ah, json={})
        expect(reconcile.status_code == 200, reconcile.text)
        expect(worker.once())
        expect(fake.writes.count("ref") == 1, "reconciliation never republishes content")
    record = a.get(PREFIX + f"/workspaces/{wid}/deliveries").json()[0]
    expect(record["destination"] == "github_pull_request", record)
    expect(record["release"]["status"] == "succeeded", record)
    receipt = record["release"]["receipt"]
    expect(receipt["pull_request"]["number"] == 1 and fake.refs["main"] == fake.main)
    expect(state(a, wid)["tasks"][0]["status"] == "complete")
    expect(record["release"]["review_status"] is None)

    def event(action: str, updated: str, merged: bool = False, head_repo: str = REPO, number: int = 1) -> dict:
        return {"action": action, "repository": {"full_name": REPO},
                "pull_request": {"number": number, "merged": merged, "updated_at": updated,
                                 "head": {"ref": receipt["branch"], "repo": {"full_name": head_repo}},
                                 "base": {"ref": "main"}}}

    fork = event("closed", "2026-12-10T10:00:00Z", head_repo="attacker/fork", number=7)
    expect(signed(a, "delivery-0100", fork).json() == {"result": "ignored"}, "a fork's same-named branch is ignored")
    expect(signed(a, "delivery-0101", event("opened", "2026-12-10T10:00:00Z")).json() == {"result": "updated"})
    expect(signed(a, "delivery-0102", event("synchronize", "2026-12-10T10:05:00Z")).json() == {"result": "updated"})
    late = event("reopened", "2026-12-10T10:01:00Z")
    expect(signed(a, "delivery-0103", late).json() == {"result": "ignored"}, "an older event delivered late is ignored")
    expect(a.get(PREFIX + f"/workspaces/{wid}/deliveries").json()[0]["release"]["review_status"] == "changed")
    pr = event("closed", "2026-12-10T11:00:00Z", merged=True)
    expect(signed(a, "delivery-0001", pr, SECRET[::-1]).status_code == 401)
    expect(signed(a, "delivery-0001", pr).json() == {"result": "updated"})
    expect(signed(a, "delivery-0001", pr).json() == {"result": "duplicate"})
    reopened = event("reopened", "2026-12-10T12:00:00Z")
    expect(signed(a, "delivery-0002", reopened).json() == {"result": "ignored"}, "a merge is final")
    expect(signed(a, "delivery-0003", {**pr, "repository": {"full_name": "other/repository"}}).json()
           == {"result": "ignored"})
    expect(signed(a, "delivery-0004", {"zen": "ping"}, event="ping").json() == {"result": "ignored"})
    record = a.get(PREFIX + f"/workspaces/{wid}/deliveries").json()[0]
    expect(record["release"]["review_status"] == "merged")
    with system_session(worker.engine) as db:
        intent = db.get(ReleaseIntent, receipt["branch"].split("/", 1)[1])
        expect(intent is not None and intent.external_status == "merged")


def test_webhook_is_absent_without_a_secret(core: Any) -> None:
    a, _, worker, _ = core
    worker.settings.github_webhook_secret = None
    expect(signed(a, "delivery-0001", {}).status_code == 404)
