"""Private workspace uploads (FILE-01, FILE-02).

Validation happens in memory before anything touches disk:
- the name is a plain file name (no path parts, no leading dot) with an allowed type;
- the content matches that type's signature: PNG/JPEG/PDF magic bytes, or strict UTF-8
  text without NUL bytes (JSON must also parse). Archives and anything else are rejected;
- PDFs with active content (JavaScript, launch actions, embedded files) are rejected;
- PNG dimensions are bounded from the header. The server never decodes images.

Storage: the body is written to a quarantine file (O_EXCL, O_NOFOLLOW, mode 0600), synced
and renamed into blobs/<workspace_id>/<sha256>. Paths come only from ids and hashes. Blobs
are per workspace, so deleting one workspace's file never removes another's content.

Limits, checked under the workspace lock: per file, per workspace, file count, the whole
upload directory, and a minimum of free disk space left after the write. The request body
limit and the number of uploads buffered at once are enforced earlier, in BodyLimit.

Deletion moves content to trash/ (see `discard`); trash older than upload_trash_seconds
is removed on later uploads and deletions. Backups keep their own copies for their
retention period.

Downloads re-check membership on every request, verify the stored hash, and are always
served as attachments with `nosniff` and a sandboxing CSP, so a file is never rendered
as a page of this site.
"""
import asyncio
import hashlib
import json
import os
import re
import shutil
import stat
import time
import uuid
import zlib
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Annotated, Any, NoReturn
from urllib.parse import quote

from fastapi import Depends, FastAPI, Request, Response
from sqlalchemy import event, func, select
from sqlalchemy.orm import Session

from .coordination import lock_workspace
from .models import Membership, StoredFile, User
from .settings import Settings

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._()-]{0,99}")
MEDIA_TYPES = {"txt": "text/plain", "md": "text/markdown", "csv": "text/csv", "json": "application/json",
               "pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}
PNG = b"\x89PNG\r\n\x1a\n"
JPEG = b"\xff\xd8\xff"
PDF = b"%PDF-"
# Whole PDF names only: a name ends at whitespace or a delimiter, so /AAAAAA+Font is not /AA.
PDF_ACTIVE = re.compile(rb"/(?:JavaScript|JS|Launch|EmbeddedFile|RichMedia|OpenAction|AA|XFA|SubmitForm"
                        rb"|ImportData|GoToR|GoToE)(?=[\s()<>\[\]{}/%]|$)")
PDF_ESCAPE = re.compile(rb"#([0-9A-Fa-f]{2})")
PDF_STREAM = re.compile(rb"stream\r?\n")
# A ZIP archive is read from its end record, which sits within the last 64 KiB + 22 bytes.
ZIP_END = b"PK\x05\x06"
ZIP_END_WINDOW = 65557
# Decompressed PDF stream bytes scanned per file; more than this is rejected as too complex.
PDF_INFLATE_BUDGET = 41943040
DOWNLOAD_HEADERS = {"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store",
                    "Content-Security-Policy": "sandbox; default-src 'none'"}


def check(name: str, data: bytes, config: Settings) -> str:
    """Return the media type, or raise ValueError with a short reason code."""
    if not NAME.fullmatch(name) or ".." in name:
        raise ValueError("bad_name")
    extension = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if extension not in config.upload_types or extension not in MEDIA_TYPES:
        raise ValueError("type_not_allowed")
    if not data:
        raise ValueError("empty")
    if extension == "png":
        if not data.startswith(PNG) or data[12:16] != b"IHDR" or len(data) < 24 or not png_complete(data):
            raise ValueError("content_mismatch")
        width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        if width * height > config.upload_image_pixels:
            raise ValueError("image_too_large")
    elif extension in ("jpg", "jpeg"):
        if not data.startswith(JPEG) or not data.rstrip(b"\x00\r\n ").endswith(b"\xff\xd9"):
            raise ValueError("content_mismatch")
    elif extension == "pdf":
        if not data.startswith(PDF):
            raise ValueError("content_mismatch")
        if pdf_active(data):
            raise ValueError("active_content")
    else:
        if b"\x00" in data:
            raise ValueError("content_mismatch")
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError("content_mismatch") from error
        if extension == "json":
            try:
                json.loads(text)
            except (ValueError, RecursionError) as error:  # deep nesting is rejected, not a 500
                raise ValueError("content_mismatch") from error
    if extension in ("jpg", "jpeg", "pdf") and ZIP_END in data[-ZIP_END_WINDOW:]:
        raise ValueError("embedded_archive")
    return MEDIA_TYPES[extension]


def png_complete(data: bytes) -> bool:
    """Walk the PNG chunks: the file must end exactly at its IEND chunk (nothing appended)."""
    position = len(PNG)
    while position + 12 <= len(data):
        length = int.from_bytes(data[position:position + 4], "big")
        kind = data[position + 4:position + 8]
        position += 12 + length
        if kind == b"IEND":
            return position == len(data)
    return False


def pdf_active(data: bytes) -> bool:
    """Best-effort screen for active PDF content: decodes #xx name escapes and inflates
    FlateDecode streams (within a byte budget) before looking for action markers.
    Files are never rendered or executed here; this narrows what is accepted."""
    def marked(chunk: bytes) -> bool:
        plain = PDF_ESCAPE.sub(lambda m: bytes([int(m.group(1), 16)]), chunk)
        return PDF_ACTIVE.search(plain) is not None

    if marked(data):
        return True
    budget = PDF_INFLATE_BUDGET
    for found in PDF_STREAM.finditer(data):
        start = found.end()
        end = data.find(b"endstream", start)
        if end < 0:
            break
        inflater = zlib.decompressobj()
        try:
            plain = inflater.decompress(data[start:end], budget + 1)
        except zlib.error:
            continue  # not Flate (images and other filters); raw bytes were already scanned
        budget -= len(plain)
        if budget < 0 or inflater.unconsumed_tail:
            return True  # too much hidden content to screen: treat as active
        if marked(plain):
            return True
    return False


def directory_bytes(root: Path) -> int:
    total = 0
    for folder, _, files in os.walk(root, followlinks=False):
        for item in files:
            try:
                total += (Path(folder) / item).lstat().st_size
            except OSError:
                continue
    return total


def store(root: Path, workspace_id: str, digest: str, data: bytes) -> bool:
    """Write content once; returns True when this call created the blob."""
    quarantine, blobs = root / "quarantine", root / "blobs" / workspace_id
    for folder in (root, quarantine, root / "blobs", blobs):
        folder.mkdir(mode=0o700, exist_ok=True)
        if folder.is_symlink():
            raise OSError("upload directory is a link")
    target = blobs / digest
    if target.is_symlink():
        target.unlink()
    elif target.exists():
        return False  # same content already stored for this workspace
    staging = quarantine / (uuid.uuid4().hex + ".part")
    descriptor = os.open(staging, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(staging, target)
    finally:
        if staging.exists():
            staging.unlink()
    return True


def read_blob(path: Path) -> bytes:
    """Read stored content without following a link at the final path component."""
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError:
        return b""
    with os.fdopen(descriptor, "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            return b""
        return handle.read()


def on_rollback(db: Session, action: Callable[[], None]) -> None:
    """Run `action` if this transaction rolls back instead of committing."""
    state = {"committed": False}

    def committed(_session: Session) -> None:
        state["committed"] = True

    def rolled_back(_session: Session) -> None:
        if not state["committed"]:
            action()

    event.listen(db, "after_commit", committed, once=True)
    event.listen(db, "after_rollback", rolled_back, once=True)


def discard(root: Path, workspace_id: str, digest: str) -> None:
    """Move deleted content to trash/. The nightly backup archives blobs after the database
    dump; keeping deletions in trash for longer than one backup interval means every file
    record in that dump still finds its content in the same backup run."""
    blob = root / "blobs" / workspace_id / digest
    if blob.is_symlink() or not blob.exists():
        blob.unlink(missing_ok=True)
        return
    trash = root / "trash" / workspace_id
    trash.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.replace(blob, trash / digest)
    os.utime(trash / digest)  # trash age counts from deletion


def restore(root: Path, workspace_id: str, digest: str) -> None:
    trashed, blob = root / "trash" / workspace_id / digest, root / "blobs" / workspace_id / digest
    if trashed.exists() and not blob.exists():
        os.replace(trashed, blob)


def purge(root: Path, older_than: int) -> None:
    """Permanently remove trash older than `older_than` seconds."""
    cutoff = time.time() - older_than
    for folder, _, names in os.walk(root / "trash", followlinks=False):
        for name in names:
            path = Path(folder) / name
            try:
                if path.lstat().st_mtime < cutoff:
                    path.unlink()
            except OSError:
                continue


def install_file_routes(app: FastAPI, config: Settings, database: Callable[[], Iterator[Session]],
                        actor: Callable[..., User], member: Callable[..., Membership],
                        audit: Callable[[Session, str, User, str, str], None],
                        reject: Callable[[int, str], NoReturn]) -> None:
    prefix = config.api_prefix + "/workspaces/{workspace_id}/files"
    root = config.upload_directory

    def available() -> Path:
        if root is None or root.is_symlink():
            reject(503, "uploads_unavailable")
        try:
            root.mkdir(mode=0o700, exist_ok=True)
        except OSError:
            reject(503, "uploads_unavailable")
        return root

    @app.get(prefix)
    def list_files(workspace_id: str, user: Annotated[User, Depends(actor)],
                   db: Annotated[Session, Depends(database, scope="function")]) -> list[dict[str, Any]]:
        member(db, workspace_id, user)
        rows = db.execute(select(StoredFile, User.name).join(User, User.id == StoredFile.created_by)
                          .where(StoredFile.workspace_id == workspace_id)
                          .order_by(StoredFile.created_at.desc()).limit(config.list_limit)).all()
        return [{"id": f.id, "name": f.name, "media_type": f.media_type, "size": f.size, "sha256": f.sha256,
                 "created_at": f.created_at, "uploader": name, "mine": f.created_by == user.id} for f, name in rows]

    @app.post(prefix, status_code=201)
    async def upload(workspace_id: str, name: str, request: Request, user: Annotated[User, Depends(actor)],
                     db: Annotated[Session, Depends(database, scope="function")]) -> dict[str, str]:
        data = await request.body()

        def work() -> dict[str, str]:
            member(db, workspace_id, user, {"owner", "developer", "client"})
            folder = available()
            if len(data) > config.upload_max_bytes:
                reject(413, "body_limit")
            try:
                media_type = check(name, data, config)
            except ValueError as error:
                audit(db, workspace_id, user, "file.rejected", str(error))
                db.commit()  # keep the evidence of the rejected attempt
                reject(422, "file_rejected")
            digest = hashlib.sha256(data).hexdigest()
            lock_workspace(db, workspace_id)
            if db.scalar(select(StoredFile.id).where(StoredFile.workspace_id == workspace_id,
                                                     StoredFile.name == name)):
                reject(409, "name_taken")
            count, used = db.execute(select(func.count(), func.coalesce(func.sum(StoredFile.size), 0))
                                     .where(StoredFile.workspace_id == workspace_id)).one()
            if count >= config.upload_max_files or used + len(data) > config.upload_workspace_bytes:
                reject(409, "quota_exceeded")
            if directory_bytes(folder) + len(data) > config.upload_total_bytes:
                reject(507, "storage_full")
            if shutil.disk_usage(folder).free - len(data) < config.upload_min_free_bytes:
                reject(507, "storage_full")
            purge(folder, config.upload_trash_seconds)
            # If the commit fails, the content stays as an unreferenced blob (counted in the
            # total, archived, never served): removing it after the lock is released could
            # delete content a concurrent upload of the same bytes has just recorded.
            store(folder, workspace_id, digest, data)
            record = StoredFile(workspace_id=workspace_id, name=name, media_type=media_type, size=len(data),
                                sha256=digest, created_by=user.id)
            db.add(record)
            db.flush()
            audit(db, workspace_id, user, "file.stored", record.id)
            return {"id": record.id, "sha256": digest}

        return await asyncio.to_thread(work)

    @app.get(prefix + "/{file_id}")
    def download(workspace_id: str, file_id: str, user: Annotated[User, Depends(actor)],
                 db: Annotated[Session, Depends(database, scope="function")]) -> Response:
        member(db, workspace_id, user)
        folder = available()
        record = db.get(StoredFile, file_id)
        if record is None or record.workspace_id != workspace_id:
            reject(404, "not_found")
        data = read_blob(folder / "blobs" / workspace_id / record.sha256)
        if hashlib.sha256(data).hexdigest() != record.sha256:
            reject(500, "file_damaged")
        disposition = "attachment; filename*=UTF-8''" + quote(record.name)
        return Response(data, media_type=record.media_type,
                        headers={**DOWNLOAD_HEADERS, "Content-Disposition": disposition})

    @app.delete(prefix + "/{file_id}", status_code=204)
    def remove(workspace_id: str, file_id: str, user: Annotated[User, Depends(actor)],
               db: Annotated[Session, Depends(database, scope="function")]) -> None:
        membership = member(db, workspace_id, user)
        record = db.get(StoredFile, file_id)
        if record is None or record.workspace_id != workspace_id:
            reject(404, "not_found")
        if membership.role not in ("owner", "developer") and record.created_by != user.id:
            reject(403, "permission_denied")
        lock_workspace(db, workspace_id)
        digest = record.sha256
        db.delete(record)
        db.flush()
        audit(db, workspace_id, user, "file.deleted", file_id)
        still_used = db.scalar(select(StoredFile.id).where(StoredFile.workspace_id == workspace_id,
                                                           StoredFile.sha256 == digest))
        if not still_used and root is not None:
            # Moved while the workspace lock is held, so an upload of the same bytes that is
            # waiting for the lock writes a fresh copy; a failed commit moves it back.
            discard(root, workspace_id, digest)
            on_rollback(db, lambda: restore(root, workspace_id, digest))
        if root is not None:
            purge(root, config.upload_trash_seconds)
