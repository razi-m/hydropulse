"""The provider interface and the only implementation: an in-memory fake.

There is deliberately no real provider here. The fake accepts masked synthetic
destinations only, so a real phone number can't pass through it.
"""

import re
from dataclasses import dataclass
from typing import Protocol

ACCEPTED, REJECTED, AMBIGUOUS = "accepted", "rejected", "ambiguous"
MASKED = re.compile(r"\+91\*{6}\d{4}")


@dataclass(frozen=True)
class SendResult:
    """``rejected`` means definitely not accepted; anything uncertain is ``ambiguous``."""

    kind: str
    message_id: str | None = None
    error_code: str | None = None


class Provider(Protocol):
    def send(self, destination: str, body: str) -> SendResult: ...


class FakeProvider:
    """Plays a script of results or exceptions; then accepts everything."""

    def __init__(self, script=()):
        self.script = list(script)
        self.calls: list[tuple[str, str]] = []

    def send(self, destination: str, body: str) -> SendResult:
        if not MASKED.fullmatch(destination):
            raise ValueError("the fake provider takes masked synthetic destinations only")
        self.calls.append((destination, body))
        step = self.script.pop(0) if self.script else None
        if isinstance(step, BaseException):
            raise step
        return step or SendResult(ACCEPTED, f"fake-{len(self.calls)}")


def mask(phone: str) -> str:
    """``+91******1234`` (TRD section 10). Anything unexpected is fully hidden."""
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 12 and digits.startswith("91"):
        return "+91******" + digits[-4:]
    return "<hidden>"
