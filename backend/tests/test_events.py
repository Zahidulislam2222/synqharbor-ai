"""Live workspace updates: transactional outbox and the authorized event stream."""
import secrets
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from checks import expect
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import delete, event, select, text, update
from sqlalchemy.orm import Session

from app.brain import claim
from app.database import make_engine, migrate, system_session
from app.events import StreamSlots
from app.main import create_app
from app.models import AgentRun, Membership, Task, User, WorkspaceEvent
from app.outbox import _collect
from app.settings import Settings

ORIGIN = "http://testserver"
PREFIX = "/api/v1"
PASSWORD = secrets.token_urlsafe(18)  # generated per run; never a stored credential


@pytest.fixture
def clients(tmp_path: Path) -> Iterator[Callable[..., Any]]:
    built: list[Any] = []

    def factory(**overrides: Any) -> Any:
        # A file database, not "sqlite://": the in-memory engine shares one connection
        # across threads, so a stream poll ending mid-write rolled back a test thread's
        # uncommitted insert and the event was never delivered (P5-11).
        database = tmp_path / ("events-" + str(len(built)) + ".sqlite")
        values: dict[str, Any] = dict(
            _env_file=None, database_url=SecretStr("sqlite:///" + str(database)),
            session_secret=SecretStr(secrets.token_urlsafe(48)), public_origin=ORIGIN, secure_cookies=False,
            cookie_name="test-session", session_rate_limit=10000, auth_rate_limit=1000, write_rate_limit=1000,
            stream_poll_seconds=0.05, stream_heartbeat_seconds=0.2, stream_max_seconds=1.0)
        values.update(overrides)
        app = create_app(Settings(**values))
        migrate(app.state.engine)
        built.append(app)
        return app

    yield factory
    for app in built:
        app.state.engine.dispose()


def test_fixture_threads_do_not_share_one_connection(clients: Callable[..., Any]) -> None:
    # P5-11 regression: a reader that finishes between another thread's flush and commit
    # must not roll that write back. The shared in-memory connection lost the row.
    engine = clients().state.engine
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE interleave (id INTEGER PRIMARY KEY)"))
    writer = Session(engine)
    writer.execute(text("INSERT INTO interleave (id) VALUES (1)"))
    reader = Session(engine)
    reader.execute(text("SELECT count(*) FROM interleave")).all()
    reader.close()
    writer.commit()
    with engine.connect() as connection:
        expect(connection.execute(text("SELECT count(*) FROM interleave")).scalar() == 1,
               "a concurrent reader closing must not undo an uncommitted write")


def csrf(client: TestClient) -> dict[str, str]:
    return {"Origin": ORIGIN, "X-CSRF-Token": client.get(PREFIX + "/auth/session").json()["csrf"]}


def register(client: TestClient, email: str) -> None:
    result = client.post(PREFIX + "/auth/register", headers=csrf(client),
                         json={"name": "Person", "email": email, "password": PASSWORD})
    expect(result.status_code == 201, result.text)


def workspace(client: TestClient) -> str:
    return str(client.post(PREFIX + "/workspaces", headers=csrf(client), json={"name": "Team"}).json()["id"])


def add_task(client: TestClient, wid: str, title: str = "Task") -> None:
    result = client.post(PREFIX + "/workspaces/" + wid + "/tasks", headers=csrf(client),
                         json={"title": title, "project": "Web"})
    expect(result.status_code == 201, result.text)


def frames(client: TestClient, wid: str, headers: dict[str, str] | None = None) -> list[tuple[str, str | None]]:
    """(event name, id) pairs from one bounded stream."""
    out: list[tuple[str, str | None]] = []
    with client.stream("GET", PREFIX + "/workspaces/" + wid + "/events", headers=headers or {}) as response:
        expect(response.status_code == 200, str(response.status_code))
        expect(response.headers["content-type"].startswith("text/event-stream"))
        current: str | None = None
        for line in response.iter_lines():
            if line.startswith("id: "):
                current = line[4:]
            elif line.startswith("event: "):
                out.append((line[7:], current))
                current = None
    return out


def test_changes_write_outbox_rows_in_the_same_transaction(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as client:
        register(client, "owner@example.com")
        wid = workspace(client)
        add_task(client, wid)
        with system_session(app.state.engine) as db:
            kinds = db.scalars(select(WorkspaceEvent.kind).where(WorkspaceEvent.workspace_id == wid)).all()
        expect("tasks" in kinds and "audit_events" not in kinds, str(kinds))


def test_stream_replays_after_cursor_and_ends_at_max_age(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as client:
        register(client, "owner@example.com")
        wid = workspace(client)
        add_task(client, wid, "First")
        replay = frames(client, wid, {"Last-Event-ID": "0"})
        expect(replay[0][0] == "ready" and any(name == "change" for name, _ in replay), str(replay))
        latest = [i for name, i in replay if name == "change"][-1]
        with system_session(app.state.engine) as db:  # age them past the late-commit rescan window
            db.execute(update(WorkspaceEvent).values(created_at=WorkspaceEvent.created_at - 120))
            db.commit()
        quiet = frames(client, wid, {"Last-Event-ID": str(latest)})
        expect([name for name, _ in quiet] == ["ready"], "nothing new after the latest cursor: " + str(quiet))


def test_stream_requires_membership_and_sign_in(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as owner, TestClient(app) as stranger, TestClient(app) as anonymous:
        register(owner, "owner@example.com")
        register(stranger, "stranger@example.com")
        wid = workspace(owner)
        expect(stranger.get(PREFIX + "/workspaces/" + wid + "/events").status_code == 404)
        expect(anonymous.get(PREFIX + "/workspaces/" + wid + "/events").status_code == 401)


def test_removed_member_stream_is_revoked(clients: Callable[..., Any]) -> None:
    app = clients(stream_max_seconds=5.0)
    with TestClient(app) as owner, TestClient(app) as guest:
        register(owner, "owner@example.com")
        register(guest, "guest@example.com")
        wid = workspace(owner)
        with system_session(app.state.engine) as db:
            guest_id = db.scalar(select(User.id).where(User.email == "guest@example.com"))
            db.add(Membership(workspace_id=wid, user_id=guest_id, role="developer"))
            db.commit()

        def remove() -> None:
            time.sleep(0.4)
            with system_session(app.state.engine) as db:
                db.delete(db.get(Membership, (wid, guest_id)))
                db.commit()

        threading.Thread(target=remove).start()
        started = time.monotonic()
        names = [name for name, _ in frames(guest, wid)]
        expect(names[-1] == "revoked" and time.monotonic() - started < 4, str(names))


def test_pruned_cursor_gets_reset_and_limits_hold(clients: Callable[..., Any]) -> None:
    app = clients(stream_user_connections=1, stream_max_seconds=2.0)
    with TestClient(app) as client:
        register(client, "owner@example.com")
        wid = workspace(client)
        add_task(client, wid, "Old")
        add_task(client, wid, "Older")
        with system_session(app.state.engine) as db:
            db.execute(update(WorkspaceEvent).values(created_at=0))  # older than retention
            db.commit()
        add_task(client, wid, "New")
        expect(frames(client, wid, {"Last-Event-ID": "1"})[0][0] == "reset", "events after the cursor were pruned")
        headers = {}
        holder = threading.Thread(target=lambda: frames(client, wid, headers))
        holder.start()
        time.sleep(0.5)
        expect(client.get(PREFIX + "/workspaces/" + wid + "/events").status_code == 429, "per-user stream limit")
        holder.join()
        expect(frames(client, wid)[0][0] == "ready", "the slot is returned when a stream ends")


def events_for(app: Any, wid: str) -> list[str]:
    with system_session(app.state.engine) as db:
        return list(db.scalars(select(WorkspaceEvent.kind).where(WorkspaceEvent.workspace_id == wid)
                               .order_by(WorkspaceEvent.id)))


def test_rolled_back_changes_leave_no_event(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as client:
        register(client, "owner@example.com")
        wid = workspace(client)
        before = events_for(app, wid)
        with system_session(app.state.engine) as db:
            owner = db.scalar(select(User.id))
            db.add(Task(workspace_id=wid, title="Never", project="Web", priority="Normal", owner_id=owner))
            db.flush()
            db.rollback()
        expect(events_for(app, wid) == before, "a rollback removes its outbox row too")


def test_every_engine_installs_the_hook(clients: Callable[..., Any]) -> None:
    app = clients()
    event.remove(Session, "before_flush", _collect)
    expect(not event.contains(Session, "before_flush", _collect))
    make_engine(app.state.settings).dispose()  # what the worker process and operator tools call
    expect(event.contains(Session, "before_flush", _collect), "the worker emits events too")


def test_worker_claim_emits_an_event(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as client:
        register(client, "owner@example.com")
        wid = workspace(client)
        add_task(client, wid)
        with system_session(app.state.engine) as db:
            owner = db.scalar(select(User.id))
            task = db.scalar(select(Task).where(Task.workspace_id == wid))
            db.add(AgentRun(workspace_id=wid, task_id=task.id, actor_id=owner, request_key="k", request_hash="0" * 64,
                            mode="draft", inputs={}, task_revision=task.revision, status="queued"))
            db.commit()
        before = len(events_for(app, wid))
        expect(claim(app.state.engine, app.state.settings) is not None)
        expect(len(events_for(app, wid)) > before and events_for(app, wid)[-1] == "agent_runs",
               "the Core UPDATE claim still emits")


def test_slot_leases_expire_even_if_cleanup_never_runs() -> None:
    moment = [0.0]
    slots = StreamSlots(total=2, per_user=1, lease_seconds=10, clock=lambda: moment[0])
    first = slots.take("a")
    expect(first is not None and slots.take("a") is None and slots.take("b") is not None)
    expect(slots.take("c") is None, "process limit")
    moment[0] = 11  # neither stream ever released its slot
    expect(slots.take("a") is not None, "expired leases free their slots")


def test_late_commit_with_lower_id_is_still_delivered(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as client:
        register(client, "owner@example.com")
        wid = workspace(client)
        add_task(client, wid, "One")
        add_task(client, wid, "Two")
        with system_session(app.state.engine) as db:
            ids = list(db.scalars(select(WorkspaceEvent.id).where(WorkspaceEvent.workspace_id == wid)
                                  .order_by(WorkspaceEvent.id)))
            late = ids[-2]
            db.execute(delete(WorkspaceEvent).where(WorkspaceEvent.id == late))
            db.commit()

        def commit_late() -> None:
            time.sleep(0.3)
            with system_session(app.state.engine) as db:
                db.add(WorkspaceEvent(id=late, workspace_id=wid, kind="messages"))
                db.commit()

        threading.Thread(target=commit_late).start()
        kinds = []
        with client.stream("GET", PREFIX + "/workspaces/" + wid + "/events",
                           headers={"Last-Event-ID": str(ids[-1])}) as response:
            kinds = [line for line in response.iter_lines() if line.startswith("data: ")]
        expect('data: {"kind":"messages"}' in kinds, "the late lower-id event is delivered: " + str(kinds))


def test_signed_out_session_and_odd_cursor(clients: Callable[..., Any]) -> None:
    app = clients(stream_max_seconds=5.0)
    with TestClient(app) as client:
        register(client, "owner@example.com")
        wid = workspace(client)
        with client.stream("GET", PREFIX + "/workspaces/" + wid + "/events?after=%C2%B2") as odd:
            expect(odd.status_code == 200, "a non-ASCII digit cursor is ignored, not a server error")
        with system_session(app.state.engine) as db:
            db.execute(update(Membership).values(role="owner"))  # no-op change keeps the session
            db.commit()
        cookie = client.cookies.get("test-session")

        def sign_out() -> None:
            time.sleep(0.4)
            with system_session(app.state.engine) as db:
                from app.models import LoginSession
                db.execute(delete(LoginSession))
                db.commit()

        threading.Thread(target=sign_out).start()
        started = time.monotonic()
        names = [name for name, _ in frames(client, wid)]
        expect(cookie is not None and names[-1] == "revoked" and time.monotonic() - started < 4, str(names))


def test_many_recent_sent_events_do_not_hide_new_ones(clients: Callable[..., Any]) -> None:
    # Regression: recent events at or below the cursor once filled every batch, so a new
    # event above the cursor never came back. Resuming at the newest id puts the whole
    # burst in the rescan window; with a batch of 3 the old single query stalled on the
    # first three forever.
    app = clients(stream_batch=3, stream_max_seconds=4.0, stream_poll_seconds=0.2)
    with TestClient(app) as client:
        register(client, "owner@example.com")
        wid = workspace(client)
        for index in range(6):
            add_task(client, wid, "Burst " + str(index))
        with system_session(app.state.engine) as db:
            newest = max(db.scalars(select(WorkspaceEvent.id).where(WorkspaceEvent.workspace_id == wid)))

        def later() -> None:
            time.sleep(1.0)
            with system_session(app.state.engine) as db:
                db.add(WorkspaceEvent(workspace_id=wid, kind="messages"))
                db.commit()

        threading.Thread(target=later).start()
        with client.stream("GET", PREFIX + "/workspaces/" + wid + "/events",
                           headers={"Last-Event-ID": str(newest)}) as response:
            kinds = [line for line in response.iter_lines() if line.startswith("data: ")]
        expect('data: {"kind":"messages"}' in kinds, "a new event arrives after a burst: " + str(kinds))
