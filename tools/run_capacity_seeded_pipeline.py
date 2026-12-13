"""Guarded preparation, native controls, then the two capacity89 second-batch questions."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from time import monotonic

from tools.prepare_anchored_coverage import read_bound, write_record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_binding", type=Path)
    parser.add_argument("--binding-sha256", required=True)
    parser.add_argument("--native", type=Path, required=True)
    args = parser.parse_args()
    root = Path.cwd()
    guard, guard_sha = read_bound(root / "guard-config.json")
    if not any(job["identity"]["session"] == os.getsid(0) for job in guard["jobs"]):
        raise ValueError("seeded capacity pipeline is outside the registered guard session")
    binding, binding_sha = read_bound(args.input_binding, args.binding_sha256)
    for entry in [binding["matrix"], *binding["results"]]:
        read_bound(Path(entry["path"]), entry["sha256"])
    write_record(root / "pipeline-binding.json", {
        "input_binding_sha256": binding_sha, "guard_config_sha256": guard_sha,
        "pid": os.getpid(), "session": os.getsid(0),
        "cpu_affinity": sorted(os.sched_getaffinity(0))})
    started = monotonic()

    def stage(name, command, timeout):
        with (root / (name + ".log")).open("x") as log:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT,
                                    timeout=timeout, check=False)
        if result.returncode:
            raise RuntimeError(f"guarded {name} failed with exit {result.returncode}")

    stage("native-controls", [sys.executable, "-m", "tools.run_local_capacity_batch",
          binding["matrix"]["path"], str(root / "native-controls"), "--matrix-sha256",
          binding["matrix"]["sha256"], "--native", str(args.native), "--controls-only"], 120)
    stage("prepare", [sys.executable, "-m", "tools.prepare_capacity_primitives",
          str(args.input_binding), str(root / "prepared-v2"), "--binding-sha256", binding_sha,
          "--seconds", "300"], 600)
    prepared, matrix_sha = read_bound(root / "prepared-v2/matrix.json")
    stage("search", [sys.executable, "-m", "tools.run_local_capacity_batch",
          str(root / "prepared-v2/matrix.json"), str(root / "results"), "--matrix-sha256",
          matrix_sha, "--native", str(args.native), "--workers", "2", "--seconds", "1200",
          "--verification-seconds", "600", "--initial-phase", "--checkpoint-seconds", "30",
          "--allow-proof-preflights"], 2400)
    batch, batch_sha = read_bound(root / "results/batch.json")
    report = {"schema": "connectplay-capacity-seeded-pipeline-v2",
              "successful": batch["successful"],
              "matrix_sha256": matrix_sha, "batch_sha256": batch_sha,
              "preparation": prepared["preparation"],
              "seconds": round(monotonic() - started, 3)}
    write_record(root / "pipeline-exit.json", report)
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
