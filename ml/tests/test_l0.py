"""L0 area borewell stress (unapproved proposal) and seasonal depth percentile vectors."""

import ast
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

from hydropulse_ml import l0
from hydropulse_ml import l0_assessment as a

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT))
from backend.pipeline.payload import season_depth_percentile  # noqa: E402

VECTORS = json.loads(
    (ROOT / "backend" / "config" / "l0_vectors.proposal-1.json").read_text(encoding="utf-8"))
INPUTS = ("effective_status", "severity_band", "season_depth_percentile", "exploitation_category")


def named(cases):
    return [pytest.param(case, id=case["name"]) for case in cases]


def test_vectors_are_labelled_unapproved():
    assert VECTORS["version"] == l0.PROPOSAL_VERSION
    assert "NOT APPROVED" in VECTORS["status"]


def test_vectors_reach_every_level():
    assert {c["expected"] for c in VECTORS["l0_cases"]} == {
        l0.HIGH, l0.ELEVATED, l0.NORMAL, l0.NOT_ASSESSABLE}


@pytest.mark.parametrize("case", named(VECTORS["l0_cases"]))
def test_level(case):
    assert l0.area_stress(*(case[k] for k in INPUTS)) == case["expected"]


@pytest.mark.parametrize("case", named(VECTORS["l0_invalid_inputs"]))
def test_invalid_input_is_rejected(case):
    with pytest.raises(ValueError):
        l0.area_stress(*(case[k] for k in INPUTS))


def test_not_a_number_percentile_is_rejected():
    with pytest.raises(ValueError):
        l0.area_stress("no_unusual_decline", None, float("nan"))


def test_publication_code_does_not_import_l0():
    found = []
    for path in (ROOT / "backend").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [f"{node.module}.{a.name}" for a in node.names]
            else:
                continue
            found += [f"{path.name}: {n}" for n in names
                      if any(part.startswith("l0") for part in n.split("."))]
    assert found == []


def percentile_params():
    params = []
    for case in VECTORS["season_depth_percentile_cases"]:
        marks = []
        if "known_divergence" in case:  # strict: fails once payload.py is fixed
            marks.append(pytest.mark.xfail(reason=case["known_divergence"], strict=True))
        params.append(pytest.param(case, id=case["name"], marks=marks))
    return params


@pytest.mark.parametrize("case", percentile_params())
def test_season_depth_percentile(case):
    points = pd.Series({pd.Timestamp(d): v for d, v in case["series"].items()}).sort_index()
    series = points.reindex(pd.date_range(points.index.min(), points.index.max(), freq="D"))
    assert season_depth_percentile(series, case["t0"]) == case["expected"]


# --- availability, facts and limitations (l0_assessment) ----------------------

def issued(**changes):
    record = {"status": "no_unusual_decline", "measurement_day": "2026-11-27",
              "severity_band": None, "severity_capped": False, "evidence_band": "high",
              "season_depth_percentile": 80.0, "latest_depth_m": 10.0}
    record.update(changes)
    return record


def watching():
    return issued(status="watch", severity_band=3, season_depth_percentile=100.0)


def test_assessable_station_gets_facts_but_no_level():
    result = a.assess("st_a", issued(), "2026-11-29", coord_status="plausible")
    assert result.availability == a.LEVEL_WITHHELD and result.level is None
    assert result.reasons == () and result.label == "Borewell stress near this station"
    assert result.facts["season_depth_percentile"] == 80.0
    assert result.facts["watch_verification"] is None
    assert {"near_station_only", "hard_rock", "coordinates_not_confirmed",
            "exploitation_not_evaluated"} <= set(result.limitations)
    assert set(result.limitations) <= set(a.LIMITATIONS)


def test_confirmed_coordinates_and_category_drop_their_limitations():
    result = a.assess("st_a", issued(), "2026-11-29", coord_status="confirmed",
                      exploitation=a.Exploitation("safe", "2025", "unit"))
    assert result.facts["exploitation"]["state"] == a.AVAILABLE
    assert not {"coordinates_not_confirmed",
                "exploitation_not_evaluated"} & set(result.limitations)


@pytest.mark.parametrize("value, reason", [
    (None, "no category for a verified unit"),
    (a.Exploitation(), "no category for a verified unit"),
    (a.Exploitation("critical", None, "unit"), "assessment year missing"),
    (a.Exploitation("critical", "2025", None), "assessment unit missing"),
])
def test_exploitation_is_explicitly_unavailable(value, reason):
    fact = a.exploitation_fact(value)
    assert fact["state"] == a.UNAVAILABLE and fact["reason"] == reason
    assert fact["category"] is None
    result = a.assess("st_a", issued(), "2026-11-29", exploitation=value)
    assert result.availability == a.LEVEL_WITHHELD
    assert a.proposed_level(result)["level"] == l0.NORMAL


def test_unknown_category_status_and_future_input_are_rejected():
    with pytest.raises(ValueError):
        a.exploitation_fact(a.Exploitation("Critical", "2025", "unit"))
    with pytest.raises(ValueError):
        a.assess("st_a", issued(status="stale"), "2026-11-29")
    with pytest.raises(ValueError):
        a.assess("st_a", issued(), "2026-11-26")


@pytest.mark.parametrize("record, read_day, last, reasons", [
    (None, "2026-11-29", None, (a.NO_ISSUED_WARNING,)),
    (issued(status="insufficient_data", measurement_day=None, season_depth_percentile=None),
     "2026-11-29", None, (a.NO_VALID_READING, a.ISSUED_INSUFFICIENT)),
    (issued(status="insufficient_data"), "2026-11-29", None, (a.ISSUED_INSUFFICIENT,)),
    (issued(), "2026-12-05", None, (a.STATION_STALE, a.ISSUED_INPUT_STALE)),
    (issued(), "2026-12-05", "2026-12-04", (a.ISSUED_INPUT_STALE,)),
    (issued(season_depth_percentile=None), "2026-11-29", None, (a.SEASON_HISTORY_SHORT,)),
])
def test_not_assessable_reasons(record, read_day, last, reasons):
    result = a.assess("st_a", record, read_day, last_measured_day=last)
    assert result.availability == a.NOT_ASSESSABLE and result.reasons == reasons
    assert result.level is None
    assert a.proposed_level(result)["level"] == l0.NOT_ASSESSABLE


def test_seven_days_old_is_still_current():
    assert a.assess("st_a", issued(), "2026-12-04").availability == a.LEVEL_WITHHELD


def test_watch_needs_verification_and_issued_record_is_untouched():
    record = watching()
    before = dict(record)
    result = a.assess("st_a", record, "2026-11-29")
    assert result.facts["watch_verification"] == "needs_verification"
    assert result.facts["issued_status"] == "watch" and result.facts["severity_band"] == 3
    assert "watch_needs_verification" in result.limitations
    assert record == before and result.level is None
    proposal = a.proposed_level(result)
    assert proposal["approved"] is False and proposal["level"] == l0.HIGH


def test_stale_watch_is_not_assessable_but_stays_a_watch():
    result = a.assess("st_a", watching(), "2026-12-10")
    assert result.availability == a.NOT_ASSESSABLE
    assert result.facts["issued_status"] == "watch"
    assert result.facts["effective_status"] == "insufficient_data"


@pytest.mark.parametrize("case", named(VECTORS["season_depth_percentile_cases"]))
def test_season_depth_matches_the_percentile_vectors(case):
    points = pd.Series({pd.Timestamp(d): v for d, v in case["series"].items()}).sort_index()
    series = points.reindex(pd.date_range(points.index.min(), points.index.max(), freq="D"))
    detail = a.season_depth(series, case["t0"])
    assert detail.percentile == case["expected"]
    assert (detail.reason is None) == (case["expected"] is not None)


def test_season_depth_reports_its_sample_and_ignores_later_days():
    days = pd.to_datetime(["2024-06-15", "2025-06-15", "2026-06-15", "2026-06-16"])
    series = pd.Series([8.0, 9.0, 9.001, 100.0], index=days).reindex(
        pd.date_range(days[0], days[-1], freq="D"))
    detail = a.season_depth(series, "2026-06-15")
    assert (detail.reference_n, detail.reference_years) == (2, 2)
    assert detail.percentile == 100.0 and detail.excess_over_deepest_m == 0.001
    assert a.season_depth(series, "2026-06-14").reason == a.NO_VALID_READING


def test_snapshot_diagnostic_counts_availability_and_proposed_levels():
    levels = pd.DataFrame({"station_id": "st_a", "median_depth_m": [8.0, 9.0, 10.0],
                           "day": pd.to_datetime(["2024-11-27", "2025-11-27", "2026-11-27"])})
    warning = {"station_id": "st_a", **watching()}
    summary = a.snapshot_diagnostic([warning], [{"id": "st_a"}], levels,
                                    "2026-11-29")["summary"]
    assert summary["availability"] == {a.LEVEL_WITHHELD: 1}
    assert summary["proposed_high_from_needs_verification_watch"] == 1
    assert summary["stored_percentile_mismatches"] == []
