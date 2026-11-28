"""M1B-04: prediction interval from calibration errors (TRD section 5.2). Pure functions.

Error = actual change - predicted change, so the interval around a forecast is
``prediction + [q_low, q_high]``. Quantiles use linear interpolation.
"""

import numpy as np
import pandas as pd

from .backtest import require_period, scored

QUANTILE_STEPS = [round(0.05 * i, 2) for i in range(1, 20)]
MIN_QUANTILE_ERRORS = 30  # CT-05 O1, approved by the user 2026-11-29 (R-6)


def errors(results: pd.DataFrame) -> np.ndarray:
    data = scored(results)
    return (data["actual_change_m"] - data["predicted_change_m"]).to_numpy(dtype="float64")


def prediction_interval(calibration: pd.DataFrame, evaluation: pd.DataFrame,
                        config: dict) -> dict:
    """Widths from calibration errors; evaluation coverage decides whether to show them."""
    require_period(calibration, "calibration")
    require_period(evaluation, "evaluation")
    rules = config["interval"]
    values = errors(calibration)
    result = {"available": False, "n_calibration_errors": len(values), "lower_offset_m": None,
              "upper_offset_m": None, "evaluation_coverage": None, "reason": None}
    if len(values) < rules["min_errors"]:
        result["reason"] = (f"Only {len(values)} eligible calibration errors "
                            f"(minimum {rules['min_errors']})")
        return result
    low, high = np.quantile(values, [rules["lower_quantile"], rules["upper_quantile"]])
    observed = errors(evaluation)
    if not len(observed):
        result["reason"] = "No evaluation errors to check coverage"
        return result
    coverage = float(np.mean((observed >= low) & (observed <= high)))
    result["evaluation_coverage"] = coverage
    minimum, maximum = rules["coverage_range"]
    if not minimum <= coverage <= maximum:
        result["reason"] = (f"Evaluation coverage {coverage:.2f} outside "
                            f"{minimum:.2f}-{maximum:.2f}")
        return result
    result.update(available=True, lower_offset_m=float(low), upper_offset_m=float(high))
    return result


def error_quantiles(calibration: pd.DataFrame, gate_passed: bool) -> dict | None:
    """P05...P95 of calibration errors (Schema 3.10).

    ``None`` when the gate failed or there are fewer than ``MIN_QUANTILE_ERRORS``.
    """
    require_period(calibration, "calibration")
    values = errors(calibration)
    if not gate_passed or len(values) < MIN_QUANTILE_ERRORS:
        return None
    quantiles = np.quantile(values, QUANTILE_STEPS)
    return {"n": len(values),
            "quantiles": {f"P{int(round(q * 100)):02d}": float(v)
                          for q, v in zip(QUANTILE_STEPS, quantiles)}}
