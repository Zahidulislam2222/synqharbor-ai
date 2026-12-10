"""Live workspace updates over Server-Sent Events, read from the transactional outbox.

The stream sends only a cursor and a resource kind, never content: the browser
refetches through the normal authorized endpoints, so a repeated signal is harmless.

- Authorization: membership is checked when the stream opens and on every poll, and
  so is the login session; a removed member or ended session gets `revoked`.
- Delivery: at least once for transactions that commit within `stream_lookback_seconds`
  of writing their event. Outbox ids come from a sequence, so a transaction that took a
  lower id can commit after a higher one was already sent; each poll therefore also asks
  for recent events at or below the cursor that this stream has not sent. A longer
  transaction's signal can be missed; the client's slow safety poll covers that case.
  A cursor older than the retained window gets `reset`.
- Bounds: open streams are counted per process and per user with a time lease, so a
  stream whose cleanup never ran (cancelled before it started) frees its slot when its
  maximum age passes. A stream that is alive but stalled past its lease no longer counts,
  so the limit is a soft bound in that rare case. Database work runs in worker threads,
  never across sleeps.
"""
import asyncio
import re
import threading
import time
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Annotated, NoReturn

from fastapi import Depends, FastAPI, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from .database import bind_tenant, system_session
from .models import LoginSession, Membership, User, WorkspaceEvent, now
from .security import token_hash
from .settings import Settings

CURSOR = re.compile(r"[0-9]{1,18}")
# Most recent sent ids passed to SQL when rescanning for late commits.
SENT_FILTER_MAX = 500


class StreamSlots:
    """Per-process bound on open streams, overall and per user, with time-leased entries."""

    def __init__(self, total: int, per_user: int, lease_seconds: float,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.total, self.per_user, self.lease, self.clock = total, per_user, lease_seconds, clock
        self.open: dict[int, tuple[str, float]] = {}
        self.counter = 0
        self.lock = threading.Lock()

    def take(self, user_id: str) -> int | None:
        with self.lock:
            moment = self.clock()
            self.open = {k: v for k, v in self.open.items() if v[1] > moment}
            if len(self.open) >= self.total or sum(u == user_id for u, _ in self.open.values()) >= self.per_user:
                return None
            self.counter += 1
            self.open[self.counter] = (user_id, moment + self.lease)
            return self.counter

    def give(self, ticket: int) -> None:
        with self.lock:
            self.open.pop(ticket, None)


def frame(name: str, data: str, cursor: int | None = None) -> str:
    head = ("id: " + str(cursor) + "\n") if cursor is not None else ""
    return head + "event: " + name + "\ndata: " + data + "\n\n"


def install_event_routes(app: FastAPI, config: Settings, engine: Engine,
                         database: Callable[[], Iterator[Session]], account: Callable[..., User],
                         reject: Callable[[int, str], NoReturn]) -> None:
    prefix = config.api_prefix
    # A slot is held at most for one stream's life plus a margin for a slow last poll.
    slots = StreamSlots(config.stream_max_connections, config.stream_user_connections,
                        config.stream_max_seconds + 2 * config.stream_heartbeat_seconds)

    def allowed(db: Session, user_id: str, workspace_id: str, session_hash: str) -> bool:
        login = db.get(LoginSession, session_hash)
        if login is None or login.user_id != user_id or login.expires_at <= now():
            return False
        return db.get(Membership, (workspace_id, user_id)) is not None

    def check(user_id: str, workspace_id: str, session_hash: str) -> bool:
        with Session(engine) as db:
            bind_tenant(db, user_id=user_id)
            return allowed(db, user_id, workspace_id, session_hash)

    def poll(user_id: str, workspace_id: str, session_hash: str, cursor: int,
             sent: set[int]) -> tuple[bool, list[tuple[int, str]]]:
        with Session(engine) as db:
            bind_tenant(db, user_id=user_id)
            if not allowed(db, user_id, workspace_id, session_hash):
                return False, []
            fields = select(WorkspaceEvent.id, WorkspaceEvent.kind).where(WorkspaceEvent.workspace_id == workspace_id)
            fresh = db.execute(fields.where(WorkspaceEvent.id > cursor)
                               .order_by(WorkspaceEvent.id).limit(config.stream_batch)).all()
            # Separately, recent events at or below the cursor that this stream never sent:
            # transactions that committed after a higher id went out.
            late = fields.where(WorkspaceEvent.id <= cursor,
                                WorkspaceEvent.created_at >= now() - config.stream_lookback_seconds)
            if sent:
                # Bounded parameter list; new events never depend on it (separate query above).
                late = late.where(WorkspaceEvent.id.not_in(sorted(sent)[-SENT_FILTER_MAX:]))
            missed = [(i, k) for i, k in db.execute(late.order_by(WorkspaceEvent.id)
                                                     .limit(config.stream_batch)).all() if int(i) not in sent]
            return True, sorted({(int(i), str(k)) for i, k in list(fresh) + missed})

    def opening(requested: int | None) -> tuple[int, bool]:
        """Prune expired events (all workspaces); return the start cursor and whether to reset."""
        with system_session(engine) as db:
            db.execute(delete(WorkspaceEvent).where(WorkspaceEvent.created_at < now() - config.event_retention_seconds))
            oldest, newest = db.execute(select(func.min(WorkspaceEvent.id), func.max(WorkspaceEvent.id))).one()
            db.commit()
        latest = int(newest or 0)
        if requested is None:
            return latest, False
        # Ids are global and pruning is by age, so the oldest retained id is the horizon.
        # An empty table after earlier events also means everything was pruned.
        gap = requested > 0 and (oldest is None or requested < int(oldest) - 1)
        return (latest if gap else min(requested, latest), gap)

    @app.get(prefix + "/workspaces/{workspace_id}/events")
    async def workspace_events(workspace_id: str, request: Request,
                               user: Annotated[User, Depends(account)]) -> StreamingResponse:
        raw = request.headers.get("last-event-id") or request.query_params.get("after") or ""
        requested = int(raw) if CURSOR.fullmatch(raw) else None
        user_id = user.id
        session_hash = token_hash(request.cookies.get(config.cookie_name, ""))
        if not await asyncio.to_thread(check, user_id, workspace_id, session_hash):
            reject(404, "not_found")
        ticket = slots.take(user_id)
        if ticket is None:
            reject(429, "stream_limit")
        try:
            start, gap = await asyncio.to_thread(opening, requested)
        except Exception:
            slots.give(ticket)
            raise

        async def stream() -> AsyncIterator[str]:
            loop = asyncio.get_running_loop()
            cursor, quiet, started = start, 0.0, loop.time()
            sent: dict[int, float] = {}
            try:
                yield "retry: " + str(int(config.stream_retry_seconds * 1000)) + "\n\n"
                yield frame("reset" if gap else "ready", "{}", cursor)
                while loop.time() - started < config.stream_max_seconds:
                    if await request.is_disconnected():
                        return
                    ok, rows = await asyncio.to_thread(poll, user_id, workspace_id, session_hash, cursor, set(sent))
                    if not ok:
                        yield frame("revoked", "{}")
                        return
                    for event_id, kind in rows:
                        cursor = max(cursor, event_id)
                        sent[event_id] = loop.time()
                        yield frame("change", '{"kind":"' + kind + '"}', cursor)
                    # Forget ids older than the rescan window; they cannot reappear.
                    horizon = loop.time() - 2 * config.stream_lookback_seconds
                    sent = {k: v for k, v in sent.items() if v > horizon}
                    quiet = 0.0 if rows else quiet + config.stream_poll_seconds
                    if quiet >= config.stream_heartbeat_seconds:
                        quiet = 0.0
                        yield ": heartbeat\n\n"
                    await asyncio.sleep(config.stream_poll_seconds)
            finally:
                slots.give(ticket)

        # identity encoding: the public proxy must neither compress nor buffer the stream.
        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no",
                                          "Content-Encoding": "identity"})
