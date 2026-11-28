"""Data directory settings. Reads path settings only; never credentials.

Order for each setting: process environment, then ``ml/.env``, then default.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = REPO_ROOT / "ml" / ".env"
DATA_VARIABLE = "HYDROPULSE_DATA_DIR"
RAW_VARIABLE = "HYDROPULSE_RAW_DIR"
DOWNLOAD_VARIABLE = "HYDROPULSE_DOWNLOAD_DIR"


class ConfigError(ValueError):
    """The data directories are missing or unsafe."""


@dataclass(frozen=True)
class DataDirs:
    raw: Path
    download: Path
    rainfall: Path
    manifests: Path


def overlaps(a: Path, b: Path) -> bool:
    return a == b or a in b.parents or b in a.parents


def load(env_file: Path = ENV_FILE, environ: dict | None = None) -> DataDirs:
    environ = os.environ if environ is None else environ
    settings = (dotenv_values(env_file, encoding="utf-8-sig", interpolate=False)
                if env_file.is_file() else {})

    def value(name: str) -> str | None:
        return environ.get(name) or settings.get(name)

    data = value(DATA_VARIABLE)
    if not data:
        raise ConfigError(f"{DATA_VARIABLE} is not set")
    data_dir = Path(data)
    raw = Path(value(RAW_VARIABLE) or REPO_ROOT / "ml" / "data" / "raw")
    download = Path(value(DOWNLOAD_VARIABLE) or data_dir / "snapshots")
    dirs = DataDirs(raw.resolve(), download.resolve(), (data_dir / "rainfall").resolve(),
                    (data_dir / "manifests").resolve())
    if not Path(data).is_absolute():
        raise ConfigError(f"{DATA_VARIABLE} must be an absolute path")
    for name in ("download", "rainfall", "manifests"):
        if overlaps(getattr(dirs, name), dirs.raw):
            raise ConfigError(f"{name} directory must not overlap the original datasets")
    return dirs
