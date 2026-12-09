"""Multi-factor sign-in behavior through the real HTTP contract.

The `clients` fixture is a factory so the opt-in PostgreSQL parity gate (conftest.py)
applies to every case. Checks use expect(), which raises explicitly and survives
`python -O` (unlike assert).
"""
import base64
import secrets
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import mfa
from app.database import migrate
from app.main import create_app, lock_user
from app.manage import reset_mfa, rewrap_mfa_secrets, set_password
from app.models import MfaRecoveryCode, User, now
from app.settings import Settings

ORIGIN = "http://testserver"
PREFIX = "/api/v1"
PASSWORD = secrets.token_urlsafe(18)  # generated per run; never a stored credential
EMAIL = "owner@example.com"


def expect(condition: object, message: str = "expectation failed") -> None:
    if not condition:
        raise AssertionError(message)


def settings(database: str = "sqlite://", **overrides: Any) -> Settings:
    values: dict[str, Any] = {"session_rate_limit": 1000, "auth_rate_limit": 1000, "write_rate_limit": 1000}
    values.update(overrides)
    return Settings(_env_file=None, database_url=SecretStr(database),
                    session_secret=SecretStr(secrets.token_urlsafe(48)),
                    public_origin=ORIGIN, secure_cookies=False, cookie_name="test-session", **values)


@pytest.fixture
def clients() -> Iterator[Callable[..., Any]]:
    built: list[Any] = []

    def make(**overrides: Any) -> Any:
        app = create_app(settings(**overrides))
        migrate(app.state.engine)
        built.append(app)
        return app

    yield make
    for app in built:
        app.state.engine.dispose()


def anonymous(client: TestClient) -> dict[str, str]:
    return {"Origin": ORIGIN, "X-CSRF-Token": client.get(PREFIX + "/auth/session").json()["csrf"]}


def headers_for(body: dict[str, Any]) -> dict[str, str]:
    return {"Origin": ORIGIN, "X-CSRF-Token": body["csrf"]}


def register(client: TestClient) -> dict[str, str]:
    result = client.post(PREFIX + "/auth/register", headers=anonymous(client),
                         json={"name": "Test person", "email": EMAIL, "password": PASSWORD})
    expect(result.status_code == 201, result.text)
    return headers_for(result.json())


def login(client: TestClient) -> dict[str, Any]:
    result = client.post(PREFIX + "/auth/login", headers=anonymous(client), json={"email": EMAIL, "password": PASSWORD})
    expect(result.status_code == 200, result.text)
    return dict(result.json())


def enroll(client: TestClient, headers: dict[str, str]) -> tuple[str, list[str]]:
    started = client.post(PREFIX + "/auth/mfa/enroll", headers=headers, json={"password": PASSWORD})
    expect(started.status_code == 200, started.text)
    secret = started.json()["secret"]
    expect(started.json()["uri"].startswith("otpauth://totp/"))
    confirmed = client.post(PREFIX + "/auth/mfa/confirm", headers=headers, json={"code": mfa.code_at(secret, now())})
    expect(confirmed.status_code == 200, confirmed.text)
    expect(confirmed.json()["user"]["mfa_enabled"] is True)
    return secret, list(confirmed.json()["recovery_codes"])


def next_code(secret: str) -> str:
    return mfa.code_at(secret, now() + mfa.STEP_SECONDS)


def verify(client: TestClient, pending: dict[str, Any], **body: str) -> int:
    return client.post(PREFIX + "/auth/mfa/verify", headers=headers_for(pending), json=body).status_code


def test_totp_matches_rfc6238_reference_vector() -> None:
    # RFC 6238 appendix B: SHA-1 seed "12345678901234567890" at T=59 gives 94287082; six digits keep 287082.
    seed = base64.b32encode(b"12345678901234567890").decode().rstrip("=")
    expect(mfa.code_at(seed, 59) == "287082")
    expect(mfa.verify(seed, "287082", 59, 0, None) == 1)
    expect(mfa.verify(seed, "287082", 59, 0, 1) is None, "same step must count as a replay")


def test_setup_reload_keeps_key_until_explicit_restart(clients: Callable[..., Any]) -> None:
    # Owner defect 2026-12-09: a second setup request (page reload) silently replaced the key,
    # so the authenticator entry made from the first key could never confirm.
    with TestClient(clients()) as client:
        headers = register(client)
        borrowed = client.post(PREFIX + "/auth/mfa/enroll", headers=headers, json={"password": secrets.token_urlsafe(18)})
        expect(borrowed.status_code == 401 and borrowed.json()["detail"]["code"] == "invalid_credentials",
               "a borrowed session must not start setup without the password")
        first = client.post(PREFIX + "/auth/mfa/enroll", headers=headers, json={"password": PASSWORD}).json()
        stolen = client.post(PREFIX + "/auth/mfa/enroll", headers=headers, json={"password": secrets.token_urlsafe(18)})
        expect(stolen.status_code == 401 and "secret" not in stolen.text,
               "a borrowed session must not read the pending key without the password")
        expect(client.post(PREFIX + "/auth/mfa/enroll", headers=headers).status_code == 422, "the password is required")
        again = client.post(PREFIX + "/auth/mfa/enroll", headers=headers, json={"password": PASSWORD}).json()
        expect(again["secret"] == first["secret"] and again["uri"] == first["uri"], "reload must re-show the same key")
        rows = first["qr"]
        expect(len(rows) >= 21 and all(len(row) == len(rows) for row in rows), "QR is a square module grid")
        expect(set("".join(rows)) <= {"0", "1"} and rows == mfa.qr_modules(first["uri"]), "QR encodes the setup URI")
        restarted = client.post(PREFIX + "/auth/mfa/enroll", headers=headers,
                                json={"password": PASSWORD, "restart": True}).json()
        expect(restarted["secret"] != first["secret"], "explicit restart issues a new key")
        stale = client.post(PREFIX + "/auth/mfa/confirm", headers=headers,
                            json={"code": mfa.code_at(first["secret"], now())})
        # The old and new keys could share a code by chance (about 3 in a million).
        expect(stale.status_code == 401, "the replaced key no longer confirms")
        ok = client.post(PREFIX + "/auth/mfa/confirm", headers=headers,
                         json={"code": mfa.code_at(restarted["secret"], now())})
        expect(ok.status_code == 200, ok.text)
        expect(client.post(PREFIX + "/auth/mfa/enroll", headers=headers,
                           json={"password": PASSWORD, "restart": True}).status_code == 409,
               "restart cannot replace an enabled factor")
        disabled = client.post(PREFIX + "/auth/mfa/disable", headers=headers,
                               json={"code": mfa.code_at(restarted["secret"], now() + mfa.STEP_SECONDS)})
        expect(disabled.status_code == 200, disabled.text)
        fresh = client.post(PREFIX + "/auth/mfa/enroll", headers=headers, json={"password": PASSWORD}).json()
        expect(fresh["secret"] not in (first["secret"], restarted["secret"]), "setup after turning off issues a new key")


def test_enrollment_requires_valid_code_and_password(clients: Callable[..., Any]) -> None:
    with TestClient(clients()) as client:
        headers = register(client)
        secret = client.post(PREFIX + "/auth/mfa/enroll", headers=headers, json={"password": PASSWORD}).json()["secret"]
        current = mfa.code_at(secret, now())
        wrong_code = str((int(current) + 1) % 1_000_000).zfill(6)
        wrong = client.post(PREFIX + "/auth/mfa/confirm", headers=headers, json={"code": wrong_code, "password": PASSWORD})
        # A neighbouring step could coincide with wrong_code; that chance is about 2 in a million.
        expect(wrong.status_code == 401 and wrong.json()["detail"]["code"] == "invalid_code", wrong.text)
        no_password = client.post(PREFIX + "/auth/mfa/confirm", headers=headers,
                                  json={"code": current, "password": secrets.token_urlsafe(18)})
        expect(no_password.status_code == 401 and no_password.json()["detail"]["code"] == "invalid_credentials",
               "a wrong password sent with the code is still refused")
        expect(client.get(PREFIX + "/auth/session").json()["user"]["mfa_enabled"] is False)
        ok = client.post(PREFIX + "/auth/mfa/confirm", headers=headers, json={"code": current, "password": PASSWORD})
        expect(ok.status_code == 200 and len(ok.json()["recovery_codes"]) == 10, ok.text)
        expect(client.post(PREFIX + "/auth/mfa/enroll", headers=headers, json={"password": PASSWORD}).status_code == 409)


def test_password_alone_grants_no_access_until_second_factor(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as first, TestClient(app) as second:
        headers = register(first)
        secret, _ = enroll(first, headers)
        expect(first.post(PREFIX + "/workspaces", headers=headers, json={"name": "Private"}).status_code == 201)
        pending = login(second)
        expect(pending["user"] is None and pending["mfa_required"] is True)
        expect(second.get(PREFIX + "/workspaces").status_code == 401, "pending session must not read")
        write = second.post(PREFIX + "/workspaces", headers=headers_for(pending), json={"name": "Intruder"})
        expect(write.status_code == 401, "pending session must not write")
        expect(second.get(PREFIX + "/auth/session").json()["mfa_required"] is True)
        old_cookie = second.cookies.get("test-session")
        expect(verify(second, pending, code="12345") == 422)
        expect(verify(second, pending, code=next_code(secret)) == 200)
        expect(second.cookies.get("test-session") != old_cookie, "session must rotate")
        expect([w["name"] for w in second.get(PREFIX + "/workspaces").json()] == ["Private"])


def test_code_replay_and_recovery_code_reuse_are_rejected(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as first, TestClient(app) as second, TestClient(app) as third:
        secret, codes = enroll(first, register(first))
        code = next_code(secret)
        expect(verify(second, login(second), code=code) == 200)
        pending = login(third)
        expect(verify(third, pending, code=code) == 401, "replayed code must fail")
        formatted = codes[0][:4] + "-" + codes[0][4:8].lower() + "-" + codes[0][8:]
        expect(verify(third, pending, recovery_code=formatted) == 200)
        expect(verify(third, login(third), recovery_code=codes[0]) == 401, "recovery code must be single use")


def test_locked_read_sees_a_step_consumed_by_a_concurrent_request(clients: Callable[..., Any]) -> None:
    """Concurrent replay regression: request B may already hold a copy of the user when
    request A consumes a step and commits. The locked read must return A's value."""
    app = clients()
    with TestClient(app) as client:
        enroll(client, register(client))
    with Session(app.state.engine) as request_b, Session(app.state.engine) as request_a:
        stale = request_b.scalar(select(User))
        expect(stale is not None)
        user_id, before = stale.id, stale.mfa_last_step
        request_a.execute(update(User).where(User.id == user_id).values(mfa_last_step=(before or 0) + 1))
        request_a.commit()
        plain = request_b.scalar(select(User).where(User.id == user_id))
        expect(plain is not None and plain.mfa_last_step == before,
               "precondition: an ordinary read returns the stale identity-mapped copy")
        locked = lock_user(request_b, user_id)
        expect(locked is not None and locked.mfa_last_step == (before or 0) + 1,
               "the locked read must see the step another request consumed")


def test_enabling_revokes_other_sessions(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as first, TestClient(app) as second:
        register(first)
        login(second)
        expect(second.get(PREFIX + "/workspaces").status_code == 200)
        enroll(first, anonymous(first))
        expect(second.get(PREFIX + "/workspaces").status_code == 401, "other session must be revoked")
        expect(first.get(PREFIX + "/workspaces").status_code == 200, "enrolling session stays valid")


def test_wrong_codes_share_the_sign_in_rate_limit(clients: Callable[..., Any]) -> None:
    # Registration, setup start (password check), setup confirmation and the password step
    # use 4 of the 7 attempts.
    app = clients(auth_rate_limit=7)
    with TestClient(app) as first, TestClient(app) as second, TestClient(app) as third:
        enroll(first, register(first))
        pending = login(second)
        statuses = [verify(second, pending, recovery_code="WRONGWRONGWR") for _ in range(4)]
        expect(statuses == [401, 401, 401, 429], str(statuses))
        csrf = third.get(PREFIX + "/auth/session").json()["csrf"]
        password_after_codes = third.post(PREFIX + "/auth/login", json={"email": EMAIL, "password": PASSWORD},
                                          headers={"Origin": ORIGIN, "X-CSRF-Token": csrf})
        expect(password_after_codes.status_code == 429, "code guesses spend the password budget too")


def test_non_ascii_digits_are_refused_not_crashed(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as first, TestClient(app) as second:
        enroll(first, register(first))
        pending = login(second)
        for code in ["١٢٣٤٥٦", "１２３４５６"]:
            expect(verify(second, pending, code=code) == 401, "non-ASCII digits must be an ordinary wrong code")


def test_consecutive_failures_lock_codes_but_recovery_still_works(clients: Callable[..., Any]) -> None:
    app = clients(mfa_max_failures=3)
    with TestClient(app) as first, TestClient(app) as second:
        secret, codes = enroll(first, register(first))
        pending = login(second)
        good = next_code(secret)
        wrong = str((int(good) + 500_000) % 1_000_000).zfill(6)
        expect([verify(second, pending, code=wrong) for _ in range(3)] == [401, 401, 401])
        locked = second.post(PREFIX + "/auth/mfa/verify", headers=headers_for(pending), json={"code": good})
        expect(locked.status_code == 423 and locked.json()["detail"]["code"] == "mfa_locked", locked.text)
        expect(verify(second, pending, recovery_code=codes[0]) == 200, "recovery code must still work")
        with Session(app.state.engine) as db:
            expect(db.scalar(select(User.mfa_failures)) == 0, "success must reset the failure count")


def test_disable_requires_current_code(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as client:
        headers = register(client)
        secret, _ = enroll(client, headers)
        refused = client.post(PREFIX + "/auth/mfa/disable", headers=headers, json={"recovery_code": "WRONGWRONGWR"})
        expect(refused.status_code == 401)
        done = client.post(PREFIX + "/auth/mfa/disable", headers=headers, json={"code": next_code(secret)})
        expect(done.status_code == 200 and done.json()["user"]["mfa_enabled"] is False, done.text)
        with Session(app.state.engine) as db:
            expect(db.scalar(select(MfaRecoveryCode)) is None, "recovery codes must be removed")


def test_revoking_all_sessions_ends_pending_sign_ins(clients: Callable[..., Any]) -> None:
    app = clients(mfa_required_for_owners=True)
    with TestClient(app) as owner, TestClient(app) as attacker:
        headers = register(owner)
        secret, _ = enroll(owner, headers)
        pending = login(attacker)
        expect(owner.post(PREFIX + "/auth/revoke-sessions", headers=headers).status_code == 204)
        expect(verify(attacker, pending, code=next_code(secret)) == 401, "pending sign-in must be ended")


def test_unreadable_secret_asks_for_reenrollment(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as first, TestClient(app) as second:
        secret, codes = enroll(first, register(first))
        with Session(app.state.engine) as db:
            db.execute(update(User).values(mfa_secret=mfa.SecretBox(secrets.token_urlsafe(48)).seal(secret)))
            db.commit()
        pending = login(second)
        refused = second.post(PREFIX + "/auth/mfa/verify", headers=headers_for(pending), json={"code": next_code(secret)})
        expect(refused.status_code == 409 and refused.json()["detail"]["code"] == "mfa_reenrollment_required", refused.text)
        expect(verify(second, pending, recovery_code=codes[0]) == 200, "recovery codes remain usable")


def test_secret_is_encrypted_at_rest_and_codes_hashed(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as client:
        secret, codes = enroll(client, register(client))
        with Session(app.state.engine) as db:
            stored = db.scalar(select(User.mfa_secret))
            hashes = set(db.scalars(select(MfaRecoveryCode.code_hash)))
        expect(stored and secret not in stored, "secret must not be stored readable")
        expect(not hashes & set(codes), "recovery codes must be stored hashed")


def test_owner_enrollment_policy_blocks_owner_writes_until_enrolled(clients: Callable[..., Any]) -> None:
    app = clients(mfa_required_for_owners=True)
    with TestClient(app) as client:
        headers = register(client)
        expect(client.post(PREFIX + "/workspaces", headers=headers, json={"name": "Team"}).status_code == 201)
        blocked = client.post(PREFIX + "/workspaces", headers=headers, json={"name": "Second"})
        expect(blocked.status_code == 403 and blocked.json()["detail"]["code"] == "mfa_enrollment_required")
        expect(client.get(PREFIX + "/workspaces").status_code == 200, "reads stay available")
        expect(client.post(PREFIX + "/auth/revoke-sessions", headers=headers).status_code == 204,
               "signing out everywhere must stay available")


@pytest.mark.parametrize("field,value", [("mfa_window_steps", -1), ("mfa_window_steps", 3),
                                         ("mfa_recovery_codes", 0), ("mfa_pending_minutes", 0),
                                         ("mfa_max_failures", 0), ("mfa_issuer", "Synq:Harbor"),
                                         ("mfa_issuer", " "), ("mfa_issuer", "x" * 65)])
def test_unsafe_mfa_settings_are_refused(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        settings(**{field: value})


def test_operator_reset_turns_mfa_off_and_ends_every_session(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as first, TestClient(app) as second:
        enroll(first, register(first))
        pending = login(second)
        with Session(app.state.engine) as db, db.begin():
            reset_mfa(db, EMAIL.upper())
        expect(first.get(PREFIX + "/workspaces").status_code == 401, "signed-in session must end")
        expect(verify(second, pending, code="000000") == 401, "pending sign-in must end")
        with Session(app.state.engine) as db:
            user = db.scalar(select(User).where(User.email == EMAIL))
            expect(user is not None and user.mfa_enabled_at is None and user.mfa_secret is None
                   and user.mfa_failures == 0, "MFA state must be cleared")
            expect(db.scalar(select(MfaRecoveryCode)) is None, "recovery codes must be deleted")
        old_password = second.post(PREFIX + "/auth/login", headers=anonymous(second),
                                   json={"email": EMAIL, "password": PASSWORD})
        expect(old_password.status_code == 401, "the reset must disable the known password")
        replacement = secrets.token_urlsafe(18)
        with pytest.raises(ValueError):
            with Session(app.state.engine) as db, db.begin():
                set_password(db, EMAIL, "short")
        with Session(app.state.engine) as db, db.begin():
            set_password(db, EMAIL, replacement)
        signed_in = second.post(PREFIX + "/auth/login", headers=anonymous(second),
                                json={"email": EMAIL, "password": replacement})
        expect(signed_in.status_code == 200 and signed_in.json()["user"] is not None,
               "the operator-set password signs in without a second factor")


def test_set_password_ends_every_session(clients: Callable[..., Any]) -> None:
    app = clients()
    with TestClient(app) as first:
        register(first)
        with Session(app.state.engine) as db, db.begin():
            set_password(db, EMAIL, secrets.token_urlsafe(18))
        expect(first.get(PREFIX + "/workspaces").status_code == 401, "existing sessions must end")


def test_rewrap_moves_secrets_to_the_new_session_secret(clients: Callable[..., Any]) -> None:
    app = clients()
    old_secret, new_secret = secrets.token_urlsafe(48), secrets.token_urlsafe(48)
    with TestClient(app) as client:
        register(client)
    totp = mfa.new_secret()
    with Session(app.state.engine) as db, db.begin():
        db.execute(update(User).values(mfa_secret=mfa.SecretBox(old_secret).seal(totp)))
    with Session(app.state.engine) as db, db.begin():
        expect(rewrap_mfa_secrets(db, old_secret, new_secret) == (1, 0), "one secret re-encrypted")
    with Session(app.state.engine) as db, db.begin():
        expect(rewrap_mfa_secrets(db, old_secret, new_secret) == (0, 0), "re-running changes nothing")
    with Session(app.state.engine) as db, db.begin():
        expect(rewrap_mfa_secrets(db, secrets.token_urlsafe(48), new_secret) == (0, 0),
               "secrets already under the new key are skipped")
        db.execute(update(User).values(mfa_secret=mfa.SecretBox(secrets.token_urlsafe(48)).seal(totp)))
        expect(rewrap_mfa_secrets(db, old_secret, new_secret) == (0, 1), "unreadable secrets are counted")
        db.execute(update(User).values(mfa_secret=mfa.SecretBox(new_secret).seal(totp)))
    with Session(app.state.engine) as db:
        sealed = db.scalar(select(User.mfa_secret))
        expect(sealed is not None and mfa.SecretBox(new_secret).open(sealed) == totp, "secret survives")
