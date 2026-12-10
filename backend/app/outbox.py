"""Transactional outbox for live workspace updates.

A before_flush hook adds one WorkspaceEvent per (workspace, resource kind) for every
ORM add/change/delete of a workspace-owned row, in the same transaction, so an event
exists exactly when the change commits. Core UPDATE statements bypass the ORM flush;
those call emit() explicitly. make_engine installs the hook, so every process that
opens the database (API, worker, operator tools) emits events.
"""
from typing import Any

from sqlalchemy import event
from sqlalchemy.orm import Session

from .models import AuditEvent, WorkspaceEvent

# Audit rows accompany other changes; streaming them would only double every event.
QUIET = (WorkspaceEvent, AuditEvent)


def emit(db: Session, workspace_id: str, kind: str) -> None:
    """Record a change made with a Core statement that the flush hook cannot see."""
    db.add(WorkspaceEvent(workspace_id=workspace_id, kind=kind))


def _collect(session: Session, _context: Any, _instances: Any) -> None:
    dirty = set(session.dirty)
    changed: set[tuple[str, str]] = set()
    for obj in list(session.new) + list(dirty) + list(session.deleted):
        if isinstance(obj, QUIET):
            continue
        workspace = getattr(obj, "workspace_id", None)
        if not workspace or (obj in dirty and not session.is_modified(obj)):
            continue
        changed.add((str(workspace), obj.__table__.name))
    for workspace, kind in sorted(changed):
        session.add(WorkspaceEvent(workspace_id=workspace, kind=kind))


def install_outbox() -> None:
    """Idempotent: listen on every Session so no ORM write path can forget to emit."""
    if not event.contains(Session, "before_flush", _collect):
        event.listen(Session, "before_flush", _collect)
