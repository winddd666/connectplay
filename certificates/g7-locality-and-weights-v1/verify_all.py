from pathlib import Path
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
CHECKS = (("two-exact","check.py"), ("two-exact","four.py"), ("radius-rays","check.py"), ("t8-seven","check.py"))
if __name__ == "__main__":
    if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
        raise SystemExit("Disable -O and PYTHONOPTIMIZE: the verifiers use assertions.")
    for i, (folder, script) in enumerate(CHECKS, 1):
        print(f"[{i}/{len(CHECKS)}] {folder}/{script}", flush=True)
        subprocess.run([sys.executable, "-B", "-u", script], cwd=HERE / folder, check=True)
    print(f"{len(CHECKS)}/{len(CHECKS)} PASS", flush=True)
