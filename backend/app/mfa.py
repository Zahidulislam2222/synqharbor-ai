"""Time-based one-time passwords (RFC 6238) and at-rest protection of their secrets.

TOTP uses only the standard library. Secrets are encrypted with Fernet under a key
derived by HKDF from the session secret with a dedicated label, so rotating the
session secret requires re-encrypting enrolled secrets (see docs/security.md).
Recovery codes are high-entropy random values stored only as SHA-256 hashes.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
from urllib.parse import quote

import segno
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

# Protocol constants fixed by RFC 6238 and authenticator-app interoperability.
STEP_SECONDS = 30
DIGITS = 6
SECRET_BYTES = 20
KEY_LABEL = b"synqharbor-mfa-secret-v1"
RECOVERY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
RECOVERY_LENGTH = 12


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(SECRET_BYTES)).decode().rstrip("=")


def _code(secret: str, step: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10 ** DIGITS).zfill(DIGITS)


def code_at(secret: str, timestamp: int) -> str:
    return _code(secret, timestamp // STEP_SECONDS)


def verify(secret: str, code: str, timestamp: int, window: int, last_step: int | None) -> int | None:
    """Return the matched step, or None. Steps at or before last_step are replays."""
    candidate = code.strip().replace(" ", "")
    # isdigit() alone accepts non-ASCII digits, which compare_digest rejects with TypeError.
    if len(candidate) != DIGITS or not (candidate.isascii() and candidate.isdigit()):
        return None
    current = timestamp // STEP_SECONDS
    for step in range(current - window, current + window + 1):
        if last_step is not None and step <= last_step:
            continue
        if hmac.compare_digest(_code(secret, step), candidate):
            return step
    return None


def setup_uri(secret: str, issuer: str, account: str) -> str:
    label = quote(issuer + ":" + account, safe="")
    return ("otpauth://totp/" + label + "?secret=" + secret + "&issuer=" + quote(issuer, safe="")
            + "&algorithm=SHA1&digits=" + str(DIGITS) + "&period=" + str(STEP_SECONDS))


def qr_modules(uri: str) -> list[str]:
    """QR code for the setup URI as rows of '1' (dark) and '0' (light), without the quiet zone.

    Returned as data, not markup, so the browser draws it without injecting server HTML.
    """
    code = segno.make(uri, error="m", micro=False)
    return ["".join("1" if cell else "0" for cell in row) for row in code.matrix]


class SecretBox:
    """Authenticated encryption for stored TOTP secrets."""

    def __init__(self, session_secret: str) -> None:
        key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=KEY_LABEL).derive(
            session_secret.encode())
        self._fernet = Fernet(base64.urlsafe_b64encode(key))

    def seal(self, secret: str) -> str:
        return self._fernet.encrypt(secret.encode()).decode()

    def open(self, sealed: str) -> str:
        try:
            return self._fernet.decrypt(sealed.encode()).decode()
        except InvalidToken as error:
            raise ValueError("Stored MFA secret cannot be decrypted") from error


def recovery_codes(count: int) -> list[str]:
    return ["".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(RECOVERY_LENGTH)) for _ in range(count)]


def normalize_recovery(code: str) -> str:
    return code.strip().upper().replace("-", "").replace(" ", "")
