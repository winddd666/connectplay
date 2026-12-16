from pathlib import Path
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
CHECKS = (("linear-below-31","check.py"), ("diagonal-cascade","check.py"), ("opening-reserve","check.py"), ("two-open-moves","verify.py"), ("short-pulse","check.py"), ("diagonal-relay","check.py"), ("diagonal-fan","check.py"))
if __name__ == "__main__":
    if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
        raise SystemExit("Disable -O and PYTHONOPTIMIZE: the verifiers use assertions.")
    for i, (folder, script) in enumerate(CHECKS, 1):
        print(f"[{i}/{len(CHECKS)}] {folder}/{script}", flush=True)
        subprocess.run([sys.executable, "-B", "-u", script], cwd=HERE / folder, check=True)
    print(f"{len(CHECKS)}/{len(CHECKS)} PASS", flush=True)
