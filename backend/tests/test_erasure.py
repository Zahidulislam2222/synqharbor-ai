"""Source erasure removes every stored copy and is reapplied after a restore (DATA-01/02)."""
import json
import os
from pathlib import Path
from typing import Any

import pytest
from checks import expect
from sqlalchemy import delete, select

from app.database import system_session
from app.erasure import erase_source, reapply, scrub_evidence
from app.models import AgentRun, Erasure, KnowledgeSource
from test_brain import core as core
from test_platform import PREFIX, make_task, register, share, workspace

TEXT = "Confidential launch date: 2027-03-01. Supplier: Example Parts Ltd."
NAME = "Launch brief"


def cited_provider(provider: Any, source_id: str) -> None:
    """Drafts that quote the source and cite it, like a real model would."""
    original = provider.generate

    def generate(model: str, system: str, data: Any, schema: Any) -> str:
        if "artifact" in data:
            return str(original(model, system, data, schema))
        provider.calls.append({"model": model})
        if provider.hook:
            provider.hook()
            provider.hook = None
        return json.dumps({"content": "Plan around " + TEXT, "summary": "Uses " + NAME, "citations": [source_id]})

    provider.generate = generate


def setup(core: Any, tmp_path: Path) -> tuple[Any, ...]:
    a, b, worker, provider = core
    worker.settings.erasure_log = tmp_path / "erasures.jsonl"
    ah, bh = register(a, "owner@example.com"), register(b, "developer@example.com")
    wid = workspace(a, ah)
    share(a, b, ah, bh, wid, "developer")
    base = PREFIX + f"/workspaces/{wid}"
    source = a.post(base + "/sources", headers=ah, json={"name": NAME, "text": TEXT}).json()
    cited_provider(provider, source["id"])
    return a, b, worker, provider, ah, bh, wid, base, source


def submit(a: Any, ah: dict[str, str], wid: str, base: str, source_id: str, key: str) -> str:
    task = make_task(a, ah, wid)
    run = a.post(base + f"/tasks/{task['id']}/runs", headers=ah, json={
        "revision": task["revision"], "request_key": key, "mode": "draft", "source_ids": [source_id]})
    expect(run.status_code == 201, run.text)
    return str(run.json()["id"])


def stored(worker: Any, source_id: str) -> str:
    with system_session(worker.engine) as db:
        row = db.get(KnowledgeSource, source_id)
        runs = list(db.scalars(select(AgentRun)))
        return json.dumps([row.text, row.name, row.content_hash] if row else []) + "".join(
            json.dumps(r.inputs) + json.dumps(r.evidence) for r in runs)


def test_owner_erases_source_everywhere_and_reapplies_after_restore(core: Any, tmp_path: Path) -> None:
    a, b, worker, _, ah, bh, wid, base, source = setup(core, tmp_path)
    run_id = submit(a, ah, wid, base, source["id"], "erasure-run-key-0001")
    expect(worker.once())
    finished = a.get(base + "/runs").json()[0]
    expect(finished["status"] == "succeeded" and NAME in json.dumps(finished["evidence"]), finished)

    expect(b.post(base + f"/sources/{source['id']}/erase", headers=bh, json={}).status_code == 403)
    other = workspace(b, bh)
    expect(b.post(PREFIX + f"/workspaces/{other}/sources/{source['id']}/erase", headers=bh,
                  json={}).status_code == 404)
    erased = a.post(base + f"/sources/{source['id']}/erase", headers=ah, json={})
    expect(erased.json() == {"erased": True, "runs_redacted": 1}, erased.text)
    again = a.post(base + f"/sources/{source['id']}/erase", headers=ah, json={})
    expect(again.json() == {"erased": True, "runs_redacted": 0}, "a second erase changes nothing")

    for client, headers in ((a, ah), (b, bh)):
        visible = json.dumps(client.get(base + "/runs", headers=headers).json()) + json.dumps(
            client.get(base + "/sources", headers=headers).json())
        expect("Confidential" not in visible and NAME not in visible, visible)
    expect("Confidential" not in stored(worker, source["id"]) and NAME not in stored(worker, source["id"]))
    log = worker.settings.erasure_log
    expect(len(log.read_text().splitlines()) == 1 and json.loads(log.read_text())["object_id"] == source["id"])
    expect(os.stat(log).st_mode & 0o777 == 0o600)
    with system_session(worker.engine) as db:
        expect(db.query(Erasure).count() == 1)

    # A restore from an older backup brings the text back and loses the erasure row.
    with system_session(worker.engine) as db, db.begin():
        row = db.get(KnowledgeSource, source["id"])
        record = db.get(AgentRun, run_id)
        expect(row is not None and record is not None)
        row.text, row.name, row.content_hash, row.erased_at = TEXT, NAME, "restored-hash", None
        record.inputs = {**record.inputs, "sources": [{**record.inputs["sources"][0], "text": TEXT,
                                                       "name": NAME, "erased": False}]}
        record.evidence = {**record.evidence, "candidate": TEXT, "citations": [{"id": source["id"], "name": NAME}]}
        db.execute(delete(Erasure))
    expect("Confidential" in stored(worker, source["id"]))
    label = worker.settings.erased_source_label
    with system_session(worker.engine) as db, db.begin():
        expect(reapply(db, log, label) == {"logged": 1, "reapplied": 1, "runs_redacted": 1})
    expect("Confidential" not in stored(worker, source["id"]) and NAME not in stored(worker, source["id"]))
    with system_session(worker.engine) as db, db.begin():
        expect(reapply(db, log, label) == {"logged": 1, "reapplied": 0, "runs_redacted": 0}, "idempotent")
    with system_session(worker.engine) as db:
        expect(db.query(Erasure).count() == 1)


def test_erasure_during_a_run_leaves_no_copy_in_its_failure_evidence(core: Any, tmp_path: Path) -> None:
    a, _, worker, provider, ah, _, wid, base, source = setup(core, tmp_path)
    submit(a, ah, wid, base, source["id"], "erasure-run-key-0002")

    def erase_now() -> None:
        with system_session(worker.engine) as db, db.begin():
            row = db.get(KnowledgeSource, source["id"])
            expect(row is not None)
            erase_source(db, worker.settings.erasure_log, row, row.created_by, worker.settings.erased_source_label)

    provider.hook = erase_now  # runs inside the builder call, while the worker holds the text
    expect(worker.once())
    run = a.get(base + "/runs").json()[0]
    expect(run["status"] == "failed" and run["error_code"] == "source_permission_revoked", run)
    expect("Confidential" not in json.dumps(run) and NAME not in json.dumps(run), run)
    expect("Confidential" not in stored(worker, source["id"]))


def test_erasure_during_review_then_rejection_stores_no_copy(core: Any, tmp_path: Path) -> None:
    a, _, worker, provider, ah, _, wid, base, source = setup(core, tmp_path)
    worker.settings.max_builder_iterations = 1
    provider.accepted = False
    submit(a, ah, wid, base, source["id"], "erasure-run-key-0003")
    calls = {"n": 0}

    def erase_on_review() -> None:
        calls["n"] += 1
        with system_session(worker.engine) as db, db.begin():
            row = db.get(KnowledgeSource, source["id"])
            expect(row is not None)
            erase_source(db, worker.settings.erasure_log, row, row.created_by, worker.settings.erased_source_label)

    original = provider.generate

    def generate(model: str, system: str, data: Any, schema: Any) -> str:
        if "artifact" in data and not calls["n"]:
            erase_on_review()  # the reviewer is still thinking when the erasure commits
        return str(original(model, system, data, schema))

    provider.generate = generate
    expect(worker.once())
    run = a.get(base + "/runs").json()[0]
    expect(run["status"] == "failed" and run["error_code"] != "source_permission_revoked", run)
    expect("Confidential" not in json.dumps(run) and NAME not in json.dumps(run), run)


def test_removed_sources_stay_erasable_by_owner_and_erasure_needs_the_log(core: Any, tmp_path: Path) -> None:
    a, b, worker, _, ah, bh, wid, base, source = setup(core, tmp_path)
    expect(b.delete(base + f"/sources/{source['id']}", headers=bh).status_code == 204)
    expect(a.get(base + "/sources", headers=ah).json() == [], "the normal list is unchanged")
    owner_view = a.get(base + "/sources/removed", headers=ah).json()
    expect(owner_view == [{"id": source["id"], "name": NAME, "created_at": owner_view[0]["created_at"]}])
    expect(b.get(base + "/sources/removed", headers=bh).status_code == 403, "only owners see removed sources")
    worker.settings.erasure_log = None
    refused = a.post(base + f"/sources/{source['id']}/erase", headers=ah, json={})
    expect(refused.status_code == 503 and refused.json()["detail"]["code"] == "erasure_unavailable")
    worker.settings.erasure_log = tmp_path / "erasures.jsonl"
    expect(a.post(base + f"/sources/{source['id']}/erase", headers=ah, json={}).status_code == 200)
    expect(a.get(base + "/sources/removed", headers=ah).json() == [])


def test_log_refuses_a_file_others_can_read(tmp_path: Path) -> None:
    from app.erasure import append_log

    log = tmp_path / "wide.jsonl"
    log.write_text("")
    log.chmod(0o644)
    with pytest.raises(PermissionError):
        append_log(log, {"kind": "source"})
    expect(scrub_evidence({"candidate": "x", "iterations": [{"review": "y", "citations": [{"id": "s", "name": "n"}]}]},
                          None) == {"iterations": [{"citations": [{"id": "s"}]}]})
    code = {"repository": {"target": "t", "changes": {"a.py": {"before": "h1", "after": "h2", "diff": "+secret"}}},
            "tests": {"passed": 1, "total": 2, "runtime": "gvisor", "output": "secret"}}
    expect(scrub_evidence(code, "s") == {"repository": {"target": "t", "changes": {"a.py": {"before": "h1", "after": "h2"}}},
                                         "tests": {"passed": 1, "total": 2, "runtime": "gvisor"}})
