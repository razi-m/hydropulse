"""Action Planner (CT-07 draft): shared vectors, proportionality, citations, isolation."""

import copy
import itertools
import json
import re
from pathlib import Path

import pytest

from backend.actions import catalog as catalog_module
from backend.actions import (CatalogError, FactError, database_rows, evaluate_area,
                             evaluate_society, facts_from_warning, issued_rows, load,
                             loadable_rows)
from backend.actions.schema_check import validate

BACKEND = Path(__file__).resolve().parents[1]
VECTORS = json.loads((BACKEND / "config" / "action_vectors.v1-draft.1.json")
                     .read_text(encoding="utf-8"))
CATALOG = load()
BY_ID = {action["action_id"]: action for action in CATALOG["actions"]}


def run(case, catalog=CATALOG):
    if case["scope"] == "area":
        return evaluate_area(catalog, case["area_facts"])
    return evaluate_society(catalog, case["area_facts"], case.get("society_facts", {}))


@pytest.mark.parametrize("case", VECTORS["cases"], ids=lambda case: case["name"])
def test_vector(case):
    catalog = copy.deepcopy(CATALOG)
    catalog["policy"].update(case.get("policy_override", {}))
    plan = run(case, catalog_module.check(catalog))
    for audience in ("community", "water_board"):
        assert [card["action_id"] for card in plan[audience]] == case["expected"][audience]
        assert [card["rank"] for card in plan[audience]] == list(range(1, len(plan[audience]) + 1))
        assert [card["visible"] for card in plan[audience]] == [
            card["rank"] <= 3 for card in plan[audience]]
    assert plan["restrictions"] == case["expected"]["restrictions"]


@pytest.mark.parametrize("case", VECTORS["invalid"], ids=lambda case: case["name"])
def test_invalid_facts(case):
    with pytest.raises(FactError):
        run(case)


def test_vectors_match_the_catalog_and_reach_every_action():
    assert VECTORS["catalog_version"] == CATALOG["version"]
    for scope in ("area", "society"):
        expected = {name for case in VECTORS["cases"] if case["scope"] == scope
                    for audience in ("community", "water_board")
                    for name in case["expected"][audience]}
        assert expected == {name for name, action in BY_ID.items() if scope in action["scopes"]}


def combinations():
    watches = [{"status": "watch", "severity_band": band, "needs_verification": pending}
               for band in (1, 2, 3) for pending in (True, False)]
    statuses = watches + [{"status": "no_unusual_decline"}, {"status": "insufficient_data"}]
    for status, band, stress, unit, depth, flat in itertools.product(
            statuses, (None, "low", "medium", "high"), (None, "high", "elevated", "normal"),
            (None, "over_exploited"), (None, 1.0, 4.0, 12.0), (None, True)):
        yield {**status, "month": 4, "evidence_band": band, "l0_stress": stress,
               "exploitation_category": unit, "station_depth_m": depth,
               "near_zero_persistence": flat}


def test_proportionality_holds_for_every_fact_combination():
    society = {"l1_band": "high", "open_land": True, "has_harvesting_structure": True}
    for facts in combinations():
        for plan in (evaluate_area(CATALOG, facts), evaluate_society(CATALOG, facts, society)):
            shown = {card["action_id"] for key in ("community", "water_board") for card in plan[key]}
            assert "A06" in shown
            if facts["evidence_band"] not in ("medium", "high"):
                assert shown <= {"A01", "A06", "A09", "B04"}, facts
                assert not shown & {"A04", "A05", "B02"}
            if facts["station_depth_m"] is None or facts["station_depth_m"] < 5:
                assert "A07" not in shown
            if facts.get("needs_verification"):
                assert plan["community"][0]["action_id"] == "A09"
            if plan["scope"] == "society":
                assert plan["water_board"] == []
            assert plan["headline"] == plan["community"][0]["title"]


def test_evaluation_is_deterministic_and_does_not_share_catalog_objects():
    facts = {"status": "watch", "severity_band": 2, "evidence_band": "high",
             "l0_stress": "high", "month": 11}
    first = evaluate_area(CATALOG, facts)
    assert first == evaluate_area(CATALOG, dict(reversed(list(facts.items()))))
    before = json.dumps(CATALOG, sort_keys=True)
    first["community"][0]["steps"].append("changed")
    for card in first["community"]:
        for source in card["sources"]:
            source["title"] = "changed"
    assert json.dumps(CATALOG, sort_keys=True) == before


def test_catalog_ids_tiers_and_status():
    assert [a["action_id"] for a in CATALOG["actions"]] == [
        "A01", "A02", "A03", "A04", "A05", "A06", "A07", "A08", "A09", "A10",
        "B01", "B02", "B03", "B04"]
    assert CATALOG["status"] == "draft_not_approved"
    assert {a["effort_band"] for a in CATALOG["actions"]} == {None}


def test_citation_levels():
    labels = {name: catalog_module.source_label(
        [s for s in CATALOG["sources"] if s["source_id"] in action["source_ids"]])
        for name, action in BY_ID.items()}
    assert {name for name, label in labels.items() if label == "reported"} == {
        "A04", "A06", "A10", "B03"}
    assert all(label == "general_guidance" for name, label in labels.items()
               if name not in {"A04", "A06", "A10", "B03"})
    assert not [s for s in CATALOG["sources"] if s["verification"] == "primary"]


def test_no_unestablished_numbers_or_promises():
    text = json.dumps(CATALOG, ensure_ascii=False).lower()
    for banned in ("838", "745.1", "801 mm", "756 mm", "0.8 ", "coefficient of", "guarantee",
                   "will prevent", "will increase", "will save"):
        assert banned not in text


@pytest.mark.parametrize("change", [
    lambda c: c["sources"][0].update(reported_on=None),
    lambda c: c["sources"][0].update(reported_on="2026-02-30"),
    lambda c: c["sources"][0].update(verification="primary", year=None, reported_on=None),
    lambda c: c["sources"][-1].update(statement="Unread claim."),
    lambda c: c["sources"][0].update(url="http://example.org/a"),
    lambda c: c["sources"][0].update(verified=True),
    lambda c: c["actions"][0].update(source_ids=["S9-missing"]),
    lambda c: c["actions"][0].update(steps=["Log every 7 days."]),
    lambda c: c["actions"][1].update(action_id="A01"),
    lambda c: c["actions"][0]["scopes"]["area"]["when"][0]["condition"].update(fact="l1_band"),
    lambda c: c["actions"][0]["scopes"]["area"]["when"][0]["condition"].update(op="neq"),
    lambda c: c["actions"][0]["scopes"]["area"]["when"][0]["condition"].update(value="2"),
    lambda c: c["policy"].update(visible_per_audience=5),
    lambda c: c["policy"].update(unknown_evidence="allow"),
    lambda c: c.update(version="v1 draft"),
])
def test_bad_catalogs_are_rejected(change):
    catalog = copy.deepcopy(CATALOG)
    change(catalog)
    with pytest.raises(CatalogError):
        catalog_module.check(catalog)


def test_schema_validator_refuses_unknown_keywords_and_keeps_types_apart():
    with pytest.raises(NotImplementedError):
        validate(1, {"multipleOf": 2})
    with pytest.raises(ValueError):
        validate(True, {"type": "integer"})
    with pytest.raises(ValueError):
        validate(1, {"const": True})


def test_file_name_must_match_version(tmp_path):
    other = tmp_path / "action_catalog.v1.json"
    other.write_text(json.dumps(CATALOG), encoding="utf-8")
    with pytest.raises(CatalogError):
        load(other)


def test_database_rows_are_per_scope_and_a_draft_is_not_loadable():
    rows = database_rows(CATALOG)
    keys = [(row["version"], row["action_id"], row["scope"]) for row in rows]
    assert len(keys) == len(set(keys)) == 21
    with pytest.raises(CatalogError):
        loadable_rows(CATALOG)
    renamed = {**CATALOG, "status": "approved"}
    with pytest.raises(CatalogError):
        loadable_rows(renamed)
    assert len(loadable_rows({**renamed, "version": "v1"})) == 21


def test_facts_from_an_issued_warning_use_the_ist_month_and_pending_verification():
    warning = {"issued_at": "2026-02-28T19:00:00+00:00", "status": "watch", "trigger": "observed",
               "severity_band": 1, "evidence_band": "medium", "season_depth_percentile": 50.0,
               "l0_stress": None, "latest_depth_m": 6.5}
    facts = facts_from_warning(warning)
    assert (facts["month"], facts["season"], facts["needs_verification"]) == (3, "pre_monsoon", True)
    assert facts["station_depth_m"] == 6.5 and "l0_stress" not in facts
    assert facts_from_warning(warning, needs_verification=False)["needs_verification"] is False
    assert "station_depth_m" not in facts_from_warning({**warning, "latest_depth_m": -0.2})
    with pytest.raises(FactError):
        facts_from_warning({**warning, "issued_at": "2026-02-28T19:00:00"})


def test_issued_rows_are_area_only_with_unique_ranks_per_audience():
    facts = {"status": "watch", "severity_band": 2, "evidence_band": "high",
             "l0_stress": "high", "month": 11, "needs_verification": False}
    rows = issued_rows(evaluate_area(CATALOG, facts))
    assert len({(r["audience"], r["rank"]) for r in rows}) == len(rows)
    assert len({r["action_id"] for r in rows}) == len(rows)
    assert len([r for r in rows if r["audience"] == "community"]) > 3
    assert set(rows[0]) == {"catalog_version", "action_id", "audience", "rank",
                            "rendered_title", "rendered_reason"}
    with pytest.raises(ValueError):
        issued_rows(evaluate_society(CATALOG, facts, {}))


def test_limitations_are_explicit():
    plan = evaluate_area(CATALOG, {"status": "watch", "severity_band": 1,
                                   "evidence_band": "medium", "month": 11})
    assert {"general_guidance", "catalog_not_approved", "watch_needs_verification",
            "area_stress_not_assessed", "exploitation_not_assessed", "station_depth_unknown",
            "harvesting_volume_not_calculated"} <= set(plan["limitations"])
    assert plan["disclaimer"] == "General guidance, not an engineering survey."


def test_nothing_is_wired_into_the_publication_or_database():
    imports = re.compile(r"^\s*(from|import)\s+[\w.]*\bactions\b|action_catalog", re.M)
    for folder in ("pipeline", "loader", "ops", "notify", "scripts"):
        for path in (BACKEND / folder).rglob("*.py"):
            assert not imports.search(path.read_text(encoding="utf-8")), path
    assert '"catalog_version": None' in (BACKEND / "pipeline" / "payload.py").read_text(
        encoding="utf-8")
