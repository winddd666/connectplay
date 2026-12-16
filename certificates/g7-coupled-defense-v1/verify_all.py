from pathlib import Path
import os
import subprocess
import sys

HEADING = Path(__file__).resolve().parent
TESTS = (
    ("light-ports", "check.py"),
    ("delayed-es", "verify.py"),
    ("plane-eight-budget", "check.py"),
)
if __name__ == "__main__":
    if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
        raise SystemExit("Disable -O and PYTHONOPTIMIZE: these verifiers use assertions.")
    for i, (folder, script) in enumerate(TESTS, 1):
        print(f"[{i}/{len(TESTS)}] {folder}/{script}", flush=True)
        subprocess.run([sys.executable, "-B", script], cwd=HEADING / folder, check=True)
    print(f"{len(TESTS)}/{len(TESTS)} PASS", flush=True)
