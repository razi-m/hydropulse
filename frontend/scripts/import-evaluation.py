"""Extract public retrospective display fields from the accepted M1B report only."""
import argparse
from hashlib import sha256
import json
import re
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("report", type=Path)
parser.add_argument("--check", action="store_true")
args = parser.parse_args()
source = args.report.read_text(encoding="utf-8")

def fields(pattern):
    match = re.search(pattern, source, re.MULTILINE)
    if not match:
        raise ValueError("Unrecognized retrospective report layout: " + pattern)
    return match.groups()

def metric(label):
    return float(fields(r"^\| " + re.escape(label) + r" \| [^|\n]+ \| [^|\n]+ \| \*\*([\d.]+)\*\*")[0])

name, station_id = fields(r"\*\*Station\*\* \| ([^|]+?) \x60(st_[a-f0-9]{12})\x60")
model_id, = fields(r"This report; \x60(mv_[a-f0-9]+)\x60")
day, = fields(r"latest data day, (\d{4}-\d\d-\d\d)")
before, month_day, after = fields(r"\(water rose\): ([\d.]+) m on (\d\d-\d\d) → ([\d.]+) m")
threshold, = fields(r"at most ([\d.]+) was required")
score, = fields(r"Evidence \| Observed (\d+) \(High\); forecast none")
missing, = fields(r"; (\d+) missing in 28 days")
reason, = fields(r'^\| Outcome \| \*\*Failed\*\*: "([^"]+)"')
calibration, minimum = fields(r"Only (\d+) eligible calibration errors \(minimum (\d+)\)")
fields(r"Status \| \x60no_unusual_decline\x60")
sources = re.findall(r"\x60(gwl_[\d_]+\.csv)\x60 \(MD5 \x60([a-f0-9]{32})\x60\)", source)
assert len(sources) == 2
ratio_low, ratio_high = fields(r"90% bootstrap interval of the ratio \| ([\d.]+) – ([\d.]+)")
n_events, = fields(r"Cutoffs followed by a realised unusual decline \| \d+, in (\d+) events")
record = {
    "reportSha256": sha256(source.replace("\r\n", "\n").encode("utf-8")).hexdigest(),
    "kind": "historical-report", "source": "HydroPulse M1B evaluation, sections 5 and 7",
    "snapshots": [{"file": file, "md5": digest} for file, digest in sources],
    "stations": [{"id": station_id, "name": name, "coordinateStatus": "unverified",
        "day": day, "observed": "normal", "forecast": "unavailable", "observedEvidence": int(score),
        "forecastEvidence": None, "missingDays": int(missing), "severity": None,
        "history": [{"day": day[:5] + month_day, "depth": float(before)}, {"day": day, "depth": float(after)}],
        "evaluation": {"model": model_id, "outcome": "failed", "reason": reason,
            "ratioInterval": [float(ratio_low), float(ratio_high)], "observedEvents": int(n_events),
            "ratio": metric("Ratio (below 1 favours XGBoost)"), "threshold": float(threshold),
            "modelMae": metric("MAE XGBoost (m)"), "baselineMae": metric("MAE persistence (m)"),
            "windows": int(metric("Non-overlapping 14-day windows")), "cutoffs": int(metric("Scored")),
            "calibration": int(calibration), "minimum": int(minimum)}}]}
output = Path(__file__).resolve().parents[1] / "src/data/retrospective.json"
serialized = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
if args.check:
    if serialized != output.read_text(encoding="utf-8"):
        raise SystemExit("Historical exhibit differs from report")
else:
    output.write_text(serialized, encoding="utf-8")
