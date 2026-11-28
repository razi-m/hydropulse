"""Build the station table (Schema 3.1) and initial aliases (Schema 3.2)."""

import pandas as pd

from .identity import normalize_district, normalize_name

INITIAL_ALIAS_REASON = "initial"
_VARIANT_COLUMNS = ["station_id", "source_key", "raw_station", "source_name", "raw_district",
                    "district_lgd_code", "latitude_raw", "longitude_raw", "source_file"]


class StationIdCollision(ValueError):
    """Two different source keys produced the same truncated hash."""


class StationRegistry:
    """Collects the distinct raw spellings seen for every station.

    The first spelling seen (files in name order, rows in file order) provides
    the stored attributes, so the result is deterministic and independent of
    the chunk size.
    """

    def __init__(self):
        self._variants: dict[tuple, int] = {}
        self._keys: dict[str, str] = {}

    def add(self, rows: pd.DataFrame) -> None:
        counts: dict[tuple, int] = {}
        for variant in zip(*(rows[c] for c in _VARIANT_COLUMNS)):
            counts[variant] = counts.get(variant, 0) + 1
        for variant, count in counts.items():
            identifier, key = variant[0], variant[1]
            known = self._keys.setdefault(identifier, key)
            if known != key:
                raise StationIdCollision(f"{identifier}: {known!r} and {key!r}")
            self._variants[variant] = self._variants.get(variant, 0) + count

    def _grouped(self) -> dict[str, list[dict]]:
        grouped: dict[str, list[dict]] = {}
        for variant, count in self._variants.items():
            record = dict(zip(_VARIANT_COLUMNS, variant), rows=count)
            grouped.setdefault(record["station_id"], []).append(record)
        return grouped

    def stations(self) -> list[dict]:
        result = []
        for identifier, variants in sorted(self._grouped().items()):
            first = variants[0]
            latitude = f"{float(first['latitude_raw']):.6f}"
            longitude = f"{float(first['longitude_raw']):.6f}"
            lgd = first["district_lgd_code"].strip()
            result.append({
                "id": identifier,
                "source_key": first["source_key"],
                "source_name": first["source_name"],
                "display_name": normalize_name(first["raw_station"]),
                "district": normalize_district(first["raw_district"]),
                "district_lgd_code": lgd if lgd not in ("", "-") else None,
                "source_latitude": latitude,
                "source_longitude": longitude,
                "display_latitude": latitude,
                "display_longitude": longitude,
                "coord_status": "unverified",
                "coord_source": None,
                "coord_note": None,
                "is_pilot": False,
            })
        return result

    def aliases(self) -> list[dict]:
        return [{"source_key": key, "station_id": identifier, "reason": INITIAL_ALIAS_REASON}
                for key, identifier in sorted((k, i) for i, k in self._keys.items())]

    def summary(self) -> list[dict]:
        """Per-station row counts and raw spelling variants, for review."""
        result = []
        for identifier, variants in sorted(self._grouped().items()):
            by_file: dict[str, int] = {}
            for v in variants:
                by_file[v["source_file"]] = by_file.get(v["source_file"], 0) + v["rows"]
            spellings = {(v["raw_district"], v["raw_station"], v["latitude_raw"],
                          v["longitude_raw"], v["district_lgd_code"]) for v in variants}
            result.append({
                "station_id": identifier,
                "source_key": variants[0]["source_key"],
                "rows_by_file": by_file,
                "raw_variants": sorted(list(s) for s in spellings),
            })
        return result
