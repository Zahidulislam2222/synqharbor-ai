"""Opaque sessions, synchronizer CSRF and bounded request bodies."""
import asyncio
import hashlib
import hmac
import re
import secrets
import time
from collections.abc import Awaitable, Callable
from http.cookies import CookieError, SimpleCookie

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


def token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def csrf_token(secret: str, session: str) -> str:
    return hmac.new(secret.encode(), session.encode(), hashlib.sha256).hexdigest()


def upload_admission(cookie_name: str, secret: str, origin: str) -> Callable[[Scope], str | None]:
    """First, cheap gate for a large body: a session cookie, the exact Origin and that
    session's CSRF token (an HMAC, no database). Returns the session's token hash; the
    caller then confirms the session is signed in (see main.create_app)."""

    def admit(scope: Scope) -> str | None:
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        jar = SimpleCookie()
        try:
            jar.load(headers.get("cookie", ""))
        except CookieError:
            return None
        raw = jar[cookie_name].value if cookie_name in jar else ""
        if not raw or headers.get("origin") != origin:
            return None
        if not hmac.compare_digest(headers.get("x-csrf-token", ""), csrf_token(secret, raw)):
            return None
        return token_hash(raw)

    return admit


class BodyLimit:
    """Buffers each request body up to a limit. `large` names POST paths (a regular
    expression) that may carry up to `large_maximum` bytes. Such a body is buffered only
    for an admitted session (see upload_admission), one per session and at most
    `large_slots` at once, and must arrive within `deadline` seconds, so slow or
    anonymous senders cannot hold memory or the upload slots. `admit` returns a key per
    signed-in user (one upload at a time each) or None to refuse before buffering."""

    def __init__(self, app: ASGIApp, maximum: int, large: re.Pattern[str] | None = None,
                 large_maximum: int = 0, large_slots: int = 0,
                 admit: Callable[[Scope], Awaitable[str | None]] | None = None, deadline: float = 60.0) -> None:
        self.app, self.maximum = app, maximum
        self.large, self.large_maximum, self.large_slots = large, large_maximum, large_slots
        self.admit, self.deadline = admit, deadline
        self.large_active: set[str] = set()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        large = bool(self.large and scope.get("method") == "POST" and self.large.fullmatch(scope.get("path", "")))
        if not large:
            await self._buffered(scope, receive, send, self.maximum, None)
            return
        key = await self.admit(scope) if self.admit else "any"
        if key is None:
            await JSONResponse({"detail": {"code": "csrf_failed"}}, status_code=403)(scope, receive, send)
            return
        if key in self.large_active or len(self.large_active) >= self.large_slots:
            await JSONResponse({"detail": {"code": "upload_busy"}}, status_code=503)(scope, receive, send)
            return
        self.large_active.add(key)
        try:
            await self._buffered(scope, receive, send, self.large_maximum, time.monotonic() + self.deadline)
        finally:
            self.large_active.discard(key)

    async def _buffered(self, scope: Scope, receive: Receive, send: Send, maximum: int,
                        deadline: float | None) -> None:
        data = bytearray()
        while True:
            if deadline is None:
                event = await receive()
            else:
                try:
                    event = await asyncio.wait_for(receive(), max(0.0, deadline - time.monotonic()))
                except TimeoutError:
                    await JSONResponse({"detail": {"code": "upload_timeout"}}, status_code=408)(scope, receive, send)
                    return
            if event["type"] == "http.disconnect":
                return
            data.extend(event.get("body", b""))
            if len(data) > maximum:
                await JSONResponse({"detail": {"code": "body_limit"}}, status_code=413)(scope, receive, send)
                return
            if not event.get("more_body", False):
                break
        replayed = False

        async def replay() -> Message:
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": bytes(data), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
