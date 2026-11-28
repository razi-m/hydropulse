"""Export IMD gridded daily rainfall for the grid cells around the pilot stations.

    python -m backend.pipeline.rain_export --first-year 2021 --last-year 2025

Reads verified archived grids and the current publication's station list; writes
under ml/artifacts/exports/. This is a **draft interface**: no rainfall table or
view is agreed. Values describe 0.25 degree cells (about 27 km), never a ward.
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from . import _ml  # noqa: F401
from hydropulse_ml import config as ml_paths
from hydropulse_ml.local_run import check_output_dir
from research import rain

from . import archive, config as data_config, imd
from .payload import IST
from .store import Store, StoreError, sha256

SCHEMA_VERSION = "rainfall-grid-draft-1"
CELL_HALF = 0.125


def cell_id(i: int, j: int) -> str:
    return f"imd025_{rain.LAT[i]:.2f}_{rain.LON[j]:.2f}"


def grid_files(root: Path, years) -> dict:
    """``{year: (path, manifest)}``, each verified against its recorded checksum."""
    result = {}
    for year in years:
        resource = imd.resource(year).resource_id
        found = archive.find_by_resource(root, resource)
        if found is None:
            raise archive.ArchiveError(f"no archived IMD grid for {year}")
        result[year] = (Path(found["path"]), found)
    return result


def export(stations: list, files: dict, output: Path, generated: datetime) -> dict:
    cells: dict = {}
    for station in stations:
        key = rain.nearest_cell(float(station["source_latitude"]),
                                float(station["source_longitude"]))
        cells.setdefault(key, []).append(station["id"])
    ordered = sorted(cells)
    frames = []
    for year, (path, _) in sorted(files.items()):
        cube = rain.read_year(path, year)
        days = pd.date_range(f"{year}-01-01", periods=len(cube), freq="D").strftime("%Y-%m-%d")
        for i, j in ordered:
            frames.append(pd.DataFrame({"date": days, "cell_id": cell_id(i, j),
                                        "rain_mm": np.round(cube[:, i, j], 1)}))
    daily = pd.concat(frames, ignore_index=True)
    daily = daily.sort_values(["date", "cell_id"], kind="mergesort")
    output.mkdir(parents=True, exist_ok=False)
    daily.to_csv(output / "daily.csv", index=False, lineterminator="\n")
    grid = []
    for i, j in ordered:
        lat, lon = float(rain.LAT[i]), float(rain.LON[j])
        values = daily.loc[daily["cell_id"] == cell_id(i, j), "rain_mm"]
        grid.append({
            "cell_id": cell_id(i, j), "centre_latitude": lat, "centre_longitude": lon,
            "south": lat - CELL_HALF, "north": lat + CELL_HALF,
            "west": lon - CELL_HALF, "east": lon + CELL_HALF,
            "stations_nearest_this_cell": len(cells[(i, j)]),
            "days": int(len(values)), "missing_days": int(values.isna().sum())})
    metadata = {
        "schema_version": SCHEMA_VERSION, "contract_status": "draft, not agreed",
        "generated_at": generated.isoformat(timespec="seconds"),
        "source": "India Meteorological Department, Pune: 0.25 degree daily gridded rainfall",
        "source_page": "https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_Bin.html",
        "citation": ("Pai D.S. et al. (2014), Development of a new high spatial resolution "
                     "(0.25 x 0.25 degree) long period (1901-2010) daily gridded rainfall data "
                     "set over India, MAUSAM 65(1), 1-18"),
        "licence": imd.LICENCE,
        "redistribution": ("Not established: check with IMD before publishing these values "
                           "outside local development"),
        "variable": "rainfall total", "unit": "mm per day",
        "missing_value": "empty field (-999 in the source)",
        "date_convention": "one grid per calendar date; the day boundary isn't stated",
        "spatial_resolution_degrees": 0.25, "approximate_cell_km": 27,
        "coordinates": "cell centres, latitude and longitude in degrees",
        "first_date": daily["date"].min(), "last_date": daily["date"].max(),
        "cells": len(grid), "rows": int(len(daily)),
        "missing_rows": int(daily["rain_mm"].isna().sum()),
        "inputs": [{"year": y, "md5": m["md5"], "sha256": m["sha256"],
                    "acquired_at": m["acquired_at"],
                    "publisher_checksum": "none published"} for y, (_, m) in sorted(files.items())],
        "supported": ["rainfall by grid cell for a date or period, drawn as 0.25 degree squares",
                      "daily, monthly and June-October totals for a cell, with missing days shown",
                      "the cell containing an area, labelled as the cell's value"],
        "not_supported": ["ward, locality or street rainfall",
                          "smoothing or interpolation between cells",
                          "live or forecast rainfall (this archive ends with the last year)",
                          "attributing a groundwater change to rainfall"],
        "cell_selection": ("cells nearest to pilot stations' source coordinates, which are "
                           "unverified; used only to choose cells"),
    }
    (output / "cells.json").write_text(json.dumps(grid, indent=1) + "\n", encoding="utf-8",
                                       newline="\n")
    (output / "metadata.json").write_text(json.dumps(metadata, indent=1) + "\n",
                                          encoding="utf-8", newline="\n")
    names = ("cells.json", "daily.csv", "metadata.json")
    (output / "SHA256SUMS").write_text(
        "".join(f"{sha256(output / n)}  {n}\n" for n in names), encoding="utf-8", newline="\n")
    return metadata


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--first-year", type=int, default=2021)
    parser.add_argument("--last-year", type=int, default=2025)
    parser.add_argument("--store", default="publications", help="folder under ml/artifacts/")
    parser.add_argument("--name", help="folder under ml/artifacts/exports/rainfall/")
    args = parser.parse_args(argv)
    generated = datetime.now(IST)
    try:
        dirs = data_config.load()
        store = Store(ml_paths.ARTIFACTS_ROOT / args.store)
        current = store.current()
        if current is None:
            raise StoreError("nothing published yet; run the pipeline first")
        stations = [s for s in store.read(current, "stations") if s["is_pilot"]]
        name = args.name or f"{generated:%Y%m%dT%H%M%S}"
        output = check_output_dir(ml_paths.ARTIFACTS_ROOT / "exports" / "rainfall" / name,
                                  dirs.raw, ml_paths.ARTIFACTS_ROOT)
        files = grid_files(dirs.rainfall, range(args.first_year, args.last_year + 1))
        metadata = export(stations, files, output, generated)
    except (StoreError, archive.ArchiveError, rain.RainError, data_config.ConfigError,
            FileExistsError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps({"output": str(output), **{k: metadata[k] for k in (
        "cells", "rows", "missing_rows", "first_date", "last_date")}}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
