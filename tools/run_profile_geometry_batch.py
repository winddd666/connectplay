"""Run the explicit 24 profile tasks and cold replays under the existing guard."""

import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic, time

from check_profile_geometry_controls import run as run_controls


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def main():
    root = Path.cwd().resolve()
    if root != Path(__file__).resolve().parents[1] or not root.is_relative_to("/home/amax/xzq"):
        raise ValueError("profile batch must run in its new frozen xzq directory")
    matrix = json.loads((root / "matrix.json").read_bytes())
    manifest = json.loads((root / "source-manifest.json").read_bytes())
    manifest_sha = digest(root / "source-manifest.json")
    guard = json.loads((root / "guard-config.json").read_bytes())
    if not any(row["identity"]["session"] == os.getsid(0) for row in guard["jobs"]):
        raise ValueError("profile batch is outside its registered guarded session")
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) != 4 or not set(cpus) <= set(range(40, 48)):
        raise ValueError("four measured idle CPUs from the assigned set are required")

    def unchanged():
        if digest(root / "source-manifest.json") != manifest_sha:
            raise ValueError("frozen profile manifest changed")
        for name, row in manifest["files"].items():
            raw = (root / name).read_bytes()
            if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
                raise ValueError("frozen profile source or input changed: " + name)

    unchanged()
    if time() + 900 >= 1788654600:
        raise ValueError("insufficient time to finish before the assigned 08:30 cutoff")
    output = root / "results"
    output.mkdir()
    started = monotonic()
    control = run_controls(root)
    write(output / "runtime-controls.json", control)
    print(json.dumps({"runtime_controls": control}), flush=True)

    def worker(worker_index):
        rows = []
        for entry in matrix["profiles"][worker_index::4]:
            index = entry["profile_id"]
            destination = output / f"profile-{index:03d}"
            destination.mkdir()
            result_path = destination / "result.json.gz"
            replay_path = destination / "verification.json"
            common = ["taskset", "-c", str(cpus[worker_index]), sys.executable,
                      str(root / "tools/run_profile_geometry.py"),
                      "--matrix", str(root / "matrix.json"),
                      "--profile", str(index)]
            lifecycle = {"profile_id": index, "cpu": cpus[worker_index], "status": "unknown",
                         "cases": [], "positive_global_defense_claimed": False}
            for stage, suffix in (("search", ["--output", str(result_path)]),
                                  ("verify", ["--verify", str(result_path),
                                              "--output", str(replay_path)])):
                before = monotonic()
                with (destination / f"{stage}.log").open("x") as log:
                    process = subprocess.Popen(common + suffix, cwd=root, stdout=log,
                        stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
                    timeout = False
                    try:
                        process.wait(timeout=matrix["per_profile_stage_seconds"])
                    except subprocess.TimeoutExpired:
                        timeout = True
                        process.kill()
                        process.wait()
                lifecycle[stage] = {"exit_code": process.returncode, "timeout": timeout,
                                    "seconds": monotonic() - before}
                if timeout or process.returncode != 0:
                    break
            if replay_path.exists() and lifecycle.get("verify", {}).get("exit_code") == 0:
                replay = json.loads(replay_path.read_bytes())
                if replay["verified"] is not True or replay["result_sha256"] != digest(result_path):
                    raise ValueError("cold profile replay did not bind its exact output")
                lifecycle.update(status="verified", cases=replay["cases"],
                                 result_sha256=digest(result_path),
                                 replay_sha256=digest(replay_path))
            write(destination / "lifecycle.json", lifecycle)
            rows.append(lifecycle)
            print(json.dumps(lifecycle), flush=True)
        return rows

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = [row for group in pool.map(worker, range(4)) for row in group]
    unchanged()
    rows.sort(key=lambda row: row["profile_id"])
    cases = [case for row in rows for case in row["cases"]]
    write(output / "batch.json", {"planned_profiles": 24, "planned_cases": 192,
        "verified_profiles": sum(row["status"] == "verified" for row in rows),
        "verified_cases": len(cases), "profiles": rows, "seconds": monotonic() - started,
        "source_manifest_sha256": manifest_sha, "positive_global_defense_claimed": False,
        "finite_failures_do_not_exclude_larger_periods": True})


if __name__ == "__main__":
    main()
