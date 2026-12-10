"""Source erasure (DATA-01/02): remove a knowledge source's text everywhere this service
copies it, and keep a record that survives database restores.

Copies of source content this service keeps:
- the source row (name, text and an unsalted content hash);
- each run's ``inputs["sources"]`` snapshot (the exact text a run was built from);
- each run's ``evidence``: citations (source name and hash), and model drafts, summaries
  and review notes that may quote the source.
Erasure blanks the source row and its snapshots, and from every run that used the source
removes draft text, summaries and review notes and reduces citations to the source id. It
runs in one transaction under the workspace lock. Approved artifacts (the work products in
the artifacts table) are kept, but they can no longer be delivered because their source is
gone. A run still in progress fails at its next checkpoint and stores scrubbed evidence.

Each erasure is recorded in the ``erasures`` table and appended to ``SH_ERASURE_LOG``, a
file outside the database and the file backups; erasure is refused when that log is not
configured. Restoring an older backup brings erased text back:
``python -m app.manage reapply-erasures`` reads the log and erases again, and must run
after every restore before the service serves traffic (docs/operations.md). Backups keep
erased text until they expire under the backup retention period.
"""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .coordination import lock_workspace
from .models import AgentRun, Erasure, KnowledgeSource, now

DRAFT_FIELDS = ("candidate", "summary", "review")
TEST_FIELDS = ("passed", "total", "runtime")


def scrub_evidence(evidence: dict[str, Any], source_id: str | None) -> dict[str, Any]:
    """Evidence without model text; citations of ``source_id`` (or all, if None) reduced to ids."""
    def clean(part: dict[str, Any]) -> dict[str, Any]:
        result = {k: v for k, v in part.items() if k not in DRAFT_FIELDS}
        repository = part.get("repository")
        if isinstance(repository, dict) and isinstance(repository.get("changes"), dict):
            # Model-written file contents can quote a source; keep only the hashes.
            result["repository"] = {**repository, "changes": {
                path: {k: v for k, v in change.items() if k != "diff"} if isinstance(change, dict) else change
                for path, change in repository["changes"].items()}}
        if isinstance(part.get("tests"), dict):
            result["tests"] = {k: v for k, v in part["tests"].items() if k in TEST_FIELDS}
        if isinstance(part.get("citations"), list):
            result["citations"] = [{"id": c.get("id")} if source_id is None or c.get("id") == source_id else c
                                   for c in part["citations"] if isinstance(c, dict)]
        return result

    scrubbed = clean(evidence)
    if isinstance(evidence.get("iterations"), list):
        scrubbed["iterations"] = [clean(i) if isinstance(i, dict) else i for i in evidence["iterations"]]
    return scrubbed


def erase_source_copies(db: Session, source: KnowledgeSource, label: str) -> int:
    """Blank the source row, its run-input snapshots and run evidence. Returns runs changed."""
    source.text, source.name, source.content_hash = "", label, ""
    source.revoked_at = source.revoked_at or now()
    source.erased_at = source.erased_at or now()
    changed = 0
    runs = db.scalars(select(AgentRun).where(AgentRun.workspace_id == source.workspace_id))
    for run in runs:
        snapshots = run.inputs.get("sources") if isinstance(run.inputs, dict) else None
        if not snapshots or not any(s.get("id") == source.id for s in snapshots):
            continue
        redacted = [{**s, "name": label, "text": "", "content_hash": "", "erased": True}
                    if s.get("id") == source.id else s for s in snapshots]
        evidence = scrub_evidence(run.evidence or {}, source.id)
        if redacted == snapshots and evidence == (run.evidence or {}):
            continue
        # Reassign whole JSON values so the ORM records the change.
        run.inputs = {**run.inputs, "sources": redacted}
        run.evidence = evidence
        changed += 1
    return changed


def append_log(path: Path, record: dict[str, Any]) -> None:
    line = (json.dumps(record, sort_keys=True) + "\n").encode()
    created = not path.exists()
    descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise PermissionError("erasure log must be a regular file readable only by its owner")
        os.write(descriptor, line)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    if created:  # make the new directory entry durable too
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)


def erase_source(db: Session, log: Path, source: KnowledgeSource, actor_id: str, label: str) -> int | None:
    """Erase once. Returns runs changed, or None when the source was already erased."""
    if source.erased_at is not None:
        return None
    changed = erase_source_copies(db, source, label)
    record = Erasure(workspace_id=source.workspace_id, kind="source", object_id=source.id,
                     actor_id=actor_id, erased_at=now())
    db.add(record)
    db.flush()
    # Written before commit: a crash after this line leaves a log entry whose reapply is a
    # harmless no-op if the transaction rolled back, never a lost erasure.
    append_log(log, {"kind": "source", "object_id": source.id, "workspace_id": source.workspace_id,
                     "erased_at": record.erased_at})
    return changed


def reapply(db: Session, log: Path, label: str) -> dict[str, int]:
    """Erase again everything in the log that a restore brought back. Idempotent."""
    seen = reapplied = runs = 0
    for line in log.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        if entry.get("kind") != "source":
            continue
        seen += 1
        source = db.get(KnowledgeSource, str(entry["object_id"]))
        if source is None:
            continue
        lock_workspace(db, source.workspace_id)
        restored = bool(source.text) or source.erased_at is None
        changed = erase_source_copies(db, source, label)
        if restored or changed:
            reapplied += 1
            runs += changed
        if db.scalar(select(Erasure.id).where(Erasure.object_id == source.id)) is None:
            db.add(Erasure(workspace_id=source.workspace_id, kind="source", object_id=source.id,
                           actor_id=None, erased_at=int(entry.get("erased_at") or now())))
    return {"logged": seen, "reapplied": reapplied, "runs_redacted": runs}
