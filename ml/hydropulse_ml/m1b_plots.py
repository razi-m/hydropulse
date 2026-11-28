"""Figures for the M1B evaluation."""

import io

import pandas as pd

from . import plots  # noqa: F401  (sets the Agg backend and cache location)
from matplotlib.figure import Figure

from .backtest import scored


def backtest_figure(series: pd.Series, results: dict, title: str) -> bytes:
    figure = Figure(figsize=(14, 10), dpi=110)
    depth, change, error = figure.subplots(3, 1, sharex=True)
    depth.plot(series.index, series.to_numpy(), lw=1.0, color="#1d4ed8")
    depth.invert_yaxis()
    depth.set_ylabel("daily median depth (m)")
    depth.set_title(f"{title}: retrospective backtest (latest-revision data)")
    shades = {"development": "#e2e8f0", "calibration": "#fef3c7", "evaluation": "#dcfce7"}
    for name, table in results.items():
        data = scored(table)
        if not len(data):
            continue
        for axis in (depth, change, error):
            axis.axvspan(data["cutoff"].min(), data["cutoff"].max(), color=shades[name],
                         alpha=0.6, zorder=0)
        change.scatter(data["cutoff"], data["actual_change_m"], s=18, color="#111827",
                       label="actual" if name == "development" else None)
        change.scatter(data["cutoff"], data["predicted_change_m"], s=18, marker="x",
                       color="#dc2626", label="XGBoost" if name == "development" else None)
        error.scatter(data["cutoff"],
                      (data["actual_change_m"] - data["predicted_change_m"]).abs(), s=18,
                      marker="x", color="#dc2626",
                      label="XGBoost" if name == "development" else None)
        error.scatter(data["cutoff"], data["actual_change_m"].abs(), s=18,
                      facecolors="none", edgecolors="#111827",
                      label="persistence" if name == "development" else None)
        depth.text(data["cutoff"].min(), series.min(), name, fontsize=9, va="top")
    change.axhline(0, color="#6b7280", lw=0.8)
    change.set_ylabel("14-day change (m)\npositive = falling")
    change.legend(fontsize=8)
    error.set_ylabel("absolute error (m)")
    error.legend(fontsize=8)
    figure.tight_layout()
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", metadata={"Software": None})
    return buffer.getvalue()
