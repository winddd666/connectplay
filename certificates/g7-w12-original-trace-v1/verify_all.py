#!/usr/bin/env python3
"""Verify the nine published packages offline; no pip installs or source data."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent / "other-rooted-lines"
PACKAGES = (
    ("diagonal-twelve", "check.py"), ("diagonal-sevenths", "check.py"),
    ("linear-four", "check.py"), ("one-signal", "check.py"),
    ("nested-bridge", "check.py"), ("relay10-nested", "check.py"),
    ("plane-two-load", "check.py"), ("plane-five-flank", "check.py"),
    ("ear-chain", "rules.py"), ("ear-chain", "geometry.py"),
)

def main():
    if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
        raise SystemExit("Disable -O and PYTHONOPTIMIZE; the verifiers use assertions.")
    if sys.version_info < (3, 10) or not shutil.which("c++"):
        raise SystemExit("Python 3.10+ and a system C++17 compiler (c++) are required.")
    for i, (name, script) in enumerate(PACKAGES, 1):
        print(f"[{i}/{len(PACKAGES)}] {name}/{script}", flush=True)
        t = time.monotonic()
        result = subprocess.run([sys.executable, "-B", script], cwd=HERE / name)
        if result.returncode:
            raise SystemExit(f"FAIL: {name}/{script} ({result.returncode})")
        print(f"PASS {time.monotonic()-t:.2f}s", flush=True)
    print(f"{len(PACKAGES)}/{len(PACKAGES)} PASS across 9 packages", flush=True)

if __name__ == "__main__":
    main()
