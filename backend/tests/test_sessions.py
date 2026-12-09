"""Account session list: see your own signed-in sessions and end any other one."""
import secrets
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from checks import expect
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

from app.database import migrate, system_session
from app.main import create_app
from app.models import LoginSession, User, now
from app.security import token_hash
from app.settings import Settings

ORIGIN = "http://testserver"
PREFIX = "/api/v1"
PASSWORD = secrets.token_urlsafe(18)  # generated per run; never a stored credential


@pytest.fixture
def clients() -> Iterator[Callable[..., Any]]:
    built: list[Any] = []

    def make() -> Any:
        app = create_app(Settings(_env_file=None, database_url=SecretStr("sqlite://"),
                                  session_secret=SecretStr(secrets.token_urlsafe(48)), public_origin=ORIGIN,
                                  secure_cookies=False, cookie_name="test-session", session_rate_limit=1000,
                                  auth_rate_limit=1000, write_rate_limit=1000))
        migrate(app.state.engine)
        built.append(app)
        return app

    yield make
    for app in built:
        app.state.engine.dispose()


def csrf(client: TestClient) -> dict[str, str]:
    return {"Origin": ORIGIN, "X-CSRF-Token": client.get(PREFIX + "/auth/session").json()["csrf"]}


def register(client: TestClient, email: str) -> None:
    result = client.post(PREFIX + "/auth/register", headers=csrf(client),
                         json={"name": "Person", "email": email, "password": PASSWORD})
    expect(result.status_code == 201, result.text)


def login(client: TestClient, email: str, agent: str) -> None:
    headers = {**csrf(client), "User-Agent": agent}
    result = client.post(PREFIX + "/auth/login", headers=headers, json={"email": email, "password": PASSWORD})
    expect(result.status_code == 200, result.text)


def test_list_and_end_another_session(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as laptop, TestClient(app) as phone, TestClient(app) as stranger:
        register(laptop, "owner@example.com")
        login(phone, "owner@example.com", "Phone browser " + "x" * 300)
        register(stranger, "stranger@example.com")
        listed = laptop.get(PREFIX + "/auth/sessions")
        expect(listed.status_code == 200, listed.text)
        sessions = listed.json()
        expect(len(sessions) == 2 and sum(s["current"] for s in sessions) == 1, str(sessions))
        other = next(s for s in sessions if not s["current"])
        expect(other["client"].startswith("Phone browser") and len(other["client"]) == 120, "label is truncated")
        expect(all(len(s["id"]) == 16 for s in sessions) and all(s["created_at"] for s in sessions))
        current = next(s for s in sessions if s["current"])
        expect(laptop.delete(PREFIX + "/auth/sessions/" + current["id"], headers=csrf(laptop)).status_code == 409,
               "the current session ends through sign-out, not here")
        stranger_ids = [s["id"] for s in stranger.get(PREFIX + "/auth/sessions").json()]
        expect(laptop.delete(PREFIX + "/auth/sessions/" + stranger_ids[0], headers=csrf(laptop)).status_code == 404,
               "another account's session is invisible")
        expect(stranger.get(PREFIX + "/workspaces").status_code == 200, "stranger stays signed in")
        expect(phone.get(PREFIX + "/workspaces").status_code == 200)
        ended = laptop.delete(PREFIX + "/auth/sessions/" + other["id"], headers=csrf(laptop))
        expect(ended.status_code == 204, ended.text)
        expect(phone.get(PREFIX + "/workspaces").status_code == 401, "the ended session is signed out")
        expect(laptop.get(PREFIX + "/workspaces").status_code == 200, "this session is untouched")
        expect(len(laptop.get(PREFIX + "/auth/sessions").json()) == 1)


def test_bad_ids_and_missing_csrf_are_refused(clients: Callable[..., Any]) -> None:
    with TestClient(clients()) as client:
        register(client, "owner@example.com")
        for bad in ("short", "g" * 16, "A" * 16, "0" * 17):
            expect(client.delete(PREFIX + "/auth/sessions/" + bad, headers=csrf(client)).status_code == 404, bad)
        expect(client.delete(PREFIX + "/auth/sessions/" + "0" * 16).status_code == 403, "CSRF still required")
    with TestClient(clients()) as anonymous:
        expect(anonymous.get(PREFIX + "/auth/sessions").status_code == 401)


def test_pending_second_factor_and_legacy_rows(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as client:
        register(client, "owner@example.com")
        with system_session(app.state.engine) as db:
            user_id = db.scalar(select(User.id).where(User.email == "owner@example.com"))
            # A row from before migration 0005, and a password-only session awaiting a code.
            db.add(LoginSession(token_hash=token_hash("legacy-" + secrets.token_hex(8)), user_id=user_id,
                                expires_at=now() + 3600))
            db.add(LoginSession(token_hash=token_hash("pending-" + secrets.token_hex(8)), user_id=None,
                                pending_user_id=user_id, expires_at=now() + 600))
            db.commit()
        sessions = client.get(PREFIX + "/auth/sessions").json()
        expect(len(sessions) == 2, "pending second-factor sessions are not signed-in sessions")
        legacy = [s for s in sessions if s["created_at"] is None]
        expect(len(legacy) == 1 and legacy[0]["client"] is None and not legacy[0]["current"], str(sessions))
        expect(sessions[0]["current"], "sessions with a start time sort before legacy rows")
