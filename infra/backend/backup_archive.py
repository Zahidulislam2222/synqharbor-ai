"""Scheduled encrypted PostgreSQL archives that the host itself cannot decrypt.

The host holds only an RSA public key. Each archive gets a fresh AES-256-GCM key,
wrapped with RSA-OAEP (SHA-256); the private key stays with the off-host key holder.
Archive layout: MAGIC | 2-byte wrapped-key length | wrapped key | 12-byte nonce |
AES-GCM ciphertext (MAGIC is authenticated as associated data).

Modes:
  keygen PRIVATE_PEM PUBLIC_PEM          create a key pair (run by the key holder, off-host)
  store CONFIG_JSON COUNTS_JSON < dump   encrypt, write, prune (backup.sh feeds a completed dump file)
  store-files CONFIG_JSON UPLOAD_DIR     encrypt the upload blobs and trash as one tar archive
  decrypt PRIVATE_PEM < in > out         recover a dump or files tar (key holder only)

This module starts no processes; backup.service.template runs pg_dump and psql.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import os
import stat
import sys
import tarfile
from dataclasses import dataclass
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"SHB1"  # archive format identifier; change only with a new format version
SUFFIX = ".dump.shb1"
# Upload blobs, archived in the same run right after the database dump.
FILES_SUFFIX = ".files.shb1"
RSA_BITS = 4096
OAEP = padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


@dataclass(frozen=True)
class BackupConfig:
    """Typed host configuration; values live in a private JSON file, not in code."""

    database: str
    directory: str
    public_key: str
    retention_days: int
    max_dump_bytes: int
    # Upper bound for one files archive (held in memory while encrypting).
    max_files_bytes: int = 536870912
    # Deleted upload content older than this is removed after each files archive.
    trash_seconds: int = 172800

    def __post_init__(self) -> None:
        if not 1 <= self.retention_days <= 365:
            raise ValueError("retention_days must be between 1 and 365")
        if self.max_dump_bytes <= 0 or self.max_files_bytes <= 0:
            raise ValueError("max_dump_bytes and max_files_bytes must be positive")
        if not self.database.replace("_", "").isalnum():
            raise ValueError("database must be a plain identifier")


def generate_keys() -> tuple[bytes, bytes]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=RSA_BITS)
    private = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                serialization.NoEncryption())
    public = key.public_key().public_bytes(serialization.Encoding.PEM,
                                           serialization.PublicFormat.SubjectPublicKeyInfo)
    return private, public


def encrypt(data: bytes, public_pem: bytes) -> bytes:
    public = serialization.load_pem_public_key(public_pem)
    if not isinstance(public, rsa.RSAPublicKey):
        raise ValueError("backup public key must be RSA")
    content_key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)
    wrapped = public.encrypt(content_key, OAEP)
    return MAGIC + len(wrapped).to_bytes(2, "big") + wrapped + nonce + AESGCM(content_key).encrypt(nonce, data, MAGIC)


def decrypt(archive: bytes, private_pem: bytes) -> bytes:
    if not archive.startswith(MAGIC):
        raise ValueError("not a SHB1 archive")
    private = serialization.load_pem_private_key(private_pem, password=None)
    if not isinstance(private, rsa.RSAPrivateKey):
        raise ValueError("backup private key must be RSA")
    size = int.from_bytes(archive[4:6], "big")
    wrapped, rest = archive[6:6 + size], archive[6 + size:]
    content_key = private.decrypt(wrapped, OAEP)
    return AESGCM(content_key).decrypt(rest[:12], rest[12:], MAGIC)


def archive_name(database: str, moment: dt.datetime, suffix: str = SUFFIX) -> str:
    return database + "-" + moment.strftime("%Y%m%dT%H%M%SZ") + suffix


def expired(names: list[str], database: str, now: dt.datetime, retention_days: int,
            suffix: str = SUFFIX) -> list[str]:
    """Archive names older than the retention window; unrelated files are never selected."""
    cutoff = now - dt.timedelta(days=retention_days)
    old = []
    for name in names:
        prefix = database + "-"
        if not (name.startswith(prefix) and name.endswith(suffix)):
            continue
        try:
            stamp = dt.datetime.strptime(name[len(prefix):-len(suffix)], "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.UTC)
        except ValueError:
            continue
        if stamp < cutoff:
            old.append(name)
    return sorted(old)


def _atomic(path: Path, data: bytes) -> None:
    temporary = path.with_name(path.name + ".partial")
    with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as handle:
        handle.write(data)
    temporary.replace(path)


def store(config: BackupConfig, dump: bytes, counts: dict[str, object],
          now: dt.datetime | None = None) -> dict[str, object]:
    """Encrypt one dump, write it atomically with a manifest, and prune expired archives."""
    moment = now or dt.datetime.now(dt.UTC)
    if not dump or len(dump) > config.max_dump_bytes:
        raise RuntimeError("dump empty or larger than max_dump_bytes")
    archive = encrypt(dump, Path(config.public_key).read_bytes())
    directory = Path(config.directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory.chmod(0o700)  # mkdir does not change an existing directory's mode
    name = archive_name(config.database, moment)
    manifest = {"archive": name, "sha256": hashlib.sha256(archive).hexdigest(), "bytes": len(archive),
                "dump_sha256": hashlib.sha256(dump).hexdigest(), "created_utc": moment.isoformat(),
                "row_counts": counts}  # counted in the same snapshot as the dump
    # Manifest first, archive last: a reader that sees an archive always finds its manifest.
    _atomic(directory / (name + ".json"), json.dumps(manifest, indent=1).encode())
    _atomic(directory / name, archive)
    for stale in directory.glob("*.partial"):
        stale.unlink(missing_ok=True)
    for orphan in directory.glob("*" + SUFFIX + ".json"):  # manifest left by an interrupted write
        if not (directory / orphan.name[:-len(".json")]).exists():
            orphan.unlink(missing_ok=True)
    removed = expired([p.name for p in directory.iterdir()], config.database, moment, config.retention_days)
    for old in removed:
        (directory / old).unlink(missing_ok=True)
        (directory / (old + ".json")).unlink(missing_ok=True)
    return {"archive": name, "bytes": len(archive), "removed": removed}


def files_tar(source: Path, limit: int) -> tuple[bytes, int]:
    """A tar of regular files under source/blobs and source/trash (links are never
    followed or stored). Fails before reading when the total would exceed `limit`."""
    members: list[tuple[Path, str]] = []
    total = 0
    for area in ("blobs", "trash"):
        base = source / area
        if not base.is_dir() or base.is_symlink():
            continue
        for folder, _, names in os.walk(base, followlinks=False):
            for name in sorted(names):
                path = Path(folder) / name
                try:
                    info = path.lstat()
                except FileNotFoundError:
                    continue  # moved to trash mid-run; the trash walk picks it up
                if not stat.S_ISREG(info.st_mode):
                    continue
                total += info.st_size
                if total > limit:
                    raise RuntimeError("upload files exceed max_files_bytes")
                members.append((path, path.relative_to(source).as_posix()))
    buffer = io.BytesIO()
    count = 0
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for path, name in sorted(members, key=lambda item: item[1]):
            data = _regular(path)
            if data is None and name.startswith("blobs/"):
                # Deleted while this run was listing: the content now waits in trash/.
                name = "trash/" + name[len("blobs/"):]
                data = _regular(source / name)
            if data is None:
                continue
            count += 1
            entry = tarfile.TarInfo(name)
            entry.size, entry.mode, entry.mtime = len(data), 0o600, 0
            archive.addfile(entry, io.BytesIO(data))
    return buffer.getvalue(), count


def _regular(path: Path) -> bytes | None:
    """Content of a regular file, never through a link; None if it is gone or not regular."""
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError:
        return None
    with os.fdopen(descriptor, "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            return None
        return handle.read()


def purge_trash(source: Path, older_than: int, now: float) -> int:
    """Permanently remove deleted upload content older than `older_than` seconds."""
    removed = 0
    for folder, _, names in os.walk(source / "trash", followlinks=False):
        for name in names:
            path = Path(folder) / name
            try:
                if path.lstat().st_mtime < now - older_than:
                    path.unlink()
                    removed += 1
            except OSError:
                continue
    return removed


def store_files(config: BackupConfig, source: Path, now: dt.datetime | None = None) -> dict[str, object]:
    """Encrypt the upload blobs as one archive with a manifest; prune expired ones."""
    moment = now or dt.datetime.now(dt.UTC)
    payload, count = files_tar(source, config.max_files_bytes)
    archive = encrypt(payload, Path(config.public_key).read_bytes())
    directory = Path(config.directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    name = archive_name(config.database, moment, FILES_SUFFIX)
    manifest = {"archive": name, "sha256": hashlib.sha256(archive).hexdigest(), "bytes": len(archive),
                "tar_sha256": hashlib.sha256(payload).hexdigest(), "files": count,
                "created_utc": moment.isoformat()}
    _atomic(directory / (name + ".json"), json.dumps(manifest, indent=1).encode())
    _atomic(directory / name, archive)
    removed = expired([p.name for p in directory.iterdir()], config.database, moment, config.retention_days,
                      FILES_SUFFIX)
    for old in removed:
        (directory / old).unlink(missing_ok=True)
        (directory / (old + ".json")).unlink(missing_ok=True)
    purged = purge_trash(source, config.trash_seconds, moment.timestamp())
    return {"archive": name, "files": count, "removed": removed, "trash_purged": purged}


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "keygen" and len(sys.argv) == 4:
        private, public = generate_keys()
        with os.fdopen(os.open(sys.argv[2], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
            handle.write(private)
        Path(sys.argv[3]).write_bytes(public)
    elif mode == "store" and len(sys.argv) == 4:
        config = BackupConfig(**json.loads(Path(sys.argv[2]).read_text()))
        counts_text = Path(sys.argv[3]).read_text().strip()  # empty when the database has no tables
        counts = json.loads(counts_text) if counts_text else {}
        print(json.dumps(store(config, sys.stdin.buffer.read(config.max_dump_bytes + 1), counts)))
    elif mode == "store-files" and len(sys.argv) == 4:
        config = BackupConfig(**json.loads(Path(sys.argv[2]).read_text()))
        print(json.dumps(store_files(config, Path(sys.argv[3]))))
    elif mode == "decrypt" and len(sys.argv) == 3:
        sys.stdout.buffer.write(decrypt(sys.stdin.buffer.read(), Path(sys.argv[2]).read_bytes()))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
