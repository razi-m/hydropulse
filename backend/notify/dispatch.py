"""The alert step of one run, against the in-memory ledger and a fake provider.

Order: time out old pending rows; then for each warning and account, check
eligibility with freshly read facts, record ``pending``, send, record the outcome.
A crash between the send and the record leaves ``pending``, which later becomes
``unknown``: the message is never sent twice. The summary holds counts only.

The caller must hold the pipeline lock: one alert step at a time.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from . import eligibility, ledger as states, message
from .provider import ACCEPTED, REJECTED, Provider


@dataclass(frozen=True)
class Sources:
    """Reads made at send time, so a withdrawal or rollback just before counts."""

    candidate: Callable  # warning_id -> Candidate | None
    subscriber: Callable  # user_id -> Subscriber | None
    verification: Callable  # warning_id -> Verification | None
    destination: Callable  # user_id -> masked synthetic destination | None
    area_name: Callable  # area_id -> str


def run(warning_ids: list, user_ids: list, sources: Sources, book: states.Ledger,
        provider: Provider, policy: eligibility.Policy, clock: Callable[[], datetime],
        run_id: int, dry_run: bool = False, app_url: str | None = None) -> dict:
    """``warning_ids`` are this run's warnings and any with a failed delivery to retry."""
    summary, skipped = Counter(), Counter()
    if not dry_run:
        summary["timed_out"] = len(book.sweep(clock()))
    for warning_id in warning_ids:
        for user_id in user_ids:
            now = clock()
            candidate = sources.candidate(warning_id)
            person = sources.subscriber(user_id)
            if candidate is None or person is None \
                    or candidate.area_id not in person.saved_area_ids:
                continue
            row = book.find(user_id, warning_id)
            retry = row is not None
            if retry and not (book.retryable(row) and row.run_id != run_id):
                skipped["already_recorded"] += 1
                continue
            record = sources.verification(warning_id)
            against = eligibility.reasons(candidate, person, record, policy, now, retry)
            if against:
                skipped.update(against)
                continue
            if dry_run:
                summary["would_retry" if retry else "would_send"] += 1
                continue
            body = message.render(candidate, sources.area_name(candidate.area_id), app_url)
            destination = sources.destination(user_id)
            if retry:
                row = book.retry(row.id, now, run_id)
            else:
                row = book.insert_pending(user_id, warning_id, now, run_id,
                                          person.consent_version, record.verification_id)
                if row is None:
                    skipped["already_recorded"] += 1
                    continue
            if destination is None:
                book.mark_failed(row.id, "no_destination", clock())
                summary[states.FAILED] += 1
                continue
            try:
                result = provider.send(destination, body)
            except Exception:  # the outcome can't be known: never resend
                book.mark_unknown(row.id, "send_outcome_unknown", clock())
                summary[states.UNKNOWN] += 1
                continue
            if result.kind == ACCEPTED and result.message_id:
                book.mark_sent(row.id, result.message_id, clock())
                summary[states.SENT] += 1
            elif result.kind == REJECTED and result.error_code:
                book.mark_failed(row.id, result.error_code, clock())
                summary[states.FAILED] += 1
            else:
                book.mark_unknown(row.id, "send_outcome_unknown", clock())
                summary[states.UNKNOWN] += 1
    return {"run_id": run_id, "dry_run": dry_run, **{k: v for k, v in summary.items() if v},
            "not_sent_reasons": dict(skipped)}
