"""Shared non-sensitive operational error contract."""
import re


class AgentFailure(Exception):
    """Only a fixed application error code may be persisted or returned."""


class CandidateError(AgentFailure):
    """Candidate code raised inside the sandbox: a failed protected case the builder may correct.
    Only a bounded exception type name is kept; it is fed back to the builder, never to the reviewer."""

    def __init__(self, kind: object) -> None:
        super().__init__("protected_tests_failed")
        self.kind = kind if isinstance(kind, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", kind) else "Exception"
