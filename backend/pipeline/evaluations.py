"""Turn the preserved M1B evaluation report into publication rows (CT-05).

The report is only read. A failed gate gives no error quantiles, no interval and
no predicted value. Only a failed evaluation is supported: publishing a passed
model also needs the user's release decision, which doesn't exist.
"""

import json
from pathlib import Path

OUTCOME_KEYS = ("hit", "false_alarm", "miss", "correct_quiet", "forecast_unavailable")
SUMMARY_KEYS = ("cutoffs", "scored_cutoffs", "non_overlapping_windows", "mae_xgb_m",
                "mae_persistence_m", "ratio", "bias_xgb_m", "last_year_subset")
VERSION_KEYS = ("id", "algorithm", "purpose", "training_label_source", "scope", "station_id",
                "training_subset_fingerprint", "cleaning_config_version",
                "feature_config_version", "model_config_version", "params", "seed",
                "training_cutoff", "code_version", "periods")


class EvaluationError(RuntimeError):
    """The report can't be published as it stands."""


def _number(value, places: int = 3):
    return None if value is None else round(float(value), places)


def load(path: Path) -> dict | None:
    """``{station_id, evaluation, model_version, source_md5s}``, or ``None`` if absent."""
    if not path.is_file():
        return None
    report = json.loads(path.read_text(encoding="utf-8"))
    gate, interval = report["gate"], report["interval"]
    if gate["outcome"] != "failed":
        raise EvaluationError(f"outcome '{gate['outcome']}' needs a release decision")
    metrics, version = gate["metrics"], report["model_version"]
    ratio_interval = gate.get("ratio_interval") or [None, None]
    warnings = report["warning_evaluation"]
    warning_eval = {k: warnings["outcomes"][k] for k in OUTCOME_KEYS}
    warning_eval.update(
        events_without_forecast=warnings["events_without_forecast"],
        lead_days=[e["lead_days"] for e in warnings["events"]],
        precision=warnings["precision"], recall=warnings["recall"])
    summary = {k: metrics.get(k) for k in SUMMARY_KEYS}
    summary["ratio_interval"] = gate.get("ratio_interval")
    evaluation = {
        "station_id": report["station_id"], "model_version_id": version["id"],
        "outcome": "failed", "outcome_reason": gate["reason"],
        "n_cutoffs_eval": metrics["scored_cutoffs"],
        "n_nonoverlap_eval": metrics["non_overlapping_windows"],
        "mae_xgb_m": _number(metrics["mae_xgb_m"]),
        "mae_persistence_m": _number(metrics["mae_persistence_m"]),
        "mae_last_year_m": _number((metrics.get("last_year_subset") or {})
                                   .get("mae_last_year_m")),
        "mae_ratio": _number(gate["ratio"]),
        "mae_ratio_ci_lo": _number(ratio_interval[0]),
        "mae_ratio_ci_hi": _number(ratio_interval[1]),
        "skill": _number(gate["skill"]),
        "n_calibration_errors": interval["n_calibration_errors"],
        "interval_lo_m": None, "interval_hi_m": None, "interval_coverage_eval": None,
        "error_quantiles": None, "exceedance_reliability": None,
        "warning_eval": warning_eval,
        "evaluation_reused": bool(report.get("evaluation_reused", False)),
        "label": report["label"],
    }
    model_version = {k: version[k] for k in VERSION_KEYS}
    model_version["backtest_summary"] = summary
    model_version["artifact_path"] = f"ml/artifacts/{path.parent.name}/models/{version['id']}"
    return {"station_id": report["station_id"], "evaluation": evaluation,
            "model_version": model_version, "source_md5s": version["source_md5s"]}
