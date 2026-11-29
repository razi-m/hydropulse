"""Delivery states of TRD section 5.6, with an in-memory stand-in for the table.

    (none) -> pending -> sent | failed | unknown
    failed -> pending      only for a retryable code, at most two retries

``sent`` and ``unknown`` are final. Repeating the transition that already happened
changes nothing. The uniqueness rule is one row per (user, warning, channel).
"""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta

PENDING, SENT, FAILED, UNKNOWN = "pending", "sent", "failed", "unknown"
CHANNEL = "whatsapp"
PENDING_TIMEOUT = timedelta(minutes=30)
MAX_ATTEMPTS = 3  # the first send and two retries
TRANSITIONS = frozenset({(None, PENDING), (PENDING, SENT), (PENDING, FAILED),
                         (PENDING, UNKNOWN), (FAILED, PENDING)})
# Proposed closed list. A code is retryable only if the provider definitely did not
# accept the message and a later attempt could succeed.
RETRYABLE_CODES = frozenset({"provider_unavailable_not_accepted", "rate_limited"})
PERMANENT_CODES = frozenset({"invalid_destination", "recipient_not_joined",
                             "rejected_by_provider", "no_destination"})
GRANTED_COLUMNS = ("id", "user_id", "warning_id", "channel", "status", "updated_at")


class IllegalTransition(ValueError):
    """The state machine doesn't allow this change."""


@dataclass(frozen=True)
class Delivery:
    id: int
    user_id: str
    warning_id: int
    channel: str
    status: str
    attempts: int
    created_at: datetime
    updated_at: datetime
    run_id: int
    consent_version: str
    verification_id: str
    provider_message_id: str | None = None  # private
    error_code: str | None = None  # private


class Ledger:
    def __init__(self):
        self.rows: dict[int, Delivery] = {}
        self.events: list[dict] = []  # append-only; no phone number or message text
        self._keys: dict[tuple, int] = {}
        self._next = 1

    def find(self, user_id: str, warning_id: int, channel: str = CHANNEL) -> Delivery | None:
        identifier = self._keys.get((user_id, warning_id, channel))
        return None if identifier is None else self.rows[identifier]

    def _audit(self, row: Delivery, before: str | None, reason: str) -> None:
        self.events.append({"delivery_id": row.id, "from_status": before,
                            "to_status": row.status, "attempts": row.attempts,
                            "reason_code": reason, "run_id": row.run_id,
                            "at": row.updated_at})

    def insert_pending(self, user_id: str, warning_id: int, now: datetime, run_id: int,
                       consent_version: str, verification_id: str) -> Delivery | None:
        """The new row, or None if one exists: the caller must then not send."""
        if self.find(user_id, warning_id) is not None:
            return None
        row = Delivery(self._next, user_id, warning_id, CHANNEL, PENDING, 1, now, now,
                       run_id, consent_version, verification_id)
        self._next += 1
        self.rows[row.id] = row
        self._keys[(user_id, warning_id, CHANNEL)] = row.id
        self._audit(row, None, "send_started")
        return row

    def _move(self, identifier: int, status: str, now: datetime, reason: str,
              **changes) -> Delivery:
        row = self.rows[identifier]
        if (row.status, status) not in TRANSITIONS:
            raise IllegalTransition(f"{row.status} -> {status}")
        moved = replace(row, status=status, updated_at=now, **changes)
        self.rows[identifier] = moved
        self._audit(moved, row.status, reason)
        return moved

    def mark_sent(self, identifier: int, message_id: str, now: datetime) -> Delivery:
        """The provider accepted the message. That isn't proof it reached the phone."""
        if not message_id:
            raise IllegalTransition("sent needs a provider message id")
        row = self.rows[identifier]
        if row.status == SENT and row.provider_message_id == message_id:
            return row
        return self._move(identifier, SENT, now, "provider_accepted",
                          provider_message_id=message_id, error_code=None)

    def mark_failed(self, identifier: int, code: str, now: datetime) -> Delivery:
        """A definite non-delivery. An unlisted code is stored and never retried."""
        if not code:
            raise IllegalTransition("failed needs an error code")
        row = self.rows[identifier]
        if row.status == FAILED and row.error_code == code:
            return row
        return self._move(identifier, FAILED, now, code, error_code=code)

    def mark_unknown(self, identifier: int, reason: str, now: datetime) -> Delivery:
        row = self.rows[identifier]
        if row.status == UNKNOWN:
            return row
        return self._move(identifier, UNKNOWN, now, reason, error_code=reason)

    @staticmethod
    def retryable(row: Delivery) -> bool:
        return (row.status == FAILED and row.error_code in RETRYABLE_CODES
                and row.attempts < MAX_ATTEMPTS)

    def retry(self, identifier: int, now: datetime, run_id: int) -> Delivery:
        row = self.rows[identifier]
        if not self.retryable(row) or row.run_id == run_id:
            raise IllegalTransition("this delivery can't be retried in this run")
        return self._move(identifier, PENDING, now, "retry_started",
                          attempts=row.attempts + 1, run_id=run_id, error_code=None)

    def sweep(self, now: datetime) -> list[int]:
        """Pending rows older than 30 minutes become unknown and are never resent."""
        old = [r.id for r in self.rows.values()
               if r.status == PENDING and now - r.updated_at > PENDING_TIMEOUT]
        for identifier in old:
            self.mark_unknown(identifier, "pending_timed_out", now)
        return old

    def own_status(self, user_id: str) -> list[dict]:
        """What the owner may read: the granted columns of their own rows."""
        return [{k: getattr(r, k) for k in GRANTED_COLUMNS}
                for r in self.rows.values() if r.user_id == user_id]

    def delete_user(self, user_id: str) -> int:
        """Cascade of an account deletion: rows and their audit events."""
        gone = {r.id for r in self.rows.values() if r.user_id == user_id}
        for identifier in gone:
            row = self.rows.pop(identifier)
            del self._keys[(row.user_id, row.warning_id, row.channel)]
        self.events = [e for e in self.events if e["delivery_id"] not in gone]
        return len(gone)
