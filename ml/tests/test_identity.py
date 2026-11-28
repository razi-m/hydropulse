import re

import pytest

from hydropulse_ml.identity import (IdentityError, normalize_name, repair_encoding, source_key,
                                    station_id)

CAFE = "Ali Café"
CAFE_MOJIBAKE = "Ali CafÃ©"


def test_known_vectors():
    # Hashes computed independently with `sha1sum`.
    key = source_key("HYDERABAD", "Test Station", "17.30000000", "78.40000000")
    assert key == "HYDERABAD|Test Station|17.3000|78.4000"
    assert station_id(key) == "st_d5fc27c35a9c"
    assert station_id(source_key("HYDERABAD", CAFE, 17.3, 78.4)) == "st_92822b9c8278"


def test_id_format():
    assert re.fullmatch(r"st_[0-9a-f]{12}", station_id("A|B|1.0000|2.0000"))


def test_district_trim_and_uppercase_name_case_preserved():
    assert source_key("  Hyderabad ", "aBc", 1, 2) == "HYDERABAD|aBc|1.0000|2.0000"


def test_name_spaces_collapsed_including_non_breaking():
    assert normalize_name("  Golconda  \t Mandal ") == "Golconda Mandal"


def test_nfkc_composed_and_decomposed_give_same_id():
    composed = source_key("X", CAFE, 1, 2)
    assert source_key("X", "Ali Café", 1, 2) == composed


def test_mojibake_repaired_to_same_id():
    assert repair_encoding(CAFE_MOJIBAKE) == CAFE
    assert source_key("X", CAFE_MOJIBAKE, 1, 2) == source_key("X", CAFE, 1, 2)


@pytest.mark.parametrize("text", [CAFE, "Château", "Plain", "Ali Caf�"])
def test_repair_leaves_other_text_unchanged(text):
    assert repair_encoding(text) == text


def test_coordinates_use_four_decimals():
    first = source_key("X", "S", "17.12341000", "78.00004000")
    assert first == source_key("X", "S", "17.12339000", "78.00001000")
    assert first.endswith("|17.1234|78.0000")


def test_same_name_at_different_coordinates_gets_distinct_ids():
    a = station_id(source_key("HYDERABAD", "Same", "17.3000", "78.4000"))
    b = station_id(source_key("HYDERABAD", "Same", "17.3001", "78.4000"))
    c = station_id(source_key("MEDCHAL", "Same", "17.3000", "78.4000"))
    assert len({a, b, c}) == 3


@pytest.mark.parametrize("district,name,lat,lon,reason", [
    ("", "S", "1", "2", "missing_district"),
    ("-", "S", "1", "2", "missing_district"),
    ("D", "   ", "1", "2", "missing_station_name"),
    ("D", "S", "", "2", "invalid_latitude"),
    ("D", "S", "91", "2", "invalid_latitude"),
    ("D", "S", "nan", "2", "invalid_latitude"),
    ("D", "S", "1", "-", "invalid_longitude"),
    ("D", "S", "1", "181", "invalid_longitude"),
])
def test_rows_that_cannot_be_identified(district, name, lat, lon, reason):
    with pytest.raises(IdentityError) as caught:
        source_key(district, name, lat, lon)
    assert caught.value.reason == reason
