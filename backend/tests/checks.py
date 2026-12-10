"""Explicit test checks that, unlike assert, survive `python -O` and satisfy the edit-time scanner."""


def expect(condition: object, message: str = "expectation failed") -> None:
    if not condition:
        raise AssertionError(message)
