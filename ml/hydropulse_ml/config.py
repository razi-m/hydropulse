"""Local paths. Reads only the HYDROPULSE_RAW_DIR path setting; never credentials."""

import os
from pathlib import Path

from dotenv import dotenv_values

ML_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ML_ROOT.parent
ARTIFACTS_ROOT = ML_ROOT / "artifacts"
RAW_DIR_VARIABLE = "HYDROPULSE_RAW_DIR"


def raw_dir(env_file: Path = ML_ROOT / ".env") -> Path:
    """Original datasets directory (read-only).

    Order: process environment, then ``ml/.env``, then ``ml/data/raw``.
    Relative values are resolved against the repository root.
    """
    value = os.environ.get(RAW_DIR_VARIABLE)
    if not value and env_file.is_file():
        settings = dotenv_values(env_file, encoding="utf-8-sig", interpolate=False)
        value = settings.get(RAW_DIR_VARIABLE)
    path = Path(value) if value else ML_ROOT / "data" / "raw"
    if not path.is_absolute():
        path = REPO_ROOT / path
    return path.resolve()
