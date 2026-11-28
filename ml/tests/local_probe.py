"""Run the local-only pipeline in a fresh interpreter under the network guard.

Usage: python local_probe.py <raw_dir> <artifacts_root>
"""

import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

import guards  # noqa: E402
from local_probe_constants import FORBIDDEN_MODULES  # noqa: E402

raw, artifacts = Path(sys.argv[1]), Path(sys.argv[2])
guard = guards.NetworkGuard()
with guards.active(guard):
    from hydropulse_ml.local_run import run

    manifest = run(raw, artifacts / "probe", artifacts_root=artifacts)
loaded = sorted(m for m in sys.modules if m.split(".")[0] in FORBIDDEN_MODULES)
print(json.dumps({"stations": manifest["stations"], "violations": guard.violations,
                  "forbidden_modules": loaded}))
