"""Make the ML package (``ml/hydropulse_ml``) importable from the backend."""

import sys
from pathlib import Path

ML_ROOT = Path(__file__).resolve().parents[2] / "ml"
if str(ML_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_ROOT))
