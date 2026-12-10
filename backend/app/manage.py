"""Local operator controls. No HTTP endpoint can grant itself repository access."""
import argparse
import getpass
import secrets
import sys

from pwdlib import PasswordHash
from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from . import mfa
from .database import make_engine, system_session
from .models import LoginSession, MfaRecoveryCode, User
from .repositories import update_repository_grant
from .schemas import PASSWORD_MAX, PASSWORD_MIN, Registration
from .settings import get_settings

ACTIONS = ["grant-repository", "revoke-repository", "create-user", "set-password", "reset-mfa",
           "rewrap-mfa-secrets", "reapply-erasures"]


def _end_sessions(db: Session, user: User) -> None:
    db.execute(delete(LoginSession).where(or_(LoginSession.user_id == user.id,
                                              LoginSession.pending_user_id == user.id)))


def _locked_user(db: Session, email: str) -> User:
    user = db.scalar(select(User).where(User.email == email.lower()).with_for_update())
    if user is None:
        raise ValueError("No account with that email")
    return user


def set_password(db: Session, email: str, password: str) -> None:
    """Replace one account's password and end all of its sessions, pending ones included."""
    if not PASSWORD_MIN <= len(password) <= PASSWORD_MAX:
        raise ValueError(f"Passwords require {PASSWORD_MIN}-{PASSWORD_MAX} characters")
    user = _locked_user(db, email)
    user.password_hash = PasswordHash.recommended().hash(password)
    _end_sessions(db, user)


def reset_mfa(db: Session, email: str) -> None:
    """Turn two-step sign-in off for one verified account, disable its password and end its sessions.

    For an owner who lost both the authenticator and the recovery codes, or whose
    codes an attacker keeps locking (which means the password is known). The old
    password stops working in the same transaction, so the reset cannot hand the
    account to whoever holds it; the operator then runs set-password and gives the
    verified person the new password out of band.
    """
    user = _locked_user(db, email)
    user.mfa_secret = None
    user.mfa_enabled_at = None
    user.mfa_last_step = None
    user.mfa_failures = 0
    # A hash of a random value nobody holds: no password verifies until set-password.
    user.password_hash = PasswordHash.recommended().hash(secrets.token_urlsafe(48))
    db.execute(delete(MfaRecoveryCode).where(MfaRecoveryCode.user_id == user.id))
    _end_sessions(db, user)


def rewrap_mfa_secrets(db: Session, old_secret: str, new_secret: str) -> tuple[int, int]:
    """Re-encrypt stored TOTP secrets after SH_SESSION_SECRET rotation.

    Returns (re-encrypted, unreadable). Unreadable secrets are left unchanged; those
    users sign in with a recovery code and enroll again, or the operator resets them.
    """
    old_box, new_box = mfa.SecretBox(old_secret), mfa.SecretBox(new_secret)
    rewrapped = unreadable = 0
    for user_id, sealed in db.execute(select(User.id, User.mfa_secret).where(User.mfa_secret.is_not(None))
                                      .with_for_update()).all():
        if sealed is None:  # excluded by the query; narrows the type
            continue
        try:
            value = old_box.open(sealed)
        except ValueError:
            try:
                new_box.open(sealed)
                continue  # already under the new secret; re-running is safe
            except ValueError:
                unreadable += 1
                continue
        db.execute(update(User).where(User.id == user_id).values(mfa_secret=new_box.seal(value)))
        rewrapped += 1
    return rewrapped, unreadable


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("--workspace")
    parser.add_argument("--target")
    parser.add_argument("--profile")
    parser.add_argument("--email")
    parser.add_argument("--name")
    parser.add_argument("--password-stdin", action="store_true")
    parser.add_argument("--old-secret-stdin", action="store_true",
                        help="rewrap-mfa-secrets: read the previous session secret from a protected pipe")
    args = parser.parse_args()
    repository_action = args.action in {"grant-repository", "revoke-repository"}
    if repository_action and not all([args.workspace, args.target, args.profile]):
        parser.error("Repository actions require --workspace, --target and --profile")
    if args.action == "create-user" and not all([args.email, args.name]):
        parser.error("Account creation requires --email and --name")
    if args.action in {"reset-mfa", "set-password"} and not args.email:
        parser.error(args.action + " requires --email")
    settings = get_settings()
    engine = make_engine(settings)
    try:
        with system_session(engine) as db, db.begin():
            if args.action == "create-user":
                password = sys.stdin.readline().rstrip("\r\n") if args.password_stdin else getpass.getpass("Password: ")
                account = Registration(email=args.email, name=args.name, password=password)
                if db.scalar(select(User.id).where(User.email == str(account.email).lower())):
                    raise ValueError("Account already exists")
                db.add(User(email=str(account.email).lower(), name=account.name,
                            password_hash=PasswordHash.recommended().hash(account.password)))
            elif args.action == "set-password":
                password = (sys.stdin.readline().rstrip("\r\n") if args.password_stdin
                            else getpass.getpass("New password: "))
                set_password(db, args.email, password)
            elif args.action == "reset-mfa":
                reset_mfa(db, args.email)
                print("Two-step sign-in off and password disabled; run set-password next")
            elif args.action == "rewrap-mfa-secrets":
                old = (sys.stdin.readline().rstrip("\r\n") if args.old_secret_stdin
                       else getpass.getpass("Previous session secret: "))
                rewrapped, unreadable = rewrap_mfa_secrets(db, old, settings.session_secret.get_secret_value())
                print(f"Re-encrypted {rewrapped} two-step secrets; {unreadable} unreadable and unchanged")
            elif args.action == "reapply-erasures":
                from .erasure import reapply

                if settings.erasure_log is None or not settings.erasure_log.is_file():
                    raise ValueError("SH_ERASURE_LOG is not set or the log file is missing")
                print(reapply(db, settings.erasure_log, settings.erased_source_label))
            else:
                update_repository_grant(db, settings, args.workspace, args.target, args.profile,
                                        allowed=args.action == "grant-repository")
        print("Operator action completed")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
