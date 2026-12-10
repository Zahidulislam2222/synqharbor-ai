"""Scheduled drafting runs: wall-clock slots across DST, exactly once per slot, overlap,
bounded catch-up and permission loss (SCHED-01)."""
import datetime as dt
from typing import Any
from zoneinfo import ZoneInfo

from checks import expect
from sqlalchemy import func, select

from app.database import system_session
from app.models import AgentRun, AuditEvent, Schedule, Task
from app.schedules import local_slot, process_schedules, slots_between
from test_brain import core as core
from test_platform import PREFIX, register, share, state, workspace

NEW_YORK = ZoneInfo("America/New_York")


def utc(text: str) -> dt.datetime:
    return dt.datetime.fromisoformat(text).replace(tzinfo=dt.UTC)


def test_daylight_saving_gap_and_repeat_are_resolved_once() -> None:
    # 2026-03-08 02:30 does not exist in New York; the slot moves to 03:00 EDT.
    expect(local_slot(dt.date(2026, 3, 8), 2, 30, NEW_YORK) == utc("2026-03-08T07:00:00"))
    # 2026-11-01 01:30 happens twice; the first (EDT, UTC-4) is used.
    expect(local_slot(dt.date(2026, 11, 1), 1, 30, NEW_YORK) == utc("2026-11-01T05:30:00"))
    expect(local_slot(dt.date(2026, 7, 1), 9, 0, ZoneInfo("Asia/Dhaka")) == utc("2026-07-01T03:00:00"))
    row = Schedule(hour=1, minute=30, weekdays=list(range(7)))
    start, end = int(utc("2026-10-31T12:00:00").timestamp()), int(utc("2026-11-02T12:00:00").timestamp())
    expect(len(slots_between(row, start, end, NEW_YORK)) == 2, "one slot per day, even on the repeated hour")


def runs(worker: Any) -> int:
    with system_session(worker.engine) as db:
        return db.scalar(select(func.count()).select_from(AgentRun).where(AgentRun.request_key.like("schedule:%"))) or 0


def test_schedule_fires_once_per_slot_skips_overlap_and_bounds_catch_up(core: Any) -> None:
    a, b, worker, _ = core
    ah, bh = register(a, "owner@example.com"), register(b, "client@example.com")
    wid = workspace(a, ah)
    share(a, b, ah, bh, wid, "client")
    url = PREFIX + f"/workspaces/{wid}/schedules"
    body = {"name": "Weekly report", "title": "Commitment report", "criteria": ["Lists open commitments"],
            "timezone": "Asia/Dhaka", "hour": 9, "minute": 0, "weekdays": list(range(7))}
    expect(b.post(url, headers=bh, json=body).status_code == 403, "clients cannot schedule work")
    expect(a.post(url, headers=ah, json={**body, "timezone": "Mars/Base"}).status_code == 422)
    created = a.post(url, headers=ah, json=body)
    expect(created.status_code == 201, created.text)
    first = created.json()["next_run_at"]
    expect(dt.datetime.fromtimestamp(first, ZoneInfo("Asia/Dhaka")).hour == 9)

    expect(process_schedules(worker.engine, worker.settings, clock=lambda: first - 60) == 0, "not due yet")
    expect(process_schedules(worker.engine, worker.settings, clock=lambda: first + 30) == 1)
    expect(runs(worker) == 1)
    expect(process_schedules(worker.engine, worker.settings, clock=lambda: first + 40) == 0)

    # A replayed slot (two workers, or a crash before the schedule row was saved) adds nothing.
    with system_session(worker.engine) as db, db.begin():
        row = db.get(Schedule, created.json()["id"])
        expect(row is not None)
        row.next_run_at, row.last_slot = first, first - 1
    process_schedules(worker.engine, worker.settings, clock=lambda: first + 50)
    expect(runs(worker) == 1, "exactly one run per slot")

    second = first + 86400
    process_schedules(worker.engine, worker.settings, clock=lambda: second + 30)
    expect(runs(worker) == 1, "the first run is still queued, so the next slot is skipped")
    with system_session(worker.engine) as db, db.begin():
        for run in db.scalars(select(AgentRun)):
            run.status = "succeeded"
    # Worker down for three days: only the newest missed slot runs, older ones are recorded.
    late = first + 4 * 86400
    process_schedules(worker.engine, worker.settings, clock=lambda: late + 120)
    expect(runs(worker) == 2)
    with system_session(worker.engine) as db:
        actions = list(db.scalars(select(AuditEvent.action).where(AuditEvent.action.like("schedule.%"))))
    expect({"schedule.created", "schedule.started", "schedule.skipped_overlap", "schedule.missed"} <= set(actions))
    # Beyond the catch-up window nothing runs.
    beyond = first + 6 * 86400 + worker.settings.schedule_catch_up_seconds + 60
    process_schedules(worker.engine, worker.settings, clock=lambda: beyond)
    expect(runs(worker) == 2)

    listed = a.get(url, headers=ah).json()
    expect(listed[0]["last_outcome"] == "missed" and listed[0]["next_run_at"] > beyond)
    paused = a.post(url + f"/{created.json()['id']}/state", headers=ah, json={"enabled": False})
    expect(paused.json()["enabled"] is False)
    expect(process_schedules(worker.engine, worker.settings, clock=lambda: beyond + 10 * 86400) == 0)


def test_schedule_stops_when_its_creator_loses_the_role(core: Any) -> None:
    a, b, worker, _ = core
    ah, bh = register(a, "owner@example.com"), register(b, "developer@example.com")
    wid = workspace(a, ah)
    share(a, b, ah, bh, wid, "developer")
    url = PREFIX + f"/workspaces/{wid}/schedules"
    created = b.post(url, headers=bh, json={"name": "Daily", "title": "Daily notes", "hour": 8, "minute": 15,
                                           "criteria": ["Summarises the day"], "weekdays": [0, 1, 2, 3, 4]})
    expect(created.status_code == 201, created.text)
    developer = next(m for m in state(a, wid)["members"] if m["role"] == "developer")
    removed = a.delete(PREFIX + f"/workspaces/{wid}/members/{developer['id']}", headers=ah)
    expect(removed.status_code in {200, 204}, removed.text)
    due = created.json()["next_run_at"]
    process_schedules(worker.engine, worker.settings, clock=lambda: due + 30)
    expect(runs(worker) == 0)
    listed = a.get(url, headers=ah).json()[0]
    expect(listed["enabled"] is False and listed["last_outcome"] == "disabled_permission")


def schedule_in(a: Any, ah: dict[str, str], wid: str, **changes: Any) -> dict[str, Any]:
    body = {"name": "Report", "title": "Commitment report", "criteria": ["Lists open commitments"],
            "hour": 9, "minute": 0, "weekdays": list(range(7)), **changes}
    created = a.post(PREFIX + f"/workspaces/{wid}/schedules", headers=ah, json=body)
    expect(created.status_code == 201, created.text)
    return dict(created.json())


def test_finished_slot_replayed_hits_the_unique_key_not_a_second_run(core: Any) -> None:
    a, _, worker, _ = core
    ah = register(a, "owner@example.com")
    wid = workspace(a, ah)
    row = schedule_in(a, ah, wid, title="T" * 100)  # the longest title still fits with the date
    first = row["next_run_at"]
    process_schedules(worker.engine, worker.settings, clock=lambda: first + 30)
    with system_session(worker.engine) as db, db.begin():
        titles = list(db.scalars(select(Task.title)))
        expect(len(titles) == 1 and len(titles[0]) <= 100 and titles[0].startswith("T" * 50), titles)
        for run in db.scalars(select(AgentRun)):
            run.status = "succeeded"  # so the overlap rule cannot hide the replay
        schedule = db.get(Schedule, row["id"])
        expect(schedule is not None)
        schedule.next_run_at, schedule.last_slot = first, first - 1
    expect(process_schedules(worker.engine, worker.settings, clock=lambda: first + 40) == 1)
    expect(runs(worker) == 1, "the slot's request key is unique")
    listed = a.get(PREFIX + f"/workspaces/{wid}/schedules", headers=ah).json()[0]
    expect(listed["last_outcome"] == "duplicate" and listed["enabled"] and listed["next_run_at"] > first, listed)


def test_one_broken_schedule_never_stops_the_worker_or_others(core: Any) -> None:
    a, _, worker, _ = core
    ah = register(a, "owner@example.com")
    wid = workspace(a, ah)
    broken, healthy = schedule_in(a, ah, wid, name="Broken"), schedule_in(a, ah, wid, name="Healthy")
    with system_session(worker.engine) as db, db.begin():
        row = db.get(Schedule, broken["id"])
        expect(row is not None)
        row.weekdays = []  # impossible through the API; stands in for any unexpected failure
    due = max(broken["next_run_at"], healthy["next_run_at"])
    expect(process_schedules(worker.engine, worker.settings, clock=lambda: due + 30) == 2)
    listed = {item["name"]: item for item in a.get(PREFIX + f"/workspaces/{wid}/schedules", headers=ah).json()}
    expect(listed["Broken"]["last_outcome"] == "error" and listed["Broken"]["enabled"] is False, listed)
    expect(listed["Healthy"]["last_outcome"] == "started" and runs(worker) == 1, listed)
    expect(process_schedules(worker.engine, worker.settings, clock=lambda: due + 60) == 0, "not retried hot")


def test_schedules_follow_the_same_limits_and_roles_as_people(core: Any) -> None:
    a, b, worker, _ = core
    ah, bh = register(a, "owner@example.com"), register(b, "client@example.com")
    wid, other = workspace(a, ah), workspace(b, bh)
    share(a, b, ah, bh, wid, "client")
    url = PREFIX + f"/workspaces/{wid}/schedules"
    base = {"name": "R", "title": "T", "hour": 9, "minute": 0, "weekdays": [0]}
    expect(a.post(url, headers=ah, json=base).status_code == 422, "acceptance criteria are required")
    expect(a.post(url, headers=ah, json={**base, "criteria": ["  "]}).status_code == 422)
    for zone in ("localtime", "posixrules", "Factory", "../etc", "America"):
        expect(a.post(url, headers=ah, json={**base, "criteria": ["x"], "timezone": zone}).status_code == 422, zone)
    row = schedule_in(a, ah, wid)
    expect(row["timezone"] == worker.settings.schedule_default_timezone, "the default zone is stored")
    expect(b.delete(url + "/" + row["id"], headers=bh).status_code == 403)
    expect(b.post(url + "/" + row["id"] + "/state", headers=bh, json={"enabled": False}).status_code == 403)
    expect(b.delete(PREFIX + f"/workspaces/{other}/schedules/" + row["id"], headers=bh).status_code == 404)
    expect(b.post(PREFIX + f"/workspaces/{other}/schedules/" + row["id"] + "/state", headers=bh,
                  json={"enabled": False}).status_code == 404)
    expect(a.post(url + "/" + row["id"] + "/state", headers=ah, json={"enabled": True}).status_code == 200)
    with system_session(worker.engine) as db:
        expect(db.scalar(select(func.count()).select_from(AuditEvent)
                         .where(AuditEvent.action == "schedule.resumed")) == 0, "no change, no audit record")
    limit = worker.settings.max_active_runs
    worker.settings.max_active_runs = 0
    try:
        process_schedules(worker.engine, worker.settings, clock=lambda: row["next_run_at"] + 30)
    finally:
        worker.settings.max_active_runs = limit
    expect(runs(worker) == 0 and a.get(url, headers=ah).json()[0]["last_outcome"] == "skipped_queue")
    expect(a.delete(url + "/" + row["id"], headers=ah).status_code == 204)
    expect(a.get(url, headers=ah).json() == [])


def test_every_stop_a_person_meets_also_stops_a_schedule(core: Any) -> None:
    a, _, worker, _ = core
    ah = register(a, "owner@example.com")
    wid = workspace(a, ah)
    base = PREFIX + f"/workspaces/{wid}"
    source = a.post(base + "/sources", headers=ah, json={"name": "Brief", "text": "Short brief."}).json()
    row = schedule_in(a, ah, wid, source_ids=[source["id"]])

    def outcome_after(change: Any, restore: Any) -> str:
        with system_session(worker.engine) as db, db.begin():
            current = db.get(Schedule, row["id"])
            expect(current is not None)
            current.next_run_at, current.last_slot = 1, 0
        change()
        try:
            due = a.get(base + "/schedules", headers=ah).json()[0]
            process_schedules(worker.engine, worker.settings, clock=lambda: due["next_run_at"] + 30)
        finally:
            restore()
        return str(a.get(base + "/schedules", headers=ah).json()[0]["last_outcome"])

    def set_setting(name: str, value: Any) -> tuple[Any, Any]:
        old = getattr(worker.settings, name)
        return (lambda: setattr(worker.settings, name, value)), (lambda: setattr(worker.settings, name, old))

    stop = lambda flag: a.put(base + "/execution", headers=ah, json={"stopped": flag})  # noqa: E731
    expect(outcome_after(lambda: stop(True), lambda: stop(False)) == "skipped_stopped")
    expect(outcome_after(*set_setting("source_context_bytes", 10)) == "skipped_source", "oversized source")
    expect(outcome_after(*set_setting("inference_url", "")) == "skipped_unavailable")
    expect(outcome_after(*set_setting("max_runs", 0)) == "skipped_limit")
    expect(outcome_after(lambda: a.delete(base + f"/sources/{source['id']}", headers=ah),
                         lambda: None) == "skipped_source", "removed source")
    expect(runs(worker) == 0, "no stop let a run through")
