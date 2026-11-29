"""Who may be alerted about which warning (TRD sections 5.3.5 and 5.6, D-09).

Pure functions that fail closed: every reason against an alert is returned, and an
alert is allowed only when there is none.

D-09: a Watch is preliminary until an explicit verification record says otherwise.
No contract defines that record yet and nothing produces one, so with the default
policy (no accepted criteria, no required consent version) nothing is eligible.
"""

from dataclasses import dataclass
from datetime import datetime

from backend.pipeline import readtime

VERIFIED = "verified"
SEVERITIES = (1, 2, 3)


@dataclass(frozen=True)
class Candidate:
    """One issued warning with the facts needed to judge it at send time."""

    warning_id: int
    area_id: str
    warning: dict  # an issued_warnings row
    outlook: dict  # the issued_outlooks row of the same publication and station
    station_last_measured_at: str | None  # live value, not the issued input
    publication_kind: str
    publication_is_current: bool
    publication_is_newest_normal: bool
    created_in_this_run: bool  # or recovered in this run (TRD 4 step 10)


@dataclass(frozen=True)
class Subscriber:
    user_id: str
    saved_area_ids: frozenset = frozenset()
    whatsapp_opt_in: bool = False
    consent_version: str | None = None
    consent_at: datetime | None = None
    deletion_requested_at: datetime | None = None
    phone_verified: bool = False


@dataclass(frozen=True)
class Verification:
    """Proposed shape of a Watch verification record. It doesn't exist yet."""

    verification_id: str
    warning_id: int
    station_id: str
    measured_at: str
    outcome: str
    criteria_version: str
    verified_by: str
    verified_at: datetime


@dataclass(frozen=True)
class Policy:
    required_consent_version: str | None = None
    accepted_criteria: frozenset = frozenset()


def _aware(value) -> bool:
    return isinstance(value, datetime) and value.utcoffset() is not None


def verification_reasons(candidate: Candidate, record: Verification | None, policy: Policy,
                         now: datetime) -> list[str]:
    if not isinstance(record, Verification):
        return ["preliminary_unverified"]
    warning, reasons = candidate.warning, []
    if record.outcome != VERIFIED:
        reasons.append("verification_not_passed")
    if (record.warning_id != candidate.warning_id
            or record.station_id != warning.get("station_id")
            or record.measured_at != warning.get("measured_at")):
        reasons.append("verification_for_other_inputs")
    if record.criteria_version not in policy.accepted_criteria:
        reasons.append("verification_criteria_not_accepted")
    if not (record.verification_id and record.verified_by) \
            or not _aware(record.verified_at) or record.verified_at > now:
        reasons.append("verification_incomplete")
    return reasons


def warning_reasons(candidate: Candidate, record: Verification | None, policy: Policy,
                    now: datetime, retry: bool = False) -> list[str]:
    """Reasons the warning itself can't be alerted. ``retry`` waives only "this run"."""
    if not _aware(now):
        raise ValueError("now needs a time zone")
    warning, reasons = candidate.warning, []
    if candidate.publication_kind != "normal":
        reasons.append("publication_not_normal")
    if not (candidate.publication_is_current and candidate.publication_is_newest_normal):
        reasons.append("publication_rolled_back_or_superseded")
    if not retry and candidate.created_in_this_run is not True:
        reasons.append("publication_not_created_in_this_run")
    if warning.get("status") != "watch":
        reasons.append("not_watch")
    elif warning.get("severity_band") not in SEVERITIES \
            or warning.get("trigger") not in ("observed", "forecast", "both"):
        reasons.append("watch_incomplete")
    if warning.get("is_new_watch") is not True:
        reasons.append("not_new_watch")
    outlook = candidate.outlook
    try:
        read = readtime.effective(warning, outlook, candidate.station_last_measured_at, now,
                                  not candidate.publication_is_newest_normal)
        if read["station_stale"]:
            reasons.append("station_stale")
        if read["input_stale"]:
            reasons.append("input_stale")
        if warning.get("trigger") in ("forecast", "both") and not read["outlook_active"]:
            reasons.append("outlook_not_active")
        measured = warning.get("measured_at")
        if measured and datetime.fromisoformat(measured) > now:
            reasons.append("input_in_future")
    except (KeyError, TypeError, ValueError):
        reasons.append("warning_unreadable")
    return reasons + verification_reasons(candidate, record, policy, now)


def subscriber_reasons(candidate: Candidate, person: Subscriber | None, policy: Policy,
                       now: datetime) -> list[str]:
    if person is None:
        return ["no_account"]
    reasons = []
    if candidate.area_id not in person.saved_area_ids:
        reasons.append("area_not_saved")
    if person.whatsapp_opt_in is not True:
        reasons.append("not_opted_in")
    if policy.required_consent_version is None \
            or person.consent_version != policy.required_consent_version:
        reasons.append("consent_not_current")
    if not _aware(person.consent_at) or person.consent_at > now:
        reasons.append("consent_time_invalid")
    if person.deletion_requested_at is not None:
        reasons.append("deletion_requested")
    if person.phone_verified is not True:
        reasons.append("phone_not_verified")
    return reasons


def reasons(candidate: Candidate, person: Subscriber | None, record: Verification | None,
            policy: Policy, now: datetime, retry: bool = False) -> list[str]:
    return (warning_reasons(candidate, record, policy, now, retry)
            + subscriber_reasons(candidate, person, policy, now))
