from pathlib import Path
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
CHECKS = (
    ("gate-limit", "check.py"),
    ("five-rigidity", "check.py"),
    ("radius-bridge15-wall", "check.py"),
    ("four-free-decoy", "verify.py"),
    ("real-rail", "check.py"),
    ("color-buffer", "check.py"),
    ("radius-bridge15-relay", "check.py"),
)
if __name__ == "__main__":
    if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
        raise SystemExit("Disable -O and PYTHONOPTIMIZE: these verifiers use assertions.")
    for i, (folder, script) in enumerate(CHECKS, 1):
        print(f"[{i}/{len(CHECKS)}] {folder}/{script}", flush=True)
        subprocess.run([sys.executable, "-B", script], cwd=HERE / folder, check=True)
    print(f"{len(CHECKS)}/{len(CHECKS)} PASS", flush=True)
