"""Audit figure. Matplotlib's own cache is kept under ml/artifacts/."""

import io
import os

import pandas as pd

from . import config, feasibility
from .validation import OK

os.environ.setdefault("MPLCONFIGDIR", str(config.ARTIFACTS_ROOT / ".matplotlib"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")

from matplotlib.figure import Figure  # noqa: E402


def station_figure(title: str, tables: dict) -> bytes:
    """Full history: daily medians, flagged readings and monthly coverage, as PNG bytes."""
    series = feasibility.calendar_series(tables["daily_series"])
    readings = tables["readings"]
    flagged = readings[readings["quality_flag"] != OK]
    coverage = tables["monthly_coverage"]

    figure = Figure(figsize=(14, 9), dpi=110)
    full, zoom, months = figure.subplots(3, 1, sharex=True,
                                         gridspec_kw={"height_ratios": [3, 3, 1.4]})
    full.plot(series.index, series.to_numpy(), lw=1.0, color="#1d4ed8", label="daily median (ok)")
    shown = flagged[flagged["depth_m"] > 0]
    for flag, group in shown.groupby("quality_flag"):
        full.scatter(group["measured_at"], group["depth_m"], s=14, marker="x", label=flag)
    ground = flagged[flagged["depth_m"] <= 0]
    if len(ground):
        full.scatter(ground["measured_at"], [0] * len(ground), s=24, marker="|", color="#b91c1c",
                     label="at or above ground (drawn at 0)")
    full.set_ylabel("depth below ground (m)")
    full.set_title(f"{title}: full history including flagged readings")
    full.invert_yaxis()
    full.legend(loc="best", fontsize=8)

    zoom.plot(series.index, series.to_numpy(), lw=1.0, color="#1d4ed8")
    zoom.set_ylabel("depth below ground (m)")
    zoom.set_title("Daily medians only (gaps are not filled)", fontsize=10)
    zoom.invert_yaxis()
    zoom.grid(alpha=0.3)

    if len(coverage):
        starts = pd.to_datetime(coverage["month"] + "-01")
        months.bar(starts, coverage["coverage"] * 100, width=25, align="edge", color="#64748b")
    months.set_ylabel("days with data (%)")
    months.set_ylim(0, 100)
    figure.tight_layout()
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", metadata={"Software": None})
    return buffer.getvalue()
