from pathlib import Path
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
CHECKS = ("eight-shells", "six-free-twelve")
if __name__ == "__main__":
    if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
        raise SystemExit("Disable -O and PYTHONOPTIMIZE: these verifiers use assertions.")
    for i, folder in enumerate(CHECKS, 1):
        print(f"[{i}/{len(CHECKS)}] {folder}/check.py", flush=True)
        subprocess.run([sys.executable, "-B", "check.py"], cwd=HERE / folder, check=True)
    print(f"{len(CHECKS)}/{len(CHECKS)} PASS", flush=True)
