"""Verify DB-01's proposed inventory against a supplied authoritative Schema.md."""
import argparse
from pathlib import Path
import re

parser = argparse.ArgumentParser()
parser.add_argument("schema", type=Path)
args = parser.parse_args()
schema = args.schema.read_text(encoding="utf-8")
draft = (Path(__file__).resolve().parents[1] / "contracts/CT-10-draft.txt").read_text(encoding="utf-8")
for section in (1, 2, 3, 4, 5, 6, 7, 8, 15):
    heading = rf"^### 3\.{section} .*?(?=^### |^## |\Z)"
    original = re.search(heading, schema, re.MULTILINE | re.DOTALL)
    if original is None or original.group().strip() not in draft:
        raise SystemExit(f"CT-10 proposal differs from Schema section 3.{section}")
print("All nine observation and ingestion sections match the provided schema.")
