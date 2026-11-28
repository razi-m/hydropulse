"""Canonical station identity (docs/Schema.md section 3.1). Pure functions.

    source_key = upper(trim(district))
               + "|" + collapse_spaces(NFKC(repair_encoding(source_name))).trim()
               + "|" + format(latitude,  "%.4f")
               + "|" + format(longitude, "%.4f")
    station_id = "st_" + lower(hex(sha1(utf8(source_key))))[0:12]
"""

import hashlib
import math
import unicodedata

# Characters that appear when UTF-8 bytes have been decoded as cp1252:
# U+00C3, U+00C2 and U+00E2.
_MOJIBAKE_MARKERS = ("Ã", "Â", "â")
_BLANK = ("", "-")


class IdentityError(ValueError):
    """A row lacks what is needed to identify its station."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def repair_encoding(text: str) -> str:
    """Undo UTF-8 text that was decoded as cp1252.

    Text that does not round-trip is returned unchanged. A literal U+FFFD has
    already lost the original character and is never guessed at.
    """
    if not any(marker in text for marker in _MOJIBAKE_MARKERS):
        return text
    try:
        return text.encode("cp1252").decode("utf-8")
    except UnicodeError:
        return text


def normalize_name(source_name: str) -> str:
    """``collapse_spaces(NFKC(repair_encoding(name))).trim()``."""
    return " ".join(unicodedata.normalize("NFKC", repair_encoding(source_name)).split())


def normalize_district(district: str) -> str:
    return district.strip().upper()


def parse_coordinate(value, limit: float, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise IdentityError(f"invalid_{label}") from None
    if not math.isfinite(number) or abs(number) > limit:
        raise IdentityError(f"invalid_{label}")
    return number


def source_key(district: str, source_name: str, latitude, longitude) -> str:
    district_part = normalize_district(district)
    if district_part in _BLANK:
        raise IdentityError("missing_district")
    name_part = normalize_name(source_name)
    if name_part in _BLANK:
        raise IdentityError("missing_station_name")
    lat = parse_coordinate(latitude, 90.0, "latitude")
    lon = parse_coordinate(longitude, 180.0, "longitude")
    return f"{district_part}|{name_part}|{lat:.4f}|{lon:.4f}"


def station_id(key: str) -> str:
    return "st_" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]
