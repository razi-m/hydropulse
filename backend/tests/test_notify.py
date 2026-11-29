"""Alert eligibility, delivery states and the alert step. Synthetic data, fake provider."""

import ast
import copy
import json
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from backend.notify import dispatch, eligibility, ledger, message, requirements
from backend.notify.eligibility import Candidate, Policy, Subscriber, Verification
from backend.notify.provider import AMBIGUOUS, REJECTED, FakeProvider, SendResult, mask
from backend.pipeline import payload

BACKEND = Path(__file__).resolve().parents[1]
VECTORS = json.loads((BACKEND / "config" / "ct09_vectors.proposal-1.json")
                     .read_text(encoding="utf-8"))
BASE = VECTORS["eligibility"]["base"]
NOW = datetime.fromisoformat(BASE["now"])
USER = BASE["subscriber"]["user_id"]
DESTINATION = "+91******0001"


def when(text):
    return None if text is None else datetime.fromisoformat(text)


def build(changes=None):
    data = copy.deepcopy(BASE)
    for path, value in (changes or {}).items():
        *parents, last = path.split(".")
        target = data
        for key in parents:
            target = target[key]
        target[last] = value
    policy = Policy(data["policy"].get("required_consent_version"),
                    frozenset(data["policy"].get("accepted_criteria", ())))
    person = data["subscriber"]
    person = Subscriber(**{**person, "saved_area_ids": frozenset(person["saved_area_ids"]),
                           "consent_at": when(person["consent_at"]),
                           "deletion_requested_at": when(person["deletion_requested_at"])})
    record = data["verification"]
    if record:
        record = Verification(**{**record, "verified_at": when(record["verified_at"])})
    return Candidate(**data["candidate"]), person, record, policy, when(data["now"])


@pytest.mark.parametrize("case", VECTORS["eligibility"]["cases"], ids=lambda c: c["name"])
def test_eligibility_vectors(case):
    assert eligibility.reasons(*build(case.get("set"))) == case["expect"]


@pytest.mark.parametrize("record", [None, True, "verified", {"outcome": "verified"}])
def test_nothing_but_a_verification_record_verifies(record):
    candidate, person, _, policy, now = build()
    assert "preliminary_unverified" in eligibility.reasons(candidate, person, record, policy, now)


def test_default_policy_makes_a_real_shaped_preliminary_watch_ineligible():
    candidate, person, _, _, now = build()
    found = eligibility.reasons(candidate, person, None, Policy(), now)
    assert "preliminary_unverified" in found and "consent_not_current" in found


@pytest.mark.parametrize("change", [
    {"candidate.warning.is_new_watch": 1}, {"candidate.created_in_this_run": "yes"},
    {"subscriber.whatsapp_opt_in": "true"}, {"subscriber.phone_verified": 1},
    {"subscriber.consent_at": None}, {"candidate.station_last_measured_at": None},
    {"candidate.station_last_measured_at": "not a time"},
    {"candidate.warning.measured_at": "2026-11-29T18:00:00+05:30"}])
def test_odd_values_fail_closed(change):
    assert eligibility.reasons(*build(change))


def test_naive_clock_is_refused():
    candidate, person, record, policy, now = build()
    with pytest.raises(ValueError):
        eligibility.reasons(candidate, person, record, policy, now.replace(tzinfo=None))


@pytest.mark.parametrize("previous, band, expected", [
    (None, 1, True),
    ({"status": "no_unusual_decline", "severity_band": None}, 1, True),
    ({"status": "insufficient_data", "severity_band": None}, 2, True),
    ({"status": "watch", "severity_band": 1}, 2, True),
    ({"status": "watch", "severity_band": 2}, 2, False),
    ({"status": "watch", "severity_band": 3}, 2, False)])
def test_severity_changes_follow_the_publication_flag(previous, band, expected):
    flag = payload.is_new_watch({"status": "watch", "severity_band": band}, previous)
    assert flag is expected
    found = eligibility.reasons(*build({"candidate.warning.is_new_watch": flag,
                                        "candidate.warning.severity_band": band}))
    assert ("not_new_watch" in found) is (not expected)


def test_a_retry_waives_only_this_run():
    candidate, person, record, policy, now = build({"candidate.created_in_this_run": False})
    assert eligibility.reasons(candidate, person, record, policy, now, retry=True) == []
    rolled = replace(candidate, publication_is_current=False)
    assert eligibility.reasons(rolled, person, record, policy, now, retry=True)


# ------------------------------------------------------------------ states
def started(book=None):
    book = book or ledger.Ledger()
    return book, book.insert_pending(USER, 501, NOW, 1, "consent-test-1", "ver-test-1")


def test_vectors_match_the_code():
    spec = VECTORS["delivery"]
    assert {tuple(t) for t in spec["transitions"]} == ledger.TRANSITIONS
    assert set(spec["retryable_codes"]) == ledger.RETRYABLE_CODES
    assert set(spec["permanent_codes"]) == ledger.PERMANENT_CODES
    assert spec["max_attempts"] == ledger.MAX_ATTEMPTS
    assert timedelta(minutes=spec["pending_timeout_minutes"]) == ledger.PENDING_TIMEOUT
    assert tuple(spec["owner_columns"]) == ledger.GRANTED_COLUMNS
    fixtures = VECTORS["consumer_fixtures"]
    assert {r["status"] for r in fixtures["v_my_alert_status"]} == set(spec["statuses"])
    for row in fixtures["v_my_alert_status"]:
        assert not {"provider_message_id", "error_code", "attempts"} & row.keys()
    assert fixtures["private_account"]["phoneMasked"] == DESTINATION


def test_one_row_per_user_warning_and_channel():
    book, row = started()
    assert (row.status, row.attempts) == ("pending", 1)
    assert started(book)[1] is None and len(book.rows) == 1


def move(book, identifier, status):
    if status == "sent":
        return book.mark_sent(identifier, "m1", NOW)
    if status == "failed":
        return book.mark_failed(identifier, "rate_limited", NOW)
    return book.mark_unknown(identifier, "send_outcome_unknown", NOW)


@pytest.mark.parametrize("status", ["sent", "failed", "unknown"])
def test_repeating_a_transition_changes_nothing(status):
    book, row = started()
    first = move(book, row.id, status)
    events = len(book.events)
    assert move(book, row.id, status) == first and len(book.events) == events


@pytest.mark.parametrize("first", ["sent", "failed", "unknown"])
@pytest.mark.parametrize("second", ["sent", "failed", "unknown"])
def test_an_outcome_cannot_be_changed(first, second):
    if first == second:
        return
    book, row = started()
    move(book, row.id, first)
    with pytest.raises(ledger.IllegalTransition):
        move(book, row.id, second)


def test_conflicting_message_id_and_empty_values_are_refused():
    book, row = started()
    with pytest.raises(ledger.IllegalTransition):
        book.mark_sent(row.id, "", NOW)
    with pytest.raises(ledger.IllegalTransition):
        book.mark_failed(row.id, "", NOW)
    book.mark_sent(row.id, "m1", NOW)
    with pytest.raises(ledger.IllegalTransition):
        book.mark_sent(row.id, "m2", NOW)


def test_pending_times_out_only_after_thirty_minutes():
    book, row = started()
    assert book.sweep(NOW + timedelta(minutes=30)) == []
    assert book.sweep(NOW + timedelta(minutes=30, seconds=1)) == [row.id]
    assert book.rows[row.id].status == "unknown"
    with pytest.raises(ledger.IllegalTransition):
        book.retry(row.id, NOW, 2)


def test_at_most_two_retries_and_never_in_the_same_run():
    book, row = started()
    book.mark_failed(row.id, "rate_limited", NOW)
    with pytest.raises(ledger.IllegalTransition):
        book.retry(row.id, NOW, 1)
    for run_id, attempts in ((2, 2), (3, 3)):
        assert book.retry(row.id, NOW, run_id).attempts == attempts
        book.mark_failed(row.id, "rate_limited", NOW)
    with pytest.raises(ledger.IllegalTransition):
        book.retry(row.id, NOW, 4)


@pytest.mark.parametrize("code", sorted(ledger.PERMANENT_CODES) + ["something_new"])
def test_permanent_and_unlisted_codes_are_not_retried(code):
    book, row = started()
    book.mark_failed(row.id, code, NOW)
    assert not book.retryable(book.rows[row.id])


def test_owner_view_audit_and_deletion_cascade():
    book, row = started()
    book.mark_sent(row.id, "private-id", NOW)
    book.insert_pending("other", 501, NOW, 1, "consent-test-1", "ver-test-1")
    mine = book.own_status(USER)
    assert len(mine) == 1 and tuple(mine[0]) == ledger.GRANTED_COLUMNS
    assert [(e["from_status"], e["to_status"]) for e in book.events if e["delivery_id"] == row.id] \
        == [(None, "pending"), ("pending", "sent")]
    assert "+91" not in str(book.events)
    assert book.delete_user(USER) == 1
    assert book.own_status(USER) == [] and all(e["delivery_id"] != row.id for e in book.events)
    assert len(book.own_status("other")) == 1


# ------------------------------------------------------------------ the alert step
class Case:
    def __init__(self, script=()):
        self.candidate, self.person, self.record, self.policy, self.now = build()
        self.destination = DESTINATION
        self.book = ledger.Ledger()
        self.provider = FakeProvider(script)

    def run(self, run_id=1, **options):
        sources = dispatch.Sources(
            lambda w: self.candidate, lambda u: self.person, lambda w: self.record,
            lambda u: self.destination, lambda a: "Synthetic area")
        return dispatch.run([501], [USER], sources, self.book, self.provider, self.policy,
                            lambda: self.now, run_id, **options)

    def later(self, minutes=31):
        self.now += timedelta(minutes=minutes)
        self.candidate = replace(self.candidate, created_in_this_run=False)

    def status(self):
        return self.book.find(USER, 501).status


def test_sends_once_and_a_rerun_sends_nothing():
    case = Case()
    assert case.run()["sent"] == 1
    assert case.run(2)["not_sent_reasons"] == {"already_recorded": 1}
    assert len(case.provider.calls) == 1 and case.status() == "sent"


def test_preliminary_watch_sends_nothing():
    case = Case()
    case.record = None
    assert case.run()["not_sent_reasons"] == {"preliminary_unverified": 1}
    assert case.provider.calls == [] and case.book.rows == {}


def test_dry_run_writes_and_sends_nothing():
    case = Case()
    assert case.run(dry_run=True)["would_send"] == 1
    assert case.provider.calls == [] and case.book.rows == {} and case.book.events == []


@pytest.mark.parametrize("crash_after_acceptance", [False, True])
def test_a_crash_leaves_pending_then_unknown_and_never_a_duplicate(crash_after_acceptance,
                                                                    monkeypatch):
    case = Case() if crash_after_acceptance else Case([KeyboardInterrupt()])
    if crash_after_acceptance:
        def die(*args):
            raise KeyboardInterrupt
        monkeypatch.setattr(case.book, "mark_sent", die)
    with pytest.raises(KeyboardInterrupt):
        case.run()
    assert case.status() == "pending"
    case.later(minutes=5)
    assert "sent" not in case.run(2) and case.status() == "pending"
    case.later()
    assert case.run(3)["timed_out"] == 1 and case.status() == "unknown"
    assert len(case.provider.calls) == 1


@pytest.mark.parametrize("step", [TimeoutError("slow"), SendResult(AMBIGUOUS),
                                  SendResult("accepted"), SendResult(REJECTED)])
def test_uncertain_outcomes_are_unknown_and_not_retried(step):
    case = Case([step])
    assert case.run()["unknown"] == 1
    case.later()
    case.run(2)
    assert len(case.provider.calls) == 1 and case.status() == "unknown"


def test_definite_failure_is_retried_twice_in_later_runs():
    case = Case([SendResult(REJECTED, error_code="rate_limited")] * 5)
    for run_id in range(1, 6):
        case.run(run_id)
        case.later()
    assert len(case.provider.calls) == 3 and case.status() == "failed"


@pytest.mark.parametrize("withdraw", [
    {"whatsapp_opt_in": False}, {"deletion_requested_at": NOW},
    {"consent_version": "consent-test-0"}])
def test_no_retry_after_withdrawal(withdraw):
    case = Case([SendResult(REJECTED, error_code="rate_limited")])
    case.run()
    case.later()
    case.person = replace(case.person, **withdraw)
    case.run(2)
    assert len(case.provider.calls) == 1 and case.status() == "failed"


def test_no_retry_after_rollback_or_once_stale():
    for change in ("rollback", "stale"):
        case = Case([SendResult(REJECTED, error_code="rate_limited")])
        case.run()
        case.later()
        if change == "rollback":
            case.candidate = replace(case.candidate, publication_is_newest_normal=False)
        else:
            case.now += timedelta(days=8)
        case.run(2)
        assert len(case.provider.calls) == 1


def test_missing_destination_fails_without_a_provider_call():
    case = Case()
    case.destination = None
    assert case.run()["failed"] == 1 and case.provider.calls == []


def test_summary_and_message_hold_no_phone_or_identity():
    case = Case()
    summary = json.dumps(case.run())
    body = case.provider.calls[0][1]
    assert USER not in summary + body and "+91" not in summary + body
    assert "Synthetic area" in body and "2026-11-27" in body and "http" not in body


# ------------------------------------------------------------------ safety
@pytest.mark.parametrize("url, kept", [
    (None, False), ("http://example.org", False), ("https://localhost/x", False),
    ("https://127.0.0.1", False), ("https://192.168.1.4", False),
    ("https://a:b@example.org", False), ("https://app.example.org/x", True)])
def test_only_public_https_links(url, kept):
    assert (message.public_link(url) == url) is kept if url else message.public_link(url) is None


def test_fake_provider_refuses_anything_but_masked_numbers():
    with pytest.raises(ValueError):
        FakeProvider().send("+91" + "0" * 10, "x")
    assert mask("+91" + "0" * 6 + "0001") == DESTINATION and mask("12345") == "<hidden>"


def test_requirements_take_names_only():
    assert requirements.DELIVERY_IMPLEMENTED is False
    assert requirements.missing(["TWILIO_ACCOUNT_SID"]) == ["TWILIO_AUTH_TOKEN",
                                                            "TWILIO_WHATSAPP_FROM"]
    with pytest.raises(TypeError):
        requirements.missing({"TWILIO_AUTH_TOKEN": "value"})


def test_package_has_no_network_database_or_environment_access():
    banned = {"os", "socket", "ssl", "http", "urllib.request", "requests", "httpx", "twilio",
              "supabase", "psycopg", "dotenv", "subprocess", "smtplib"}
    for path in (BACKEND / "notify").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            for name in names:
                assert name not in banned and name.split(".")[0] not in banned - {"urllib.request"}, \
                    f"{path.name} imports {name}"
