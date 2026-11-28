"""T-DATA: sign flip, tiers, duplicates, past-only jump rule."""

import pandas as pd
import pytest

from hydropulse_ml import validation as v
from hydropulse_ml.loader import LoadStats, iter_chunks
from synthetic import row, write_csv


def source_rows(entries):
    """(timestamp, value[, incomplete]) tuples as identified loader rows."""
    return pd.DataFrame([{
        "station_id": "st_a", "measured_at_raw": e[0], "value_raw": e[1],
        "incomplete": e[2] if len(e) > 2 else False, "source_file": "a.csv", "source_row": n,
    } for n, e in enumerate(entries, 1)])


def readings(entries, station="st_a", conflicting=()):
    """(timestamp, depth) tuples as collapsed readings."""
    return pd.DataFrame({
        "station_id": station,
        "measured_at": pd.to_datetime([e[0] for e in entries]),
        "depth_m": [float(e[1]) for e in entries],
        "source_file": "a.csv",
        "conflicting": [i in conflicting for i in range(len(entries))],
    })


def flags(frame, **config):
    return list(v.flag_readings(frame, v.CleaningConfig(**config))["quality_flag"])


def test_depth_is_negated_source_value():
    parsed, rejected = v.parse_rows(source_rows([
        ("01-02-2026 06:00", "-13.057"), ("02-02-2026 06:00", "0.5"),
        ("03-02-2026 06:00", "0")]))
    assert list(parsed["depth_m"]) == [13.057, -0.5, 0.0]
    assert str(parsed["depth_m"].iloc[2]) == "0.0"
    assert parsed["measured_at"].iloc[0] == pd.Timestamp("2026-02-01 06:00")  # day first
    assert rejected.empty


@pytest.mark.parametrize("stamp,value,reason", [
    ("2026-02-01 06:00", "-1", v.BAD_TIMESTAMP),
    ("31-02-2026 06:00", "-1", v.BAD_TIMESTAMP),
    ("1-2-2026 06:00", "-1", v.BAD_TIMESTAMP),
    ("01-02-2026 24:00", "-1", v.BAD_TIMESTAMP),
    ("", "-1", v.BAD_TIMESTAMP),
    ("01-02-2026 06:00", "", v.NON_NUMERIC),
    ("01-02-2026 06:00", "-", v.NON_NUMERIC),
    ("01-02-2026 06:00", "nan", v.NON_NUMERIC),
    ("01-02-2026 06:00", "inf", v.NON_NUMERIC),
    ("01-02-2026 06:00", "-1_000", v.NON_NUMERIC),
    ("01-02-2026 06:00", "-1,5", v.NON_NUMERIC),
    ("01-02-2026 06:00", "1000", v.SENTINEL),
    ("01-02-2026 06:00", "-2800000", v.SENTINEL),
])
def test_hard_invalid_rows(stamp, value, reason):
    parsed, rejected = v.parse_rows(source_rows([(stamp, value)]))
    assert parsed.empty
    assert list(rejected["reject_reason"]) == [reason]


def test_just_below_sentinel_is_kept_as_suspect():
    parsed, rejected = v.parse_rows(source_rows([("01-02-2026 06:00", "-999.999")]))
    assert rejected.empty and parsed["depth_m"].iloc[0] == 999.999


def test_incomplete_row_is_hard_invalid_even_if_fields_parse():
    parsed, rejected = v.parse_rows(source_rows([("01-02-2026 06:00", "-1", True)]))
    assert parsed.empty and list(rejected["reject_reason"]) == [v.INCOMPLETE_ROW]


def test_short_source_row_is_detected_by_the_loader(tmp_path):
    full = row(1)
    path = write_csv(tmp_path / "a.csv", [full, full.rsplit(",", 1)[0], row(3, value="")])
    stats = LoadStats()
    rows = pd.concat([c.rows for c in iter_chunks(path, stats)], ignore_index=True)
    assert list(rows["incomplete"]) == [False, True, False]
    assert stats.rows_incomplete == 1
    _, rejected = v.parse_rows(rows)
    assert list(rejected["reject_reason"]) == [v.INCOMPLETE_ROW, v.NON_NUMERIC]


def collapse(entries):
    parsed, _ = v.parse_rows(source_rows(entries))
    return v.collapse_duplicates(parsed)


def test_duplicates_within_tolerance_collapse():
    out, conflicts, counts = collapse([("01-02-2026 06:00", "-10.000"),
                                       ("01-02-2026 06:00", "-10.010"),
                                       ("01-02-2026 12:00", "-11")])
    assert len(out) == 2 and conflicts.empty and not out["conflicting"].any()
    assert out.sort_values("measured_at")["depth_m"].iloc[0] == pytest.approx(10.005)
    assert counts["duplicate_groups"] == 1 and counts["duplicate_rows_removed"] == 1


def test_conflicting_duplicates_keep_median_and_are_flagged():
    out, conflicts, counts = collapse([("01-02-2026 06:00", "-10"),
                                       ("01-02-2026 06:00", "-10.02"),
                                       ("01-02-2026 06:00", "-30")])
    assert out["depth_m"].tolist() == [10.02] and out["conflicting"].tolist() == [True]
    assert conflicts[["n_rows", "min_depth_m", "max_depth_m"]].values.tolist() == [[3, 10, 30]]
    assert counts["conflicting_groups"] == 1 and counts["conflicting_rows"] == 3
    assert flags(out) == [v.CONFLICTING]


def test_newer_snapshot_wins():
    older = readings([("2026-01-01 00:00", 10), ("2026-01-01 06:00", 11)])
    newer = readings([("2026-01-01 06:00", 15), ("2026-01-01 12:00", 12)])
    merged, counts = v.merge_snapshots([older, newer])
    assert merged["depth_m"].tolist() == [10, 15, 12]
    assert counts == {"overlapping_keys": 1, "revised_keys": 1}


def test_range_rules_and_boundaries():
    frame = readings([("2026-01-01", -0.1), ("2026-01-03", 0.0), ("2026-01-05", 0.001),
                      ("2026-01-07", 100.0), ("2026-01-09", 100.001)])
    assert flags(frame) == [v.AT_OR_ABOVE_GROUND, v.AT_OR_ABOVE_GROUND, v.OK, v.OK,
                            v.DEPTH_RANGE]


def test_jump_is_strictly_more_than_the_threshold():
    base = [("2026-01-01 00:00", 10)]
    assert flags(readings(base + [("2026-01-01 06:00", 15)]))[-1] == v.OK
    assert flags(readings(base + [("2026-01-01 06:00", 15.001)]))[-1] == v.JUMP
    assert flags(readings(base + [("2026-01-01 06:00", 4.999)]))[-1] == v.JUMP


def test_jump_window_is_24_hours_inclusive_and_excludes_the_reading_itself():
    inside = readings([("2026-01-01 00:00", 10), ("2026-01-02 00:00", 40)])
    outside = readings([("2026-01-01 00:00", 10), ("2026-01-02 00:01", 40)])
    assert flags(inside) == [v.OK, v.JUMP]
    assert flags(outside) == [v.OK, v.OK]  # no earlier reading in the window


def test_single_spike_does_not_flag_the_following_reading():
    frame = readings([("2026-01-01 00:00", 10), ("2026-01-01 06:00", 10),
                      ("2026-01-01 12:00", 40), ("2026-01-01 18:00", 10)])
    assert flags(frame) == [v.OK, v.OK, v.JUMP, v.OK]


def test_real_step_change_is_accepted_after_it_dominates_the_window():
    times = pd.date_range("2026-01-01", periods=10, freq="6h")
    frame = readings(list(zip(times, [10] * 4 + [20] * 6)))
    result = flags(frame)
    assert result[4] == v.JUMP and result[-1] == v.OK
    assert result.count(v.JUMP) < 6


def test_flagged_out_of_range_readings_do_not_enter_the_reference():
    frame = readings([("2026-01-01 00:00", 500), ("2026-01-01 06:00", -1),
                      ("2026-01-01 12:00", 10)])
    result = v.flag_readings(frame)
    assert result["quality_flag"].tolist()[-1] == v.OK
    assert pd.isna(result["trailing_median_m"].iloc[-1])


def test_stations_do_not_share_a_reference():
    frame = pd.concat([readings([("2026-01-01 00:00", 10)], "st_a"),
                       readings([("2026-01-01 06:00", 80)], "st_b")], ignore_index=True)
    assert flags(frame) == [v.OK, v.OK]


def test_flags_use_only_the_past():
    times = pd.date_range("2026-01-01", periods=12, freq="6h")
    full = readings(list(zip(times, [10, 10, 30, 10, 11, 25, 26, 25, 24, 5, 5, 5])))
    complete = v.flag_readings(full)
    for cut in range(1, len(full)):
        partial = v.flag_readings(full.iloc[:cut])
        assert partial["quality_flag"].tolist() == complete["quality_flag"].tolist()[:cut]


def test_input_order_does_not_matter():
    frame = readings([("2026-01-01 06:00", 40), ("2026-01-01 00:00", 10)])
    assert flags(frame) == [v.OK, v.JUMP]


def test_duplicate_keys_are_refused():
    with pytest.raises(ValueError):
        v.flag_readings(readings([("2026-01-01", 1), ("2026-01-01", 2)]))


def test_no_value_is_ever_invented():
    frame = readings([("2026-01-01 00:00", 10), ("2026-01-05 00:00", 12)])
    result = v.flag_readings(frame)
    assert len(result) == 2 and result["depth_m"].tolist() == [10, 12]
