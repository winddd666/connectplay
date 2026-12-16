from pathlib import Path
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
CHECKS = (
    ("radius-bridge14", "check.py"),
    ("rank3-small-core", "check.py"),
    ("all-k-free", "verify.py"),
    ("short-bridge", "check.py"),
    ("triple-seam", "check.py"),
    ("linear-three-load", "check.py"),
)
if __name__ == "__main__":
    if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
        raise SystemExit("Disable -O and PYTHONOPTIMIZE: these verifiers use assertions.")
    for i, (folder, script) in enumerate(CHECKS, 1):
        print(f"[{i}/{len(CHECKS)}] {folder}/{script}", flush=True)
        subprocess.run([sys.executable, "-B", script], cwd=HERE / folder, check=True)
    print(f"{len(CHECKS)}/{len(CHECKS)} PASS", flush=True)
