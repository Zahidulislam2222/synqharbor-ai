"""Scheduled encrypted archives: format, key separation, retention and templates."""
import datetime as dt
import hashlib
import importlib.util
import io
import json
import sys
import tarfile
from pathlib import Path
from string import Template
from types import ModuleType

import pytest
from checks import expect
from cryptography.exceptions import InvalidTag

INFRA = Path(__file__).resolve().parents[2] / "infra" / "backend"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("synqharbor_backup_archive", INFRA / "backup_archive.py")
    if spec is None or spec.loader is None:
        raise AssertionError("backup_archive.py not importable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


archive = load()
KEYS = archive.generate_keys()  # one 4096-bit pair per run keeps the suite fast


def config(tmp_path: Path, **overrides: object) -> object:
    public = tmp_path / "public.pem"
    public.write_bytes(KEYS[1])
    values: dict[str, object] = {"database": "synqharbor_ai", "directory": str(tmp_path / "archives"),
                                 "public_key": str(public), "retention_days": 14, "max_dump_bytes": 1_000_000}
    values.update(overrides)
    return archive.BackupConfig(**values)


def test_round_trip_needs_the_private_key_and_detects_tampering() -> None:
    data = b"PGDMP" + bytes(range(256)) * 10
    sealed = archive.encrypt(data, KEYS[1])
    expect(data not in sealed and sealed.startswith(archive.MAGIC), "archive is ciphertext with a format marker")
    expect(archive.decrypt(sealed, KEYS[0]) == data, "the key holder recovers the exact dump")
    tampered = sealed[:-1] + bytes([sealed[-1] ^ 1])
    with pytest.raises(InvalidTag):
        archive.decrypt(tampered, KEYS[0])
    other_private, _ = archive.generate_keys()
    with pytest.raises(ValueError):
        archive.decrypt(sealed, other_private)
    expect(archive.encrypt(data, KEYS[1]) != sealed, "every archive uses a fresh content key and nonce")


def test_retention_selects_only_old_archives_of_this_database() -> None:
    now = dt.datetime(2026, 12, 9, 3, 0, tzinfo=dt.UTC)
    names = [archive.archive_name("synqharbor_ai", now - dt.timedelta(days=days)) for days in (0, 13, 15, 40)]
    names += ["synqharbor_ai-notadate.dump.shb1", "other_db-20200101T000000Z.dump.shb1", "readme.txt"]
    old = archive.expired(names, "synqharbor_ai", now, 14)
    expect(old == sorted(names[2:4]), str(old))


def test_store_writes_private_archive_and_manifest_then_prunes(tmp_path: Path) -> None:
    cfg = config(tmp_path, retention_days=1)
    Path(cfg.directory).mkdir(mode=0o755)
    (Path(cfg.directory) / "leftover.dump.shb1.partial").write_bytes(b"interrupted")
    orphan = Path(cfg.directory) / ("synqharbor_ai-20261130T000000Z" + archive.SUFFIX + ".json")
    orphan.write_text("{}")
    first = archive.store(cfg, b"old dump", {"users": 1}, now=dt.datetime(2026, 12, 1, tzinfo=dt.UTC))
    second = archive.store(cfg, b"new dump", {"users": 2}, now=dt.datetime(2026, 12, 9, tzinfo=dt.UTC))
    expect(second["removed"] == [first["archive"]], str(second))
    directory = Path(cfg.directory)
    files = sorted(p.name for p in directory.iterdir())
    expect(files == [second["archive"], second["archive"] + ".json"], "partial and orphan files pruned: " + str(files))
    expect(directory.stat().st_mode & 0o777 == 0o700, "existing directory tightened to 0700")
    manifest = json.loads((directory / (second["archive"] + ".json")).read_text())
    expect(manifest["row_counts"] == {"users": 2} and manifest["bytes"] == second["bytes"])
    expect(archive.decrypt((directory / second["archive"]).read_bytes(), KEYS[0]) == b"new dump")


def test_store_refuses_empty_or_oversized_dumps(tmp_path: Path) -> None:
    cfg = config(tmp_path, max_dump_bytes=4)
    for dump in (b"", b"12345"):
        with pytest.raises(RuntimeError):
            archive.store(cfg, dump, {})


def test_config_rejects_unsafe_values(tmp_path: Path) -> None:
    for bad in ({"retention_days": 0}, {"max_dump_bytes": 0}, {"database": "x; DROP"}):
        with pytest.raises(ValueError):
            config(tmp_path, **bad)


def test_backup_templates_render_every_placeholder() -> None:
    values = {"COMPOSE_PROJECT": "p", "BACKEND_ROOT": "/b", "DATABASE": "d", "DUMP_TIMEOUT_SECONDS": "600",
              "PYTHON": "/py", "BACKUP_ROOT": "/r", "BACKUP_DIRECTORY": "/r/archives",
              "SERVICE_TIMEOUT_SECONDS": "900", "BACKUP_CALENDAR": "*-*-* 03:30:00 UTC",
              "MAX_DUMP_BYTES": "1048576", "UPLOAD_DIRECTORY": "/s/api/uploads",
              "ERASURE_LOG": "/s/api/erasures.jsonl"}
    for name in ("backup.sh.template", "backup.service.template", "backup.timer.template"):
        rendered = Template((INFRA / name).read_text(encoding="utf-8")).substitute(values)
        expect(not any("${" + key + "}" in rendered for key in values), name + " left a placeholder")
    script = Template((INFRA / "backup.sh.template").read_text(encoding="utf-8")).substitute(values)
    expect('"$container"' in script and '"${PSQL[1]}"' in script and "set -euo pipefail" in script,
           "shell variables survive rendering")
    expect("--snapshot=" in script and "store " in script.split("pg_dump")[-1], "store runs after, not inside, the dump")
    expect(script.index("store-files") > script.index(" store "), "files are archived after the database dump")
    expect('install -m 0600 "/s/api/erasures.jsonl"' in script and script.index("erasures.jsonl") > script.index("store-files"),
           "the erasure log is copied after the archives, owner-only")
    limit_block = script[script.index("ulimit -f"):script.index(")", script.index("dump\"")) + 1]
    expect(script.index("(\n  ulimit -f") < script.index("pg_dump --username") < script.index("\n)\n"),
           "the file-size limit applies to pg_dump only: " + limit_block)


def test_files_archive_holds_blobs_and_trash_but_never_links(tmp_path: Path) -> None:
    uploads = tmp_path / "uploads"
    (uploads / "blobs" / "w1").mkdir(parents=True)
    (uploads / "trash" / "w1").mkdir(parents=True)
    (uploads / "quarantine").mkdir()
    kept = b"kept content"
    (uploads / "blobs" / "w1" / hashlib.sha256(kept).hexdigest()).write_bytes(kept)
    (uploads / "trash" / "w1" / "deleted").write_bytes(b"deleted content")
    (uploads / "quarantine" / "x.part").write_bytes(b"half written")
    secret = tmp_path / "secret.txt"
    secret.write_bytes(b"outside")
    (uploads / "blobs" / "w1" / "link").symlink_to(secret)
    settings = config(tmp_path)
    result = archive.store_files(settings, uploads)
    expect(result["files"] == 2, str(result))
    stored = Path(settings.directory) / result["archive"]
    manifest = json.loads((stored.parent / (stored.name + ".json")).read_text())
    payload = archive.decrypt(stored.read_bytes(), KEYS[0])
    expect(hashlib.sha256(payload).hexdigest() == manifest["tar_sha256"])
    with tarfile.open(fileobj=io.BytesIO(payload)) as handle:
        names = sorted(handle.getnames())
        expect(all(member.isreg() for member in handle.getmembers()), "regular files only")
    expect(names == ["blobs/w1/" + hashlib.sha256(kept).hexdigest(), "trash/w1/deleted"], str(names))
    with pytest.raises(RuntimeError):
        archive.store_files(config(tmp_path, max_files_bytes=5), uploads)
    empty = archive.store_files(settings, tmp_path / "missing")
    expect(empty["files"] == 0, "no upload directory still produces a (empty) archive")


def test_files_archive_finds_content_moved_to_trash_and_purges_old_trash(tmp_path: Path) -> None:
    import os
    import time

    uploads = tmp_path / "uploads"
    (uploads / "blobs" / "w").mkdir(parents=True)
    (uploads / "trash" / "w").mkdir(parents=True)
    (uploads / "trash" / "w" / "moved").write_bytes(b"moved during the run")
    payload, count = archive.files_tar(uploads, 1000)
    expect(count == 1)
    stale = uploads / "trash" / "w" / "stale"
    stale.write_bytes(b"old")
    old = time.time() - 10_000
    os.utime(stale, (old, old))
    result = archive.store_files(config(tmp_path, trash_seconds=60), uploads)
    expect(result["trash_purged"] == 1 and not stale.exists(), "the nightly run purges expired trash")
    expect((uploads / "trash" / "w" / "moved").exists(), "recent trash is kept")
