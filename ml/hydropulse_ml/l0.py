"""L0 area borewell stress (TRD section 5.7.3). PROPOSAL, NOT APPROVED.

The level table and its P90 / P75 / severity thresholds are marked "(proposal)"
in the TRD. Nothing in the pipeline imports this module and ``l0_stress`` stays
null. It describes borewell stress *near a station*, never one borewell.

Open choices taken here for the vectors in
``backend/config/l0_vectors.proposal-1.json`` (see docs/M2-Preparation.md):

* Not assessable is tested first, so it wins over a Watch without a percentile.
* ``effective_status`` and ``severity_band`` are the values at issue time; the
  band is the one after the small-sample cap.
* The percentile is the stored one-decimal value; no further rounding.
* A percentile of ``None`` means fewer than two prior years.
* A missing exploitation category never raises or lowers a level; ``saline``
  triggers nothing.
"""

import math

from .watch import INSUFFICIENT, NO_UNUSUAL, WATCH

PROPOSAL_VERSION = "l0-proposal-1"
HIGH, ELEVATED, NORMAL, NOT_ASSESSABLE = "high", "elevated", "normal", "not_assessable"
HIGH_SEVERITY = 2
DEEP_PERCENTILE = 90.0
STRESSED_UNIT_PERCENTILE = 75.0
CATEGORIES = ("safe", "semi_critical", "critical", "over_exploited", "saline")
STRESSED_CATEGORIES = ("critical", "over_exploited")


def area_stress(effective_status: str, severity_band: int | None,
                season_depth_percentile: float | None,
                exploitation_category: str | None = None) -> str:
    """The proposed L0 level for one station at issue time."""
    if effective_status not in (WATCH, NO_UNUSUAL, INSUFFICIENT):
        raise ValueError(f"unknown status: {effective_status}")
    watching = effective_status == WATCH
    if watching and severity_band not in (1, 2, 3):
        raise ValueError(f"a Watch needs a severity band of 1 to 3, not {severity_band}")
    if not watching and severity_band is not None:
        raise ValueError("a severity band is only valid for a Watch")
    percentile = season_depth_percentile
    if percentile is not None and not (math.isfinite(percentile) and 0 <= percentile <= 100):
        raise ValueError(f"percentile outside 0 to 100: {percentile}")
    if exploitation_category is not None and exploitation_category not in CATEGORIES:
        raise ValueError(f"unknown exploitation category: {exploitation_category}")

    if effective_status == INSUFFICIENT or percentile is None:
        return NOT_ASSESSABLE
    deep = percentile >= DEEP_PERCENTILE
    if watching and (severity_band >= HIGH_SEVERITY or deep):
        return HIGH
    stressed = (exploitation_category in STRESSED_CATEGORIES
                and percentile >= STRESSED_UNIT_PERCENTILE)
    return ELEVATED if watching or deep or stressed else NORMAL
