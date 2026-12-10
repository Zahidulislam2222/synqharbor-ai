"""Private uploads: FILE-01 (malicious content) and FILE-02 (size, quota, grants)."""
import asyncio
import io
import os
import re
import secrets
import time
import zipfile
import zlib
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from checks import expect
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

from app.database import migrate, system_session
from app.main import create_app
from app.models import AuditEvent, Membership, User
from app.security import BodyLimit
from app.settings import Settings

ORIGIN = "http://testserver"
PREFIX = "/api/v1"
PASSWORD = secrets.token_urlsafe(18)  # generated per run; never a stored credential
def chunk(kind: bytes, body: bytes) -> bytes:
    return len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")


def png(width: int = 4, height: int = 4) -> bytes:
    header = width.to_bytes(4, "big") + height.to_bytes(4, "big") + b"\x08\x02\x00\x00\x00"
    pixels = zlib.compress(b"".join(b"\x00" + b"\x00\x00\x00" * width for _ in range(min(height, 4))))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")


PNG = png()


@pytest.fixture
def clients(tmp_path: Path) -> Iterator[Callable[..., Any]]:
    built: list[Any] = []

    def factory(**overrides: Any) -> Any:
        values: dict[str, Any] = dict(
            _env_file=None, database_url=SecretStr("sqlite://"),
            session_secret=SecretStr(secrets.token_urlsafe(48)), public_origin=ORIGIN, secure_cookies=False,
            cookie_name="test-session", session_rate_limit=10000, auth_rate_limit=1000, write_rate_limit=1000,
            upload_directory=tmp_path / "uploads", upload_min_free_bytes=0)
        values.update(overrides)
        app = create_app(Settings(**values))
        migrate(app.state.engine)
        built.append(app)
        return app

    yield factory
    for app in built:
        app.state.engine.dispose()


def csrf(client: TestClient) -> dict[str, str]:
    return {"Origin": ORIGIN, "X-CSRF-Token": client.get(PREFIX + "/auth/session").json()["csrf"]}


def register(client: TestClient, email: str) -> None:
    result = client.post(PREFIX + "/auth/register", headers=csrf(client),
                         json={"name": email.split("@")[0], "email": email, "password": PASSWORD})
    expect(result.status_code == 201, result.text)


def join(app: Any, wid: str, email: str, role: str) -> None:
    with system_session(app.state.engine) as db:
        uid = db.scalar(select(User.id).where(User.email == email))
        db.add(Membership(workspace_id=wid, user_id=uid, role=role))
        db.commit()


def upload(client: TestClient, wid: str, name: str, data: bytes) -> Any:
    return client.post(PREFIX + "/workspaces/" + wid + "/files", params={"name": name}, content=data,
                       headers={**csrf(client), "Content-Type": "application/octet-stream"})


def setup(app: Any, owner: TestClient) -> str:
    # Unique per app: under the PostgreSQL parity fixture several apps share one database.
    register(owner, "owner-" + secrets.token_hex(4) + "@example.com")
    wid: str = owner.post(PREFIX + "/workspaces", headers=csrf(owner), json={"name": "Files"}).json()["id"]
    return wid


def test_valid_files_store_list_and_download_safely(clients: Callable[..., Any], tmp_path: Path) -> None:
    app = clients()
    with TestClient(app) as owner:
        wid = setup(app, owner)
        for name, data in [("notes.txt", "hello ünïcode\n".encode()), ("data.json", b'{"a": 1}'),
                           ("pixel.png", PNG), ("scan.pdf", b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\n")]:
            result = upload(owner, wid, name, data)
            expect(result.status_code == 201, name + ": " + result.text)
        listing = owner.get(PREFIX + "/workspaces/" + wid + "/files").json()
        expect(sorted(f["name"] for f in listing) == ["data.json", "notes.txt", "pixel.png", "scan.pdf"], str(listing))
        notes = next(f for f in listing if f["name"] == "notes.txt")
        got = owner.get(PREFIX + "/workspaces/" + wid + "/files/" + notes["id"])
        expect(got.content == "hello ünïcode\n".encode(), "exact bytes")
        expect(got.headers["x-content-type-options"] == "nosniff")
        expect(got.headers["content-disposition"].startswith("attachment;"), got.headers["content-disposition"])
        expect("sandbox" in got.headers["content-security-policy"])
        expect("no-store" in got.headers["cache-control"])
        stored = [p for p in (tmp_path / "uploads" / "blobs" / wid).iterdir()]
        expect(len(stored) == 4 and all(p.name == f["sha256"] for p in stored for f in listing if f["sha256"] == p.name),
               "content-addressed per workspace")
        expect(not any((tmp_path / "uploads" / "quarantine").iterdir()), "nothing left in quarantine")


def test_malicious_uploads_are_rejected_and_never_stored(clients: Callable[..., Any], tmp_path: Path) -> None:
    app = clients()
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("a.txt", "x" * 1000)
    cases = [("../escape.txt", b"x"), (".hidden.txt", b"x"), ("dir/inner.txt", b"x"), ("run.exe", b"MZ"),
             ("bundle.zip", archive.getvalue()), ("archive.txt", archive.getvalue()), ("fake.png", b"not an image"),
             ("fake.pdf", b"<html>"), ("nul.txt", b"a\x00b"), ("bad.json", b"{oops"), ("empty.txt", b""),
             ("script.pdf", b"%PDF-1.7\n<< /OpenAction << /S /JavaScript /JS (app.alert(1)) >> >>"),
             ("bomb.png", png(100000, 100000)),
             ("page.html", b"<script>alert(1)</script>"), ("image.svg", b"<svg onload=alert(1)>"),
             ("escaped.pdf", b"%PDF-1.7\n<< /Open#41ction << /S /Java#53cript >> >>"),
             ("packed.pdf", b"%PDF-1.7\n1 0 obj << /Filter /FlateDecode >> stream\n"
              + zlib.compress(b"<< /S /JavaScript /JS (app.alert(1)) >>") + b"\nendstream"),
             ("polyglot.jpg", b"\xff\xd8\xff\xe0" + archive.getvalue() + b"\xff\xd9"),
             ("appended.png", PNG + b"trailing data"),
             ("polyglot.png", PNG + archive.getvalue()),
             ("deep.json", b"[" * 200000 + b"]" * 200000)]
    with TestClient(app) as owner:
        wid = setup(app, owner)
        for name, data in cases:
            result = upload(owner, wid, name, data)
            expect(result.status_code == 422 and result.json()["detail"]["code"] == "file_rejected",
                   name + " -> " + str(result.status_code) + " " + result.text)
        expect(owner.get(PREFIX + "/workspaces/" + wid + "/files").json() == [], "no records")
        root = tmp_path / "uploads"
        expect(not root.exists() or not [p for p in root.rglob("*") if p.is_file()], "no bytes on disk")
        with system_session(app.state.engine) as db:
            rejected = db.scalars(select(AuditEvent.resource_id).where(AuditEvent.action == "file.rejected")).all()
        expect(len(rejected) == len(cases), "every rejection is audited: " + str(rejected))


def test_size_quota_and_busy_limits(clients: Callable[..., Any]) -> None:
    app = clients(upload_max_bytes=100, upload_workspace_bytes=150, upload_max_files=3)
    with TestClient(app) as owner:
        wid = setup(app, owner)
        expect(upload(owner, wid, "big.txt", b"x" * 101).status_code == 413, "per-file limit")
        expect(upload(owner, wid, "a.txt", b"x" * 100).status_code == 201)
        quota = upload(owner, wid, "b.txt", b"y" * 60)
        expect(quota.status_code == 409 and quota.json()["detail"]["code"] == "quota_exceeded", quota.text)
        expect(upload(owner, wid, "a.txt", b"z").status_code == 409, "names are unique")
        expect(upload(owner, wid, "c.txt", b"c").status_code == 201)
        expect(upload(owner, wid, "d.txt", b"d").status_code == 201)
        expect(upload(owner, wid, "e.txt", b"e").json()["detail"]["code"] == "quota_exceeded", "file count")
        expect(owner.post(PREFIX + "/workspaces", headers=csrf(owner), json={"name": "x" * 70000}).status_code == 413,
               "other routes keep the small body limit")
    full = clients(upload_total_bytes=10)
    with TestClient(full) as owner:
        wid = setup(full, owner)
        result = upload(owner, wid, "a.txt", b"x" * 20)
        expect(result.status_code == 507 and result.json()["detail"]["code"] == "storage_full", result.text)
    disk = clients(upload_min_free_bytes=10 ** 18)
    with TestClient(disk) as owner:
        wid = setup(disk, owner)
        expect(upload(owner, wid, "a.txt", b"x").status_code == 507, "minimum free disk space")
    off = clients(upload_directory=None)
    with TestClient(off) as owner:
        wid = setup(off, owner)
        expect(upload(owner, wid, "a.txt", b"x").json()["detail"]["code"] == "uploads_unavailable")


def test_grants_deletion_and_links(clients: Callable[..., Any], tmp_path: Path) -> None:
    app = clients()
    with TestClient(app) as owner, TestClient(app) as client, TestClient(app) as stranger:
        wid = setup(app, owner)
        register(client, "client@example.com")
        register(stranger, "stranger@example.com")
        join(app, wid, "client@example.com", "client")
        mine = upload(client, wid, "client.txt", b"same").json()["id"]
        theirs = upload(owner, wid, "owner.txt", b"same").json()["id"]
        base = PREFIX + "/workspaces/" + wid + "/files"
        expect(stranger.get(base).status_code == 404 and stranger.get(base + "/" + mine).status_code == 404)
        expect(client.delete(base + "/" + theirs, headers=csrf(client)).status_code == 403, "clients delete own only")
        expect(client.delete(base + "/" + mine, headers=csrf(client)).status_code == 204)
        expect(owner.get(base + "/" + theirs).content == b"same", "shared content survives one deletion")
        uid = client.get(PREFIX + "/auth/session").json()["user"]["id"]
        expect(owner.delete(PREFIX + "/workspaces/" + wid + "/members/" + uid, headers=csrf(owner)).status_code == 204)
        expect(client.get(base + "/" + theirs).status_code == 404, "downloads follow current membership")
        expect(owner.delete(base + "/" + theirs, headers=csrf(owner)).status_code == 204)
        expect(not list((tmp_path / "uploads" / "blobs" / wid).iterdir()), "content leaves storage with the last record")
        expect(len(list((tmp_path / "uploads" / "trash" / wid).iterdir())) == 1, "and waits in trash for backups")
        linked = upload(owner, wid, "link.txt", b"secret target").json()
        blob = tmp_path / "uploads" / "blobs" / wid / linked["sha256"]
        outside = tmp_path / "outside.txt"
        outside.write_bytes(b"secret target")
        blob.unlink()
        blob.symlink_to(outside)
        damaged = owner.get(base + "/" + linked["id"])
        expect(damaged.status_code == 500 and damaged.json()["detail"]["code"] == "file_damaged",
               "a link in storage is never followed")


def test_upload_slots_bound_buffered_bodies() -> None:
    sent: list[dict[str, Any]] = []
    reached: list[int] = []

    async def inner(scope: Any, receive: Any, send: Any) -> None:
        reached.append(1)

    limit = BodyLimit(inner, maximum=10, large=re.compile(r"/files"), large_maximum=100, large_slots=1)

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"x" * 50, "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    async def scenario() -> None:
        scope = {"type": "http", "method": "POST", "path": "/files", "headers": []}
        limit.large_active = {"other"}  # one upload already buffering
        await limit(scope, receive, send)
        limit.large_active = set()
        await limit(scope, receive, send)
        await limit({**scope, "path": "/other"}, receive, send)

    asyncio.run(scenario())
    statuses = [m["status"] for m in sent if m["type"] == "http.response.start"]
    expect(statuses == [503, 413], "busy, then allowed on the upload path, then too big elsewhere: " + str(statuses))
    expect(reached == [1] and limit.large_active == set(), "slot released after the request")


def test_trash_is_purged_after_its_window(clients: Callable[..., Any], tmp_path: Path) -> None:
    app = clients(upload_trash_seconds=1)
    with TestClient(app) as owner:
        wid = setup(app, owner)
        first = upload(owner, wid, "a.txt", b"first").json()["id"]
        expect(owner.delete(PREFIX + "/workspaces/" + wid + "/files/" + first, headers=csrf(owner)).status_code == 204)
        trashed = list((tmp_path / "uploads" / "trash" / wid).iterdir())
        expect(len(trashed) == 1)
        old = time.time() - 10
        os.utime(trashed[0], (old, old))
        upload(owner, wid, "b.txt", b"second")
        expect(not trashed[0].exists(), "expired trash is removed permanently")


def test_admission_link_root_and_delete_upload_race(clients: Callable[..., Any], tmp_path: Path) -> None:
    app = clients()
    with TestClient(app) as owner:
        wid = setup(app, owner)
        base = PREFIX + "/workspaces/" + wid + "/files"
        anonymous = owner.post(base, params={"name": "a.txt"}, content=b"x",
                               headers={"Origin": ORIGIN, "X-CSRF-Token": "wrong"})
        expect(anonymous.status_code == 403 and anonymous.json()["detail"]["code"] == "csrf_failed",
               "no upload slot without a valid session token: " + anonymous.text)
        first = upload(owner, wid, "a.txt", b"same bytes").json()
        expect(owner.delete(base + "/" + first["id"], headers=csrf(owner)).status_code == 204)
        again = upload(owner, wid, "b.txt", b"same bytes")
        expect(again.status_code == 201, again.text)
        expect(owner.get(base + "/" + again.json()["id"]).content == b"same bytes",
               "an upload after a delete of the same bytes keeps its own copy")
    linked_root = tmp_path / "linked"
    real = tmp_path / "real"
    real.mkdir()
    linked_root.symlink_to(real, target_is_directory=True)
    linked = clients(upload_directory=linked_root)
    with TestClient(linked) as owner:
        wid = setup(linked, owner)
        expect(upload(owner, wid, "a.txt", b"x").json()["detail"]["code"] == "uploads_unavailable",
               "a linked upload root disables uploads")


def test_rollback_restores_deleted_content(tmp_path: Path) -> None:
    from app.files import discard, restore

    root = tmp_path / "u"
    (root / "blobs" / "w").mkdir(parents=True)
    (root / "blobs" / "w" / "d").write_bytes(b"content")
    discard(root, "w", "d")
    expect(not (root / "blobs" / "w" / "d").exists() and (root / "trash" / "w" / "d").exists())
    restore(root, "w", "d")
    expect((root / "blobs" / "w" / "d").read_bytes() == b"content", "a failed delete puts the content back")


def test_ordinary_files_are_not_mistaken_for_attacks(clients: Callable[..., Any]) -> None:
    app = clients()
    noise = bytes((i * 7919 + 13) % 251 for i in range(300000)).replace(b"PK\x05\x06", b"PK\x05\x07")
    samples = [("photo.jpg", b"\xff\xd8\xff\xe0" + b"\x1f\x8b\x08PK\x03\x04" + noise + b"\xff\xd9"),
               ("chrome.pdf", b"%PDF-1.7\n<< /BaseFont /AAAAAA+ArialMT /Type /Font >> /JSONLike 1\n%%EOF"),
               ("big.png", png(64, 64))]
    with TestClient(app) as owner:
        wid = setup(app, owner)
        for name, data in samples:
            result = upload(owner, wid, name, data)
            expect(result.status_code == 201, name + " was rejected: " + result.text)
