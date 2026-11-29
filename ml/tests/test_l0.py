"""L0 area borewell stress (unapproved proposal) and seasonal depth percentile vectors."""

import ast
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

from hydropulse_ml import l0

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
            found += [f"{path.name}: {n}" for n in names if "l0" in n.split(".")]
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
