"""Same-origin authenticated collaboration API. No model or shell execution."""
import asyncio
import hmac
import re
from collections.abc import Iterator
from typing import Annotated, Any, NoReturn

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from pwdlib import PasswordHash
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import mfa
from .assistant import install_assistant_routes
from .brain_api import install_brain_routes
from .database import bind_tenant, make_engine, schema_current
from .events import install_event_routes
from .files import install_file_routes
from .github import install_github_routes
from .models import (
    SESSION_CLIENT_MAX,
    Approval,
    Artifact,
    AuditEvent,
    ContactRequest,
    Delivery,
    Invitation,
    LoginSession,
    Membership,
    Message,
    MfaRecoveryCode,
    Preferences,
    RateBucket,
    ReleaseIntent,
    Task,
    User,
    Workspace,
    now,
)
from .operations import install_operations
from .provider import Provider
from .rooms import DIRECT_AUDIT_PREFIX, install_room_routes, record_mentions
from .schedules import install_schedule_routes
from .schemas import (
    TEXT_MAX,
    AcceptInvitation,
    ApprovalInput,
    ArtifactInput,
    ContactInput,
    Credentials,
    InvitationInput,
    MfaConfirmation,
    MfaEnrollment,
    MfaVerification,
    PostInput,
    PreferencesInput,
    Registration,
    TaskChange,
    TaskInput,
    WorkspaceInput,
)
from .security import BodyLimit, csrf_token, token, token_hash, upload_admission
from .settings import Settings, get_settings

# Characters of the token hash used as a session's public id in the account session list.
SESSION_ID_LENGTH = 16

def reject(status: int, code: str) -> NoReturn:
    raise HTTPException(status_code=status, detail={"code": code})


def lock_user(db: Session, user_id: str) -> User | None:
    """Row-locked read that refreshes any copy already in the session.

    populate_existing: the identity map may hold a copy read before the lock was
    granted; second-factor replay protection depends on values read under the lock.
    """
    return db.scalar(select(User).where(User.id == user_id).with_for_update()
                     .execution_options(populate_existing=True))


def create_app(settings: Settings | None = None, provider: Provider | None = None) -> FastAPI:
    config = settings or get_settings()
    engine = make_engine(config)
    app = FastAPI(title=config.api_title, version=config.release,
                  docs_url=None,
                  openapi_url=config.api_prefix + "/openapi.json", redoc_url=None)
    app.state.engine, app.state.settings = engine, config
    password_hash = PasswordHash.recommended()
    dummy_password = password_hash.hash(token())
    secret = config.session_secret.get_secret_value()
    secret_box = mfa.SecretBox(secret)
    prefix = config.api_prefix

    def database() -> Iterator[Session]:
        with Session(engine, expire_on_commit=False) as db:
            try:
                yield db
                db.commit()
            except Exception:
                db.rollback()
                raise

    def throttle(key: str, limit: int) -> None:
        window = now() // config.rate_window_seconds
        identity = token_hash(str(window) + ":" + key)
        with Session(engine) as db:
            db.execute(delete(RateBucket).where(RateBucket.expires_at < now()))
            # Atomic increment; unique insertion races reject rather than exceed the cap.
            result = db.execute(update(RateBucket).where(RateBucket.id == identity)
                                .values(count=RateBucket.count + 1).returning(RateBucket.count))
            count = result.scalar_one_or_none()
            if count is None:
                db.add(RateBucket(id=identity, count=1,
                                  expires_at=(window + 1) * config.rate_window_seconds))
                try:
                    db.commit()
                except IntegrityError:
                    reject(429, "rate_limit")
                count = 1
            else:
                db.commit()
            if count > limit:
                reject(429, "rate_limit")

    def session_record(request: Request, db: Session) -> LoginSession:
        raw = request.cookies.get(config.cookie_name, "")
        session = db.get(LoginSession, token_hash(raw)) if raw else None
        if not session or session.expires_at <= now():
            reject(401, "authentication_required")
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            expected = csrf_token(secret, raw)
            if (request.headers.get("origin") != config.public_origin
                    or not hmac.compare_digest(request.headers.get("x-csrf-token", ""), expected)):
                reject(403, "csrf_failed")
        return session

    def account(request: Request, db: Annotated[Session, Depends(database, scope="function")]) -> User:
        """Fully signed-in user; pending second-factor sessions have no user."""
        session = session_record(request, db)
        user = db.get(User, session.user_id) if session.user_id else None
        if not user:
            reject(401, "authentication_required")
        # From here the database itself limits tenant rows to this user's workspaces.
        bind_tenant(db, user_id=user.id)
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            throttle("write:" + user.id, config.write_rate_limit)
        return user

    def actor(request: Request, user: Annotated[User, Depends(account)],
              db: Annotated[Session, Depends(database, scope="function")]) -> User:
        """Account plus policy: owners may be required to enroll before changing anything."""
        if (config.mfa_required_for_owners and user.mfa_enabled_at is None
                and request.method not in {"GET", "HEAD", "OPTIONS"}
                and db.scalar(select(Membership.user_id).where(Membership.user_id == user.id,
                                                              Membership.role == "owner").limit(1))):
            reject(403, "mfa_enrollment_required")
        return user

    def member(db: Session, workspace_id: str, user: User,
               roles: set[str] | None = None) -> Membership:
        membership = db.get(Membership, (workspace_id, user.id))
        if not membership:
            reject(404, "not_found")
        if roles and membership.role not in roles:
            reject(403, "permission_denied")
        return membership

    def task_record(db: Session, workspace_id: str, task_id: str, revision: int) -> Task:
        task = db.scalar(select(Task).where(Task.id == task_id, Task.workspace_id == workspace_id)
                         .with_for_update())
        if not task:
            reject(404, "not_found")
        if task.revision != revision:
            reject(409, "stale_revision")
        pending_release = db.scalar(select(ReleaseIntent.id).join(Delivery)
                                   .where(Delivery.task_id == task.id,
                                          ReleaseIntent.status.in_(["queued", "applying", "uncertain"])))
        if pending_release:
            reject(409, "release_in_progress")
        return task

    def audit(db: Session, workspace: str, user: User, action: str, resource: str) -> None:
        db.add(AuditEvent(workspace_id=workspace, actor_id=user.id,
                          action=action, resource_id=resource))

    def new_session(db: Session, response: Response, user_id: str | None, request: Request | None = None) -> str:
        raw = token()
        client = request.headers.get("user-agent", "")[:SESSION_CLIENT_MAX] if request and user_id else None
        db.add(LoginSession(token_hash=token_hash(raw), user_id=user_id, created_at=now() if user_id else None,
                            client=client or None, expires_at=now() + config.session_hours * 3600))
        response.set_cookie(config.cookie_name, raw, httponly=True, secure=config.secure_cookies,
                            samesite="lax", path="/", max_age=config.session_hours * 3600)
        return csrf_token(secret, raw)

    def user_data(user: User) -> dict[str, Any]:
        return {"id": user.id, "name": user.name, "email": user.email,
                "mfa_enabled": user.mfa_enabled_at is not None}

    def record_failure(db: Session, locked: User) -> NoReturn:
        """Count the failure and commit while this request still holds the row lock.

        A concurrent request waiting on the lock then re-reads the new count, so the
        cap cannot be exceeded. Callers have written nothing else in this transaction.
        """
        # A SQL increment is atomic even on SQLite, where FOR UPDATE is a no-op.
        db.execute(update(User).where(User.id == locked.id).values(mfa_failures=User.mfa_failures + 1))
        db.commit()
        reject(401, "invalid_code")

    def shared_budget(db: Session, user_id: str) -> None:
        """Code and password checks draw on the same per-account budget as sign-in."""
        email = db.scalar(select(User.email).where(User.id == user_id))
        throttle("auth:" + (email or user_id), config.auth_rate_limit)

    def second_factor(db: Session, user_id: str, code: str | None, recovery: str | None) -> User:
        """Consume one unused TOTP step or one unused recovery code, or refuse."""
        shared_budget(db, user_id)
        locked = lock_user(db, user_id)
        if locked is None or locked.mfa_enabled_at is None or locked.mfa_secret is None:
            reject(401, "invalid_code")
        if code:
            if locked.mfa_failures >= config.mfa_max_failures:
                reject(423, "mfa_locked")
            try:
                secret_value = secret_box.open(locked.mfa_secret)
            except ValueError:
                reject(409, "mfa_reenrollment_required")
            step = mfa.verify(secret_value, code, now(), config.mfa_window_steps, locked.mfa_last_step)
            if step is None:
                record_failure(db, locked)
            locked.mfa_last_step = step
        elif recovery:
            used = db.execute(update(MfaRecoveryCode)
                              .where(MfaRecoveryCode.code_hash == token_hash(mfa.normalize_recovery(recovery)),
                                     MfaRecoveryCode.user_id == locked.id,
                                     MfaRecoveryCode.used_at.is_(None))
                              .values(used_at=now()).returning(MfaRecoveryCode.code_hash))
            if used.scalar_one_or_none() is None:
                record_failure(db, locked)
        else:
            reject(422, "invalid_input")
        locked.mfa_failures = 0
        return locked

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, __: RequestValidationError) -> JSONResponse:
        return JSONResponse({"detail": {"code": "invalid_input"}}, status_code=422)

    @app.exception_handler(StaleDataError)
    async def stale_error(_: Request, __: StaleDataError) -> JSONResponse:
        return JSONResponse({"detail": {"code": "stale_revision"}}, status_code=409)

    @app.exception_handler(IntegrityError)
    async def conflict_error(_: Request, __: IntegrityError) -> JSONResponse:
        return JSONResponse({"detail": {"code": "conflict"}}, status_code=409)

    @app.middleware("http")
    async def headers(request: Request, call_next: Any) -> Response:
        response: Response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        return response

    @app.get(prefix + "/health")
    def health(db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, str]:
        db.execute(text("SELECT 1"))
        if not schema_current(db.connection()):
            reject(503, "migration_required")
        return {"status": "available", "release": config.release}

    @app.get(prefix + "/auth/session")
    def current_session(request: Request, response: Response,
                        db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, Any]:
        # Proxy identity is deliberately not accepted from arbitrary forwarded headers.
        raw = request.cookies.get(config.cookie_name, "")
        session = db.get(LoginSession, token_hash(raw)) if raw else None
        valid_session = session is not None and session.expires_at > now()
        host = request.client.host if request.client else "unknown"
        # An established browser has its own budget even when a trusted reverse
        # proxy connects every request from the same loopback address.
        throttle("session:" + (token_hash(raw) if valid_session else host), config.session_rate_limit)
        db.execute(delete(LoginSession).where(LoginSession.expires_at < now()))
        if session and session.expires_at > now():
            user = db.get(User, session.user_id) if session.user_id else None
            result: dict[str, Any] = {"user": user_data(user) if user else None, "csrf": csrf_token(secret, raw)}
            if session.pending_user_id is not None:
                result["mfa_required"] = True
            return result
        return {"user": None, "csrf": new_session(db, response, None)}

    @app.post(prefix + "/auth/register", status_code=201)
    def register(payload: Registration, request: Request, response: Response,
                 db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, Any]:
        old = session_record(request, db)
        if not config.registration_enabled:
            reject(403, "registration_closed")
        email = str(payload.email).lower()
        throttle("registration:" + token_hash(request.cookies.get(config.cookie_name, "")), config.auth_rate_limit)
        throttle("auth:" + email, config.auth_rate_limit)
        if db.scalar(select(User.id).where(User.email == email)):
            reject(409, "account_unavailable")
        user = User(email=email, name=payload.name, password_hash=password_hash.hash(payload.password))
        db.add(user)
        db.flush()
        db.delete(old)
        return {"user": user_data(user), "csrf": new_session(db, response, user.id, request)}

    @app.post(prefix + "/auth/login")
    def login(payload: Credentials, request: Request, response: Response,
              db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, Any]:
        old = session_record(request, db)
        email = str(payload.email).lower()
        throttle("auth:" + email, config.auth_rate_limit)
        user = db.scalar(select(User).where(User.email == email))
        if not password_hash.verify(payload.password, user.password_hash if user else dummy_password):
            reject(401, "invalid_credentials")
        if user is None:  # unreachable: the dummy hash never verifies; narrows the type
            reject(401, "invalid_credentials")
        db.delete(old)
        if user.mfa_enabled_at is not None:
            raw = token()
            db.add(LoginSession(token_hash=token_hash(raw), user_id=None, pending_user_id=user.id,
                                expires_at=now() + config.mfa_pending_minutes * 60))
            response.set_cookie(config.cookie_name, raw, httponly=True, secure=config.secure_cookies,
                                samesite="lax", path="/", max_age=config.mfa_pending_minutes * 60)
            return {"user": None, "mfa_required": True, "csrf": csrf_token(secret, raw)}
        return {"user": user_data(user), "csrf": new_session(db, response, user.id, request)}

    @app.post(prefix + "/auth/mfa/verify")
    def verify_second_factor(payload: MfaVerification, request: Request, response: Response,
                             db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, Any]:
        pending = session_record(request, db)
        if pending.pending_user_id is None:
            reject(409, "no_pending_sign_in")
        user = second_factor(db, pending.pending_user_id, payload.code, payload.recovery_code)
        db.delete(pending)
        return {"user": user_data(user), "csrf": new_session(db, response, user.id, request)}

    @app.post(prefix + "/auth/mfa/enroll")
    def enroll_second_factor(user: Annotated[User, Depends(account)],
                             db: Annotated[Session, Depends(database, scope="function")],
                             payload: MfaEnrollment) -> dict[str, Any]:
        throttle("mfa-enroll:" + user.id, config.auth_rate_limit)
        locked = lock_user(db, user.id)
        if locked is None or locked.mfa_enabled_at is not None:
            reject(409, "mfa_already_enabled")
        shared_budget(db, locked.id)  # password guesses share the sign-in budget
        if not password_hash.verify(payload.password, locked.password_hash):
            reject(401, "invalid_credentials")
        value: str | None = None
        if locked.mfa_secret is not None and not payload.restart:
            # Same signed-in user, unconfirmed key: re-show it instead of silently replacing it.
            try:
                value = secret_box.open(locked.mfa_secret)
            except ValueError:
                value = None
        if value is None:
            value = mfa.new_secret()
            locked.mfa_secret, locked.mfa_last_step = secret_box.seal(value), None
        uri = mfa.setup_uri(value, config.mfa_issuer, locked.email)
        return {"secret": value, "uri": uri, "qr": mfa.qr_modules(uri)}

    @app.post(prefix + "/auth/mfa/confirm")
    def confirm_second_factor(payload: MfaConfirmation, request: Request, user: Annotated[User, Depends(account)],
                              db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, Any]:
        shared_budget(db, user.id)
        locked = lock_user(db, user.id)
        if locked is None or locked.mfa_enabled_at is not None or locked.mfa_secret is None:
            reject(409, "mfa_enrollment_unavailable")
        if payload.password is not None and not password_hash.verify(payload.password, locked.password_hash):
            reject(401, "invalid_credentials")
        try:
            secret_value = secret_box.open(locked.mfa_secret)
        except ValueError:
            reject(409, "mfa_enrollment_unavailable")
        step = mfa.verify(secret_value, payload.code, now(), config.mfa_window_steps, None)
        if step is None:
            reject(401, "invalid_code")
        locked.mfa_enabled_at, locked.mfa_last_step, locked.mfa_failures = now(), step, 0
        codes = mfa.recovery_codes(config.mfa_recovery_codes)
        db.execute(delete(MfaRecoveryCode).where(MfaRecoveryCode.user_id == locked.id))
        db.add_all(MfaRecoveryCode(code_hash=token_hash(code), user_id=locked.id) for code in codes)
        current = token_hash(request.cookies.get(config.cookie_name, ""))
        db.execute(delete(LoginSession).where(LoginSession.user_id == locked.id,
                                              LoginSession.token_hash != current))
        return {"user": user_data(locked), "recovery_codes": codes}

    @app.post(prefix + "/auth/mfa/disable")
    def disable_second_factor(payload: MfaVerification, user: Annotated[User, Depends(account)],
                              db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, Any]:
        if user.mfa_enabled_at is None:
            reject(409, "mfa_not_enabled")
        locked = second_factor(db, user.id, payload.code, payload.recovery_code)
        locked.mfa_secret = locked.mfa_enabled_at = locked.mfa_last_step = None
        db.execute(delete(MfaRecoveryCode).where(MfaRecoveryCode.user_id == locked.id))
        return {"user": user_data(locked)}

    @app.get(prefix + "/auth/sessions")
    def list_sessions(request: Request, user: Annotated[User, Depends(account)],
                      db: Annotated[Session, Depends(database, scope="function")]) -> list[dict[str, Any]]:
        current = token_hash(request.cookies.get(config.cookie_name, ""))
        records = db.scalars(select(LoginSession).where(LoginSession.user_id == user.id,
                                                        LoginSession.expires_at > now())
                             .order_by(LoginSession.created_at.desc().nulls_last()).limit(config.list_limit))
        # The public id is a prefix of the token hash: it identifies a row, never the token.
        return [{"id": record.token_hash[:SESSION_ID_LENGTH], "created_at": record.created_at,
                 "expires_at": record.expires_at, "client": record.client,
                 "current": record.token_hash == current} for record in records]

    @app.delete(prefix + "/auth/sessions/{session_id}", status_code=204)
    def end_session(session_id: str, request: Request, user: Annotated[User, Depends(account)],
                    db: Annotated[Session, Depends(database, scope="function")]) -> None:
        if len(session_id) != SESSION_ID_LENGTH or not all(c in "0123456789abcdef" for c in session_id):
            reject(404, "not_found")
        current = token_hash(request.cookies.get(config.cookie_name, ""))
        if current.startswith(session_id):
            reject(409, "use_sign_out")
        ended = db.execute(delete(LoginSession).where(LoginSession.user_id == user.id,
                                                      LoginSession.token_hash.startswith(session_id))
                           .returning(LoginSession.token_hash)).all()
        if not ended:
            reject(404, "not_found")

    @app.post(prefix + "/auth/logout", status_code=204)
    def logout(request: Request, response: Response,
               db: Annotated[Session, Depends(database, scope="function")]) -> None:
        db.delete(session_record(request, db))
        response.delete_cookie(config.cookie_name, path="/", secure=config.secure_cookies,
                               httponly=True, samesite="lax")

    @app.get(prefix + "/workspaces")
    def workspaces(user: Annotated[User, Depends(actor)], db: Annotated[Session, Depends(database, scope="function")]) -> list[dict[str, str]]:
        records = db.execute(select(Workspace, Membership).join(Membership)
                             .where(Membership.user_id == user.id)
                             .order_by(Workspace.created_at).limit(config.list_limit))
        return [{"id": w.id, "name": w.name, "role": m.role} for w, m in records]

    @app.post(prefix + "/workspaces", status_code=201)
    def create_workspace(payload: WorkspaceInput, user: Annotated[User, Depends(actor)],
                         db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, str]:
        count = db.scalar(select(func.count()).select_from(Membership).where(Membership.user_id == user.id))
        if count and count >= config.list_limit:
            reject(409, "collection_limit")
        workspace = Workspace(name=payload.name, owner_id=user.id)
        db.add(workspace)
        db.flush()
        db.add(Membership(workspace_id=workspace.id, user_id=user.id, role="owner"))
        # Row security admits workspace rows only once the membership exists, so it is
        # written before the audit event (the unit of work would not order them).
        db.flush()
        audit(db, workspace.id, user, "workspace.created", workspace.id)
        return {"id": workspace.id, "name": workspace.name, "role": "owner"}

    @app.post(prefix + "/workspaces/{workspace_id}/invitations", status_code=201)
    def invite(workspace_id: str, payload: InvitationInput, user: Annotated[User, Depends(actor)],
               db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, Any]:
        member(db, workspace_id, user, {"owner"})
        count = db.scalar(select(func.count()).select_from(Membership).where(Membership.workspace_id == workspace_id))
        if count and count >= config.list_limit:
            reject(409, "collection_limit")
        raw = token()
        expires = now() + config.invite_hours * 3600
        db.add(Invitation(token_hash=token_hash(raw), workspace_id=workspace_id,
                          role=payload.role, expires_at=expires))
        audit(db, workspace_id, user, "invitation.created", workspace_id)
        return {"token": raw, "expires_at": expires}

    @app.post(prefix + "/invitations/accept")
    def accept_invite(payload: AcceptInvitation, user: Annotated[User, Depends(actor)],
                      db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, str]:
        # Possession of the single-use token is the authorization to find a workspace
        # the user does not belong to yet. Only the lookup, the membership check and
        # the join itself run in system scope; the rest returns to the user's scope.
        bind_tenant(db, user_id=user.id, system=True)
        invite = db.scalar(select(Invitation).where(Invitation.token_hash == token_hash(payload.token))
                           .with_for_update())
        if not invite or invite.used_at or invite.expires_at <= now():
            reject(404, "invitation_unavailable")
        if db.get(Membership, (invite.workspace_id, user.id)):
            reject(409, "already_a_member")
        db.add(Membership(workspace_id=invite.workspace_id, user_id=user.id, role=invite.role))
        invite.used_at = now()
        db.flush()
        bind_tenant(db, user_id=user.id)
        audit(db, invite.workspace_id, user, "member.joined", user.id)
        return {"workspace_id": invite.workspace_id}

    @app.get(prefix + "/workspaces/{workspace_id}/state")
    def state(workspace_id: str, user: Annotated[User, Depends(actor)],
              db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, Any]:
        membership = member(db, workspace_id, user)
        workspace = db.get(Workspace, workspace_id)
        if workspace is None:
            reject(404, "not_found")
        people = {u.id: {"id": u.id, "name": u.name, "role": m.role}
                  for u, m in db.execute(select(User, Membership).join(Membership)
                                        .where(Membership.workspace_id == workspace_id)
                                        .limit(config.list_limit))}
        artifacts = list(db.scalars(select(Artifact).where(Artifact.workspace_id == workspace_id)
                                    .order_by(Artifact.created_at.desc()).limit(config.max_tasks)))
        approvals = list(db.scalars(select(Approval).where(Approval.workspace_id == workspace_id)
                                    .order_by(Approval.created_at.desc()).limit(config.max_tasks * 2)))
        task_rows = list(db.scalars(select(Task).where(Task.workspace_id == workspace_id)
                                   .order_by(Task.created_at.desc()).limit(config.max_tasks)))
        task_data = []
        for task in task_rows:
            artifact = next((a for a in artifacts if a.task_id == task.id and a.version == task.version), None)
            decisions = [a for a in approvals if artifact and a.artifact_id == artifact.id]
            task_data.append({"id": task.id, "title": task.title, "description": task.description,
                              "criteria": task.criteria, "project": task.project, "priority": task.priority,
                              "status": task.status, "version": task.version, "revision": task.revision,
                              "owner": people.get(task.owner_id, {}).get("name", ""),
                              "content_hash": artifact.content_hash if artifact else None,
                              "artifact_id": artifact.id if artifact else None,
                              "clientApproved": any(a.kind == "client" for a in decisions),
                              "developerApproved": any(a.kind == "developer" for a in decisions)})
        # The overview shows the general conversation only; rooms have their own endpoints and
        # direct conversations must never appear here, not even as activity.
        messages = list(db.scalars(select(Message).where(Message.workspace_id == workspace_id,
                                                         Message.room_id.is_(None))
                                  .order_by(Message.created_at.desc()).limit(config.list_limit)))
        events = list(db.scalars(select(AuditEvent).where(AuditEvent.workspace_id == workspace_id,
                                                          AuditEvent.action.not_like(DIRECT_AUDIT_PREFIX + "%"))
                                .order_by(AuditEvent.created_at.desc()).limit(config.list_limit)))
        preferences = db.get(Preferences, user.id)
        return {"workspace": {"id": workspace.id, "name": workspace.name, "role": membership.role},
                "members": list(people.values()), "tasks": task_data,
                "messages": [{"id": m.id, "text": m.text, "name": people.get(m.user_id, {}).get("name", ""),
                              "created_at": m.created_at} for m in reversed(messages)],
                "artifacts": [{"id": a.id, "task_id": a.task_id, "version": a.version,
                               "content_hash": a.content_hash, "created_at": a.created_at} for a in artifacts],
                "activity": [{"id": e.id, "action": e.action, "resource_id": e.resource_id,
                              "actor": people.get(e.actor_id, {}).get("name", ""), "created_at": e.created_at} for e in events],
                "preferences": preferences.values if preferences else {}}

    @app.post(prefix + "/workspaces/{workspace_id}/tasks", status_code=201)
    def create_task(workspace_id: str, payload: TaskInput, user: Annotated[User, Depends(actor)],
                    db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, str]:
        member(db, workspace_id, user, {"owner", "developer", "client"})
        if any(not criterion.strip() or len(criterion) > TEXT_MAX for criterion in payload.criteria):
            reject(422, "invalid_input")
        count = db.scalar(select(func.count()).select_from(Task).where(Task.workspace_id == workspace_id))
        if count and count >= config.max_tasks:
            reject(409, "collection_limit")
        task = Task(**payload.model_dump(), workspace_id=workspace_id, owner_id=user.id)
        db.add(task)
        db.flush()
        audit(db, workspace_id, user, "task.created", task.id)
        return {"id": task.id}

    @app.patch(prefix + "/workspaces/{workspace_id}/tasks/{task_id}")
    def change_task(workspace_id: str, task_id: str, payload: TaskChange,
                    user: Annotated[User, Depends(actor)], db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, int]:
        member(db, workspace_id, user, {"owner", "developer"})
        task = task_record(db, workspace_id, task_id, payload.revision)
        artifact = db.scalar(select(Artifact).where(Artifact.task_id == task.id,
                                                    Artifact.version == task.version))
        if payload.status in {"review", "complete"} and not artifact:
            reject(409, "artifact_required")
        if payload.status == "complete":
            decisions = list(db.scalars(select(Approval.kind).where(Approval.artifact_id == artifact.id))) if artifact else []
            if set(decisions) != {"client", "developer"}:
                reject(409, "approvals_required")
        task.status = payload.status
        task.revision += 1
        audit(db, workspace_id, user, "task.status_changed", task.id)
        db.flush()
        return {"revision": task.revision}

    @app.post(prefix + "/workspaces/{workspace_id}/tasks/{task_id}/artifacts", status_code=201)
    def create_artifact(workspace_id: str, task_id: str, payload: ArtifactInput,
                        user: Annotated[User, Depends(actor)], db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, Any]:
        member(db, workspace_id, user, {"owner", "developer"})
        task = task_record(db, workspace_id, task_id, payload.revision)
        if db.scalar(select(Artifact.id).where(Artifact.task_id == task.id, Artifact.version == task.version)):
            task.version += 1
        task.revision += 1
        task.status = "review"
        artifact = Artifact(workspace_id=workspace_id, task_id=task.id, version=task.version,
                            content=payload.content, content_hash=token_hash(payload.content), created_by=user.id)
        db.add(artifact)
        db.flush()
        audit(db, workspace_id, user, "artifact.created", artifact.id)
        return {"id": artifact.id, "version": artifact.version, "content_hash": artifact.content_hash}

    @app.get(prefix + "/workspaces/{workspace_id}/artifacts/{artifact_id}", response_class=PlainTextResponse)
    def download(workspace_id: str, artifact_id: str, user: Annotated[User, Depends(actor)],
                 db: Annotated[Session, Depends(database, scope="function")]) -> PlainTextResponse:
        member(db, workspace_id, user)
        artifact = db.scalar(select(Artifact).where(Artifact.id == artifact_id,
                                                    Artifact.workspace_id == workspace_id))
        if not artifact:
            reject(404, "not_found")
        return PlainTextResponse(artifact.content, headers={"Content-Disposition": "attachment; filename=artifact.txt"})

    @app.post(prefix + "/workspaces/{workspace_id}/tasks/{task_id}/approvals", status_code=201)
    def approve(workspace_id: str, task_id: str, payload: ApprovalInput,
                user: Annotated[User, Depends(actor)], db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, str]:
        roles = {"owner", "client"} if payload.kind == "client" else {"owner", "developer"}
        member(db, workspace_id, user, roles)
        task = task_record(db, workspace_id, task_id, payload.revision)
        artifact = db.scalar(select(Artifact).where(Artifact.task_id == task.id, Artifact.version == payload.version,
                                                    Artifact.content_hash == payload.content_hash))
        if not artifact or task.version != payload.version or task.status != "review":
            reject(409, "stale_approval")
        if payload.kind == "developer":
            previous = db.scalar(select(Approval).where(Approval.artifact_id == artifact.id, Approval.kind == "client"))
            if not previous:
                reject(409, "content_approval_required")
            if previous.actor_id == user.id:
                reject(409, "independent_approver_required")
        db.add(Approval(workspace_id=workspace_id, task_id=task.id, artifact_id=artifact.id,
                        kind=payload.kind, actor_id=user.id))
        task.revision += 1
        audit(db, workspace_id, user, "approval." + payload.kind, artifact.id)
        db.flush()
        return {"status": "recorded"}

    @app.post(prefix + "/workspaces/{workspace_id}/messages", status_code=201)
    def post_message(workspace_id: str, payload: PostInput, user: Annotated[User, Depends(actor)],
                     db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, str]:
        member(db, workspace_id, user, {"owner", "developer", "client"})
        # Each conversation has its own cap; rooms count separately (app/rooms.py).
        count = db.scalar(select(func.count()).select_from(Message).where(Message.workspace_id == workspace_id,
                                                                          Message.room_id.is_(None)))
        if count and count >= config.max_messages:
            reject(409, "collection_limit")
        message = Message(workspace_id=workspace_id, user_id=user.id, text=payload.text)
        db.add(message)
        db.flush()
        record_mentions(db, workspace_id, message, payload.mentions, None, user, reject)
        audit(db, workspace_id, user, "message.created", message.id)
        return {"id": message.id}

    @app.put(prefix + "/preferences")
    def preferences(payload: PreferencesInput, user: Annotated[User, Depends(actor)],
                    db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, str]:
        row = db.get(Preferences, user.id)
        if row:
            row.values = payload.model_dump()
        else:
            db.add(Preferences(user_id=user.id, values=payload.model_dump()))
        return {"status": "saved"}

    @app.post(prefix + "/contact", status_code=201)
    def contact(payload: ContactInput, request: Request,
                db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, str]:
        session_record(request, db)
        email = str(payload.email).lower()
        throttle("contact:" + email, config.contact_rate_limit)
        throttle("contact-session:" + token_hash(request.cookies.get(config.cookie_name, "")), config.contact_rate_limit)
        row = ContactRequest(name=payload.name, email=email, message=payload.text)
        db.add(row)
        db.flush()
        return {"id": row.id, "status": "received"}

    install_brain_routes(app, config, database, actor, member, task_record, audit)
    install_operations(app, config, database, actor, account, member, audit)
    install_event_routes(app, config, engine, database, account, reject)
    install_room_routes(app, config, database, actor, member, audit, reject)
    install_file_routes(app, config, database, actor, member, audit, reject)
    install_github_routes(app, config, engine)
    install_schedule_routes(app, config, database, actor, member)
    install_assistant_routes(app, config, database, session_record, throttle, reject, bind_tenant,
                             provider)
    if config.frontend_directory:
        from starlette.staticfiles import StaticFiles

        app.mount("/", StaticFiles(directory=config.frontend_directory, html=True), name="frontend")
    uploads = re.compile(re.escape(config.api_prefix) + r"/workspaces/[^/]+/files")
    upload_gate = upload_admission(config.cookie_name, secret, config.public_origin)

    async def admit_upload(scope: Any) -> str | None:
        """Upload slots go only to signed-in, unexpired sessions: one per user."""
        hashed = upload_gate(scope)
        if hashed is None:
            return None

        def lookup() -> str | None:
            with Session(engine) as db:
                login = db.get(LoginSession, hashed)
                return login.user_id if login and login.user_id and login.expires_at > now() else None

        return await asyncio.to_thread(lookup)
    app.add_middleware(BodyLimit, maximum=config.max_body_bytes, large=uploads,
                       large_maximum=config.upload_max_bytes, large_slots=config.upload_concurrency,
                       admit=admit_upload, deadline=config.upload_read_seconds)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=config.allowed_hosts)
    return app
