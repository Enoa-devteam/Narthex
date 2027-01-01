"""Negative control. Run in an isolated environment with libzim 4.1.0."""

import runpy
from importlib.metadata import version
from pathlib import Path

if version("libzim") != "4.1.0":
    raise SystemExit("Expected libzim 4.1.0")
probe = Path(__file__).resolve().parents[1] / "src/zim_pro/library/compat.py"
try:
    runpy.run_path(str(probe))["check_search_api"]()
except RuntimeError as exc:
    if "getResults" not in str(exc):
        raise
    print("Detected incompatible binding:", exc)
else:
    raise SystemExit("Expected missing getResults")
