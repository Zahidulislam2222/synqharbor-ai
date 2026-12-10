"""Database-level tenant isolation (migration 0004) under the real restricted runtime role.

These checks bypass the HTTP authorization layer on purpose: they show that a query
which forgot its membership filter still cannot read or write another workspace.
They run only on PostgreSQL (the opt-in parity gate); SQLite has no row security.
"""
import secrets
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from checks import expect
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from app.database import (
    SYSTEM_SCOPE,
    TENANT_SCOPE_SETTING,
    TENANT_USER_SETTING,
    bind_tenant,
    migrate,
    system_session,
)
from app.main import create_app
from app.models import Membership, Message, Task, User, Workspace
from app.settings import Settings

ORIGIN = "http://testserver"
PREFIX = "/api/v1"
MIGRATION = Path(__file__).resolve().parents[1] / "migrations" / "versions" / "0004_tenant_rls.py"


def test_migration_uses_the_same_setting_names_as_the_application() -> None:
    # The frozen migration repeats these names as SQL literals; a rename must change both.
    source = MIGRATION.read_text(encoding="utf-8")
    for literal in (TENANT_USER_SETTING, TENANT_SCOPE_SETTING, SYSTEM_SCOPE):
        expect("'" + literal + "'" in source, "migration 0004 no longer uses " + literal)


@pytest.fixture
def clients() -> Iterator[Callable[..., Any]]:
    built: list[Any] = []

    def make(**overrides: Any) -> Any:
        app = create_app(Settings(_env_file=None, database_url=SecretStr("sqlite://"),
                                  session_secret=SecretStr(secrets.token_urlsafe(48)), public_origin=ORIGIN,
                                  secure_cookies=False, cookie_name="test-session", session_rate_limit=1000,
                                  auth_rate_limit=1000, write_rate_limit=1000, **overrides))
        migrate(app.state.engine)
        built.append(app)
        return app

    yield make
    for app in built:
        app.state.engine.dispose()


def signed_up(client: TestClient, email: str) -> dict[str, str]:
    csrf = client.get(PREFIX + "/auth/session").json()["csrf"]
    result = client.post(PREFIX + "/auth/register", headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
                         json={"name": "Tenant", "email": email, "password": secrets.token_urlsafe(18)})
    expect(result.status_code == 201, result.text)
    return {"Origin": ORIGIN, "X-CSRF-Token": result.json()["csrf"]}


def workspace_with_task(client: TestClient, headers: dict[str, str], name: str) -> str:
    workspace = client.post(PREFIX + "/workspaces", headers=headers, json={"name": name})
    expect(workspace.status_code == 201, workspace.text)
    wid = str(workspace.json()["id"])
    task = client.post(PREFIX + "/workspaces/" + wid + "/tasks", headers=headers,
                       json={"title": "Private " + name, "description": "Tenant data", "criteria": ["Kept private"],
                             "project": "Isolation"})
    expect(task.status_code in (200, 201), task.text)
    return wid


def test_runtime_role_sees_only_the_bound_users_workspaces(clients: Callable[..., Any]) -> None:
    app = clients()
    if app.state.engine.dialect.name != "postgresql":
        pytest.skip("row-level security is PostgreSQL-only")
    with TestClient(app) as alice_client, TestClient(app) as bob_client:
        alice_wid = workspace_with_task(alice_client, signed_up(alice_client, "alice@example.com"), "Alice")
        bob_wid = workspace_with_task(bob_client, signed_up(bob_client, "bob@example.com"), "Bob")
    with Session(app.state.engine) as db:
        alice = db.scalar(select(User.id).where(User.email == "alice@example.com"))
        expect(db.scalar(select(func.count()).select_from(Task)) == 0, "no context: no tenant rows")
        expect(db.scalar(select(func.count()).select_from(Workspace)) == 0, "no context: no workspaces")
        bind_tenant(db, user_id=alice)
        visible = set(db.scalars(select(Workspace.id)))
        expect(visible == {alice_wid}, "Alice sees only her workspace: " + str(visible))
        expect({t.workspace_id for t in db.scalars(select(Task))} == {alice_wid}, "Alice sees only her tasks")
        expect(db.get(Workspace, bob_wid) is None, "a direct lookup of Bob's workspace finds nothing")
    with system_session(app.state.engine) as db:
        expect(db.scalar(select(func.count()).select_from(Workspace)) == 2, "system scope sees every workspace")


def test_runtime_role_cannot_write_into_another_workspace(clients: Callable[..., Any]) -> None:
    app = clients()
    if app.state.engine.dialect.name != "postgresql":
        pytest.skip("row-level security is PostgreSQL-only")
    with TestClient(app) as alice_client, TestClient(app) as bob_client:
        workspace_with_task(alice_client, signed_up(alice_client, "alice@example.com"), "Alice")
        bob_wid = workspace_with_task(bob_client, signed_up(bob_client, "bob@example.com"), "Bob")
    with Session(app.state.engine) as db:
        alice = db.scalar(select(User.id).where(User.email == "alice@example.com"))
        bind_tenant(db, user_id=alice)
        db.add(Message(workspace_id=bob_wid, user_id=alice, text="Injected"))
        with pytest.raises(ProgrammingError, match="row-level security"):
            db.flush()
        db.rollback()
        bind_tenant(db, user_id=alice)
        changed = db.execute(text("UPDATE tasks SET title = 'Taken' WHERE workspace_id = :w"), {"w": bob_wid})
        expect(changed.rowcount == 0, "updates cannot reach another workspace's rows")


def test_rows_cannot_move_and_users_cannot_join_by_themselves(clients: Callable[..., Any]) -> None:
    app = clients()
    if app.state.engine.dialect.name != "postgresql":
        pytest.skip("row-level security is PostgreSQL-only")
    with TestClient(app) as alice_client, TestClient(app) as bob_client:
        alice_wid = workspace_with_task(alice_client, signed_up(alice_client, "alice@example.com"), "Alice")
        bob_wid = workspace_with_task(bob_client, signed_up(bob_client, "bob@example.com"), "Bob")
    with Session(app.state.engine) as db:
        alice = db.scalar(select(User.id).where(User.email == "alice@example.com"))
        bind_tenant(db, user_id=alice)
        with pytest.raises(ProgrammingError, match="row-level security"):
            db.execute(text("UPDATE tasks SET workspace_id = :b WHERE workspace_id = :a"),
                       {"a": alice_wid, "b": bob_wid})
        db.rollback()
        # The creator escape hatch admits only the owner of the target workspace.
        db.add(Membership(workspace_id=bob_wid, user_id=alice, role="owner"))
        with pytest.raises(ProgrammingError, match="row-level security"):
            db.flush()
        db.rollback()
    with system_session(app.state.engine) as db:
        expect(db.get(Membership, (bob_wid, alice)) is None, "Alice did not join Bob's workspace")
        expect(db.scalar(select(func.count()).select_from(Task).where(Task.workspace_id == bob_wid)) == 1,
               "Bob's task stayed in Bob's workspace")


def test_bound_context_survives_commits_and_does_not_leak_to_the_next_session(
        clients: Callable[..., Any]) -> None:
    app = clients()
    if app.state.engine.dialect.name != "postgresql":
        pytest.skip("row-level security is PostgreSQL-only")
    with TestClient(app) as alice_client, TestClient(app) as bob_client:
        alice_wid = workspace_with_task(alice_client, signed_up(alice_client, "alice@example.com"), "Alice")
        workspace_with_task(bob_client, signed_up(bob_client, "bob@example.com"), "Bob")
    # A one-connection pool on the same runtime role, so the second session provably reuses
    # the first one's server connection (the app's pool hands out an arbitrary free one).
    single = create_engine(app.state.engine.url, pool_size=1, max_overflow=0)
    with Session(single) as db:
        alice = db.scalar(select(User.id).where(User.email == "alice@example.com"))
        bind_tenant(db, user_id=alice)
        first_backend = db.scalar(text("SELECT pg_backend_pid()"))
        db.commit()
        expect(set(db.scalars(select(Workspace.id))) == {alice_wid}, "context re-applied after a commit")
        db.rollback()
        expect(set(db.scalars(select(Workspace.id))) == {alice_wid}, "context re-applied after a rollback")
    # A pooled connection that served a bound session starts the next session unbound.
    with Session(single) as db:
        expect(db.scalar(text("SELECT pg_backend_pid()")) == first_backend, "same pooled server connection reused")
        expect(db.scalar(select(func.count()).select_from(Workspace)) == 0, "no context carried over")
        expect(db.scalar(text("SELECT current_setting('synq.user_id', true)")) in (None, ""),
               "the user setting was transaction-local")
    single.dispose()


def test_every_workspace_table_has_row_level_security(clients: Callable[..., Any]) -> None:
    app = clients()
    if app.state.engine.dialect.name != "postgresql":
        pytest.skip("row-level security is PostgreSQL-only")
    with Session(app.state.engine) as db:
        missing = db.execute(text(
            "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "JOIN pg_attribute a ON a.attrelid = c.oid AND a.attname = 'workspace_id' AND NOT a.attisdropped "
            "WHERE n.nspname = 'public' AND c.relkind = 'r' AND NOT c.relrowsecurity")).scalars().all()
    expect(not missing, "workspace tables without row-level security: " + ", ".join(missing))
