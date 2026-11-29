"""CT-06 producer vectors (T-BW). Fixtures only; no dataset, network or database."""

import copy
import json
from pathlib import Path

import pytest

from hydropulse_ml import borewell as bw

VECTORS = json.loads((Path(__file__).resolve().parents[2] / "backend" / "config"
                      / "borewell_vectors.proposal-1.json").read_text(encoding="utf-8"))
BASE = VECTORS["base_request"]


def named(cases):
    return pytest.mark.parametrize("case", cases, ids=[c["name"] for c in cases])


def build(case: dict) -> dict:
    request = copy.deepcopy(BASE)
    request.update(copy.deepcopy(case.get("request", {})))
    request["draft"].update(case.get("draft", {}))
    return request


def pick(result, path: str):
    for key in path.split("."):
        result = result[key]
    return result


def keys(value) -> set:
    return set(value) if isinstance(value, dict) else set()


def test_constants_match_the_vectors():
    for name, value in VECTORS["constants"].items():
        assert getattr(bw, name.upper()) == value, name
    assert list(bw.UNAPPROVED_FLAGS) == VECTORS["unapproved_flags"]
    assert VECTORS["version"] == bw.CONTRACT


def test_golden_full_output():
    assert bw.evaluate(build({})) == VECTORS["golden"]["expected"]


@named(VECTORS["cases"])
def test_case(case):
    flags = tuple(case.get("unapproved", ()))
    request = build(case)
    before = copy.deepcopy(request)
    result = bw.evaluate(request, flags)
    for path, expected in case["expect"].items():
        assert pick(result, path) == expected, path
    assert request == before, "the evaluator must not change its input"
    assert result == bw.evaluate(request, flags)
    json.dumps(result, allow_nan=False)
    # Fixed output shape, and invariants that hold in every case.
    golden = VECTORS["golden"]["expected"]
    assert set(result) == set(golden)
    for key in ("offset", "drawdown", "estimate", "current", "target", "probability",
                "recent_rate"):
        assert keys(result[key]) == keys(golden[key]), key
    probability = result["probability"]
    assert probability["dry"] is None and probability["yield"] is None
    assert probability["n_errors"] is None and probability["reason"]
    assert result["risk_band"] in (None, "not_assessable")
    assert set(result["caveats"]) <= set(bw.CAVEATS)
    if result["mode"] != bw.WELL_ESTIMATE:
        assert result["estimate"]["pumping_level_m"] is None
        assert result["offset"]["offset_m"] is None
        for block in (result["current"], result["target"]):
            assert all(v is None for k, v in block.items() if k.endswith("_m"))
    if bw.SUBMERGENCE_FLAG not in flags:
        assert result["current"]["dry_risk_depth_m"] is None
        assert result["current"]["dry_margin_m"] is None
        assert result["target"]["dry_margin_m"] is None
        assert result["recent_rate"]["days"] is None
    if bw.RISK_BAND_FLAG not in flags:
        assert result["risk_band"] is None
    if not flags:
        assert result["unapproved_applied"] == []


@named(VECTORS["validation_cases"])
def test_validation(case):
    assert bw.validate_draft(case["draft"], VECTORS["validation_today"]) == case["errors"]


@named(VECTORS["selection_cases"])
def test_selection(case):
    assert bw.nearby_stations(case["stations"], case["well_location"]) == case["expected"]
    assert bw.nearby_stations(case["stations"][::-1], case["well_location"]) == case["expected"]


@named(VECTORS["risk_band_cases"])
def test_risk_band_proposal(case):
    assert bw.proposed_risk_band(case["p_dry"], case["dry_target"],
                                 case["yield_target"]) == case["expected"]


@pytest.mark.parametrize("value, expected", [
    (0.0, 0.0), (1.0004, 1.0), (1.0005, 1.001), (-1.0005, -1.001),
    (19.99488, 19.995), (26.499999999999996, 26.5)])
def test_round3(value, expected):
    assert bw.round3(value) == expected


def test_round3_has_no_negative_zero():
    assert str(bw.round3(-0.0001)) == "0.0"


@pytest.mark.parametrize("change", [
    {"today": "29-11-2026"},
    {"station": {**BASE["station"], "coord_status": "exact"}},
    {"daily_levels": [{"day": "2026-11-27", "median_depth_m": -1.0}]},
    {"daily_levels": [{"day": "2026-11-27", "median_depth_m": float("nan")}]},
    {"daily_levels": [{"day": "2026-11-27", "median_depth_m": 1.0}] * 2},
    {"daily_levels": [{"day": "27 Nov", "median_depth_m": 1.0}]},
    {"well_location": {"latitude": 117.0, "longitude": 78.4}},
    {"observed": {**BASE["observed"], "observed_duration_days": 11}},
    {"outlook": {"available": True, "measurement_day": "2026-11-27",
                 "target_day": "2026-12-12", "predicted_depth_m": 13.0}},
])
def test_inconsistent_producer_data_raises(change):
    with pytest.raises(ValueError):
        bw.evaluate(build({"request": change}))


def test_unknown_flag_raises():
    with pytest.raises(ValueError):
        bw.evaluate(build({}), ("probability",))


def test_other_stations_rows_are_ignored():
    rows = [{**r, "station_id": "st_fixture"} for r in BASE["daily_levels"]]
    rows.append({"station_id": "st_other", "day": "2026-11-28", "median_depth_m": 70.0})
    assert bw.evaluate(build({"request": {"daily_levels": rows}})) == bw.evaluate(build({}))
