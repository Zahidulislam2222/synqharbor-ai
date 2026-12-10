"""Scheduled drafting runs (SCHED-01): a workspace schedule creates one task and one draft run
per due time slot, through the same permission, source and execution checks as a person.

Time: slots are local wall-clock times (hour:minute on chosen weekdays) in the schedule's
IANA time zone (default from settings, Asia/Dhaka). On a daylight-saving gap the slot moves
to the first valid minute after the gap; on a repeated hour it fires once, at the first
occurrence.

Delivery semantics:
- Exactly once per slot: the run's request key is derived from the schedule and slot, and
  (workspace, request_key) is unique, so a retried or concurrent worker cannot add a second.
- Overlap: if the schedule's previous run is still queued or running, the slot is skipped
  and recorded (``schedule.skipped_overlap``).
- Missed slots (worker down): only the most recent missed slot runs, and only within
  ``schedule_catch_up_seconds``; older ones are recorded as missed, never replayed in bulk.
- A schedule whose creator is no longer an owner or developer, a stopped workspace, a
  revoked source, missing inference, the workspace's active-run limit or source-size limit
  stops that slot's run; the reason is recorded. Scheduled runs count against the same
  workspace task and run quotas as a person's.
- Isolation: an unexpected error while handling one schedule is recorded on it and the
  schedule moves to its next slot (or is disabled if it has none); it never stops the worker.
The time zone is resolved and stored when the schedule is created, so changing the server
default later does not move existing schedules.
Nothing is sent outside the workspace: results are drafts that still need both approvals.
"""
import datetime as dt
import json
import logging
from collections.abc import Callable, Iterator
from typing import Annotated, Any
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, HTTPException
from pydantic import Field, field_validator
from sqlalchemy import Engine, func, select
from sqlalchemy.exc import IntegrityError, InterfaceError, OperationalError
from sqlalchemy.orm import Session

from .coordination import lock_workspace
from .models import AgentRun, AuditEvent, Membership, Schedule, Task, User, now
from .schemas import CRITERIA_MAX, NAME_MAX, TEXT_MAX, TITLE_MAX, Input
from .security import token_hash
from .settings import Settings, checked_zone

ACTIVE = {"queued", "running"}
log = logging.getLogger(__name__)


class ScheduleState(Input):
    enabled: bool


class ScheduleInput(Input):
    name: str = Field(min_length=1, max_length=NAME_MAX)
    title: str = Field(min_length=1, max_length=TITLE_MAX)
    description: str = Field(default="", max_length=TEXT_MAX)
    criteria: list[str] = Field(min_length=1, max_length=CRITERIA_MAX)
    source_ids: list[str] = Field(default_factory=list, max_length=CRITERIA_MAX)  # as for a person's run
    timezone: str | None = Field(default=None, max_length=64)
    hour: int = Field(ge=0, le=23)
    minute: int = Field(ge=0, le=59)
    weekdays: list[int] = Field(min_length=1, max_length=7)

    @field_validator("weekdays")
    @classmethod
    def days(cls, value: list[int]) -> list[int]:
        if any(day not in range(7) for day in value) or len(set(value)) != len(value):
            raise ValueError("weekdays are unique numbers 0 (Monday) to 6 (Sunday)")
        return sorted(value)

    @field_validator("criteria")
    @classmethod
    def criteria_text(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value]
        if not all(0 < len(item) <= TEXT_MAX for item in cleaned):
            raise ValueError("each acceptance criterion needs text")
        return cleaned

    @field_validator("timezone")
    @classmethod
    def zone(cls, value: str | None) -> str | None:
        return None if value is None else checked_zone(value)


def local_slot(day: dt.date, hour: int, minute: int, zone: ZoneInfo) -> dt.datetime:
    """The UTC instant for a local wall-clock time, resolving DST gaps and repeats."""
    naive = dt.datetime(day.year, day.month, day.day, hour, minute)
    first = naive.replace(tzinfo=zone, fold=0)
    if first.astimezone(dt.UTC).astimezone(zone).replace(tzinfo=None) != naive:
        # Nonexistent local time (spring forward): the first valid minute after the gap.
        probe = naive
        while True:
            probe += dt.timedelta(minutes=1)
            candidate = probe.replace(tzinfo=zone, fold=0)
            if candidate.astimezone(dt.UTC).astimezone(zone).replace(tzinfo=None) == probe:
                return candidate.astimezone(dt.UTC)
    return first.astimezone(dt.UTC)


def slots_between(schedule: Schedule, start: int, end: int, zone: ZoneInfo) -> list[int]:
    """Slot instants (epoch seconds) with start < slot <= end."""
    first = dt.datetime.fromtimestamp(start, dt.UTC).astimezone(zone).date() - dt.timedelta(days=1)
    last = dt.datetime.fromtimestamp(end, dt.UTC).astimezone(zone).date() + dt.timedelta(days=1)
    result = []
    day = first
    while day <= last:
        if day.weekday() in schedule.weekdays:
            instant = int(local_slot(day, schedule.hour, schedule.minute, zone).timestamp())
            if start < instant <= end:
                result.append(instant)
        day += dt.timedelta(days=1)
    return sorted(set(result))


def next_slot(schedule: Schedule, after: int, zone: ZoneInfo) -> int:
    window = 8 * 86400  # every weekday set has a slot within eight days
    found = slots_between(schedule, after, after + window, zone)
    if not found:
        raise ValueError("schedule has no future slot")
    return found[0]


def zone_of(schedule: Schedule, settings: Settings) -> ZoneInfo:
    return ZoneInfo(schedule.timezone or settings.schedule_default_timezone)


def creator_allowed(db: Session, schedule: Schedule) -> bool:
    creator = db.get(Membership, (schedule.workspace_id, schedule.created_by))
    return bool(creator and creator.role in {"owner", "developer"})


def schedule_data(row: Schedule) -> dict[str, Any]:
    return {"id": row.id, "name": row.name, "title": row.title, "description": row.description,
            "criteria": row.criteria, "source_ids": row.source_ids, "timezone": row.timezone,
            "hour": row.hour, "minute": row.minute, "weekdays": row.weekdays, "enabled": row.enabled,
            "next_run_at": row.next_run_at, "last_slot": row.last_slot, "last_outcome": row.last_outcome,
            "created_at": row.created_at}


def record(db: Session, schedule: Schedule, action: str) -> None:
    schedule.last_outcome = action.split(".", 1)[1]
    db.add(AuditEvent(workspace_id=schedule.workspace_id, actor_id=schedule.created_by,
                      action=action, resource_id=schedule.id))


def fire(db: Session, settings: Settings, schedule: Schedule, slot: int) -> str:
    """Create the slot's task and draft run, or record why not. Caller holds the lock."""
    from .operations import execution_allowed, source_snapshots
    from .provider_errors import AgentFailure

    if not (settings.inference_url and settings.builder_model and settings.reviewer_model):
        record(db, schedule, "schedule.skipped_unavailable")
        return "skipped"
    previous = db.scalar(select(AgentRun.id).where(AgentRun.workspace_id == schedule.workspace_id,
                                                   AgentRun.request_key.like("schedule:" + schedule.id + ":%"),
                                                   AgentRun.status.in_(ACTIVE)))
    if previous:
        record(db, schedule, "schedule.skipped_overlap")
        return "skipped"
    try:
        execution_allowed(db, schedule.workspace_id)
        sources = source_snapshots(db, schedule.workspace_id, schedule.source_ids) if schedule.source_ids else []
    except AgentFailure as exc:
        record(db, schedule, "schedule.skipped_" + ("stopped" if str(exc) == "workspace_stopped" else "source"))
        return "skipped"
    if sources and len(json.dumps(sources).encode()) > settings.source_context_bytes:
        record(db, schedule, "schedule.skipped_source")
        return "skipped"
    active = db.scalar(select(func.count()).select_from(AgentRun).where(
        AgentRun.workspace_id == schedule.workspace_id, AgentRun.status.in_(ACTIVE))) or 0
    if active >= settings.max_active_runs:
        record(db, schedule, "schedule.skipped_queue")
        return "skipped"
    tasks = db.scalar(select(func.count()).select_from(Task).where(Task.workspace_id == schedule.workspace_id)) or 0
    runs = db.scalar(select(func.count()).select_from(AgentRun)
                     .where(AgentRun.workspace_id == schedule.workspace_id)) or 0
    if tasks >= settings.max_tasks or runs >= settings.max_runs:
        record(db, schedule, "schedule.skipped_limit")
        return "skipped"
    suffix = dt.datetime.fromtimestamp(slot, dt.UTC).astimezone(zone_of(schedule, settings)).strftime(settings.schedule_title_format)[:TITLE_MAX // 2]
    task = Task(workspace_id=schedule.workspace_id, title=schedule.title[:TITLE_MAX - len(suffix)].rstrip()
                + suffix, description=schedule.description,
                criteria=schedule.criteria, project=schedule.name, priority="Normal",
                status="progress", owner_id=schedule.created_by)
    db.add(task)
    db.flush()
    inputs: dict[str, Any] = {"title": task.title, "description": task.description, "criteria": task.criteria}
    if sources:
        inputs["sources"] = sources
    key = "schedule:" + schedule.id + ":" + str(slot)
    run = AgentRun(workspace_id=schedule.workspace_id, task_id=task.id, actor_id=schedule.created_by,
                   request_key=key, request_hash=token_hash(key), mode="draft", fixture=None,
                   inputs=inputs, task_revision=task.revision)
    db.add(run)
    db.flush()
    from .brain import event

    event(db, run, "run.queued")
    db.add(AuditEvent(workspace_id=schedule.workspace_id, actor_id=schedule.created_by,
                      action="run.queued", resource_id=run.id))
    record(db, schedule, "schedule.started")
    return "started"


def handle(engine: Engine, settings: Settings, schedule_id: str, clock: Callable[[], int]) -> bool:
    """One schedule in its own transaction under the workspace lock. True if it was due."""
    from .database import system_session

    with system_session(engine) as db, db.begin():
        current = db.get(Schedule, schedule_id)
        if current is None:
            return False
        lock_workspace(db, current.workspace_id)
        current = db.get(Schedule, schedule_id, populate_existing=True)  # deleted while waiting?
        moment = clock()
        if current is None or not current.enabled or current.next_run_at > moment:
            return False  # deleted, paused or already handled by another worker
        zone = zone_of(current, settings)
        pending = slots_between(current, current.last_slot or current.created_at - 1, moment, zone)
        latest = pending[-1] if pending else current.next_run_at
        if not creator_allowed(db, current):
            current.enabled = False
            record(db, current, "schedule.disabled_permission")
        elif len(pending) > 1 or moment - latest > settings.schedule_catch_up_seconds:
            # One record for every slot that will not run; the newest still runs if in time.
            record(db, current, "schedule.missed")
            if moment - latest <= settings.schedule_catch_up_seconds:
                fire(db, settings, current, latest)
        else:
            fire(db, settings, current, latest)
        current.last_slot = latest
        current.next_run_at = next_slot(current, moment, zone)
    return True


def set_aside(engine: Engine, settings: Settings, schedule_id: str, clock: Callable[[], int],
              outcome: str) -> None:
    """After an unexpected error: record it and move the schedule past this slot."""
    from .database import system_session

    with system_session(engine) as db, db.begin():
        current = db.get(Schedule, schedule_id)
        if current is None:
            return
        lock_workspace(db, current.workspace_id)
        current = db.get(Schedule, schedule_id, populate_existing=True)
        if current is None:
            return
        record(db, current, "schedule." + outcome)
        moment = clock()
        current.last_slot = moment
        try:
            current.next_run_at = next_slot(current, moment, zone_of(current, settings))
        except Exception:  # no valid future slot, whatever the cause: stop rather than retry forever
            current.enabled = False


def process_schedules(engine: Engine, settings: Settings, clock: Callable[[], int] = now) -> int:
    """Fire every due schedule once. Returns how many schedules were handled."""
    from .database import system_session

    with system_session(engine) as db:
        due = list(db.scalars(select(Schedule.id).where(Schedule.enabled.is_(True),
                                                           Schedule.next_run_at <= clock())
                              .order_by(Schedule.next_run_at).limit(settings.schedule_batch)))
    handled = 0
    for schedule_id in due:
        outcome = None
        try:
            handled += handle(engine, settings, schedule_id, clock)
        except IntegrityError:
            outcome = "duplicate"  # the slot's request key already exists: exactly once, no second run
        except (OperationalError, InterfaceError):
            # The connection failed (restart, failover, lock timeout): leave the schedule untouched
            # so the slot is retried next pass, within the catch-up window. Other database errors
            # repeat the same way every time and are set aside below like any other failure.
            log.exception("schedule pass stopped by a database error")
            break
        except Exception:  # anything else in one schedule must never stop the worker
            log.exception("schedule %s failed", schedule_id)
            outcome = "error"
        if outcome:
            try:
                set_aside(engine, settings, schedule_id, clock, outcome)
                handled += 1
            except Exception:  # never let one schedule block every other schedule
                log.exception("schedule %s could not be set aside", schedule_id)
    return handled


def install_schedule_routes(app: FastAPI, config: Settings, database: Callable[[], Iterator[Session]],
                            actor: Callable[..., User], member: Callable[..., Membership]) -> None:
    prefix = config.api_prefix + "/workspaces/{workspace_id}/schedules"

    @app.get(prefix)
    def list_schedules(workspace_id: str, user: Annotated[User, Depends(actor)],
                       db: Annotated[Session, Depends(database, scope="function")]) -> list[dict[str, Any]]:
        member(db, workspace_id, user)
        rows = db.scalars(select(Schedule).where(Schedule.workspace_id == workspace_id)
                          .order_by(Schedule.created_at).limit(config.max_schedules))
        return [schedule_data(row) for row in rows]

    @app.post(prefix, status_code=201)
    def create_schedule(workspace_id: str, payload: ScheduleInput, user: Annotated[User, Depends(actor)],
                        db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, Any]:
        from .operations import source_snapshots
        from .provider_errors import AgentFailure

        lock_workspace(db, workspace_id)
        member(db, workspace_id, user, {"owner", "developer"})
        count = db.scalar(select(func.count()).select_from(Schedule)
                          .where(Schedule.workspace_id == workspace_id)) or 0
        if count >= config.max_schedules:
            raise HTTPException(409, detail={"code": "collection_limit"})
        try:
            source_snapshots(db, workspace_id, payload.source_ids)
        except AgentFailure as exc:
            raise HTTPException(404, detail={"code": "not_found"}) from exc
        values = payload.model_dump()
        values["timezone"] = values["timezone"] or config.schedule_default_timezone  # fixed from now on
        moment = now()  # one clock reading, so no slot falls between creation and the first run
        row = Schedule(workspace_id=workspace_id, created_by=user.id, **values, enabled=True, next_run_at=0,
                       last_slot=moment)
        db.add(row)
        db.flush()
        row.next_run_at = next_slot(row, moment, zone_of(row, config))
        db.add(AuditEvent(workspace_id=workspace_id, actor_id=user.id, action="schedule.created", resource_id=row.id))
        return schedule_data(row)

    @app.post(prefix + "/{schedule_id}/state")
    def set_state(workspace_id: str, schedule_id: str, payload: ScheduleState, user: Annotated[User, Depends(actor)],
                  db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, Any]:
        lock_workspace(db, workspace_id)
        member(db, workspace_id, user, {"owner", "developer"})
        row = db.get(Schedule, schedule_id)
        if not row or row.workspace_id != workspace_id:
            raise HTTPException(404, detail={"code": "not_found"})
        if payload.enabled == row.enabled:
            return schedule_data(row)  # no change, no audit record
        if payload.enabled:
            # Resuming never replays the paused period; the person resuming becomes the
            # account its runs act for.
            moment = now()
            row.last_slot = moment
            row.next_run_at = next_slot(row, moment, zone_of(row, config))
            row.created_by = user.id
        row.enabled = payload.enabled
        db.add(AuditEvent(workspace_id=workspace_id, actor_id=user.id,
                          action="schedule." + ("resumed" if row.enabled else "paused"), resource_id=row.id))
        return schedule_data(row)

    @app.delete(prefix + "/{schedule_id}", status_code=204)
    def delete_schedule(workspace_id: str, schedule_id: str, user: Annotated[User, Depends(actor)],
                        db: Annotated[Session, Depends(database, scope="function")]) -> None:
        lock_workspace(db, workspace_id)
        member(db, workspace_id, user, {"owner", "developer"})
        row = db.get(Schedule, schedule_id)
        if not row or row.workspace_id != workspace_id:
            raise HTTPException(404, detail={"code": "not_found"})
        db.delete(row)
        db.add(AuditEvent(workspace_id=workspace_id, actor_id=user.id, action="schedule.deleted", resource_id=schedule_id))
