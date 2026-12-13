"""Two independent extended LP attempts under the existing resource guardian."""

import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def main():
    root = Path.cwd().resolve()
    if root != Path(__file__).resolve().parents[1] or not root.is_relative_to("/home/amax/xzq"):
        raise ValueError("extended pairing batch must run in its frozen xzq root")
    started = monotonic()
    matrix = json.loads((root / "matrix.json").read_bytes())
    manifest = json.loads((root / "source-manifest.json").read_bytes())
    manifest_sha = digest(root / "source-manifest.json")

    def unchanged():
        if digest(root / "source-manifest.json") != manifest_sha:
            raise ValueError("the frozen source manifest changed")
        for name, item in manifest["files"].items():
            if digest(root / name) != item["sha256"]:
                raise ValueError("a frozen source or input changed: " + name)

    unchanged()
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) != 2 or not set(cpus) <= set(range(32, 40)):
        raise ValueError("two currently idle authorized CPUs are required")
    (root / "results").mkdir()
    # This gate runs inside the guardian, in the actual SciPy interpreter.
    # compile() emits no bytecode files and catches dependency-version syntax.
    checked_sources = 0
    for name in manifest["files"]:
        if name.endswith(".py"):
            compile((root / name).read_bytes(), str(root / name), "exec")
            checked_sources += 1
    from fractions import Fraction

    from connectplay.static_pairing_lp import check_dual
    from connectplay.static_pairing_lp_highs import propose

    small = {
        "size": 4,
        "line_count": 3,
        "kinds": [{"line_masks": [3, 5, 6], "residues": [0, 1, 2], "policy_signatures": [0]}],
    }
    control = propose(small, seconds=5, threshold=Fraction(3, 2))
    checked = check_dual(small, control["certificate"])
    if checked["upper_bound"] != [3, 2]:
        raise ValueError("actual runtime fractional control differs")
    write(root / "runtime-acceptance.json", {
        "verified": True, "python": sys.version, "compiled_sources": checked_sources,
        "fractional_odd_cycle_upper_bound": checked["upper_bound"],
        "scipy_version": control["numerical_proposal"]["scipy_version"],
    })

    def run(item):
        index, case = item
        name = f"geometry-{case['geometry_index']:03d}"
        output = root / "results" / name
        command = [
            "taskset",
            "-c",
            str(cpus[index]),
            sys.executable,
            str(root / "tools/solve_static_pairing_lp.py"),
            str(root / case["path"]),
            str(output),
            "--seconds",
            str(matrix["solver_seconds"]),
        ]
        began = monotonic()
        timed_out = False
        with (
            (root / "results" / (name + ".stdout")).open("x") as stdout,
            (root / "results" / (name + ".stderr")).open("x") as stderr,
        ):
            process = subprocess.Popen(
                command, stdout=stdout, stderr=stderr, stdin=subprocess.DEVNULL, cwd=root
            )
            try:
                process.wait(timeout=matrix["case_wall_seconds"])
            except subprocess.TimeoutExpired:
                timed_out = True
                process.kill()
                process.wait()
        record = {
            "geometry_index": case["geometry_index"],
            "cpu": cpus[index],
            "exit_code": process.returncode,
            "timed_out": timed_out,
            "status": "unknown_process_time_limit" if timed_out else "worker_failure",
            "seconds": monotonic() - began,
            "mathematical_exclusion_from_unknown": False,
        }
        result_path = output / "result.json"
        if process.returncode == 0 and result_path.exists():
            result = json.loads(result_path.read_bytes())
            record.update(
                status=result["result"]["status"],
                result_sha256=digest(result_path),
                upper_bound=None
                if result["result"]["certificate"] is None
                else result["result"]["certificate"]["upper_bound"],
            )
            with (
                (root / "results" / (name + "-replay.stdout")).open("x") as stdout,
                (root / "results" / (name + "-replay.stderr")).open("x") as stderr,
            ):
                replay = subprocess.run(
                    [
                        "taskset",
                        "-c",
                        str(cpus[index]),
                        sys.executable,
                        str(root / "tools/verify_static_pairing_lp.py"),
                        str(root / case["path"]),
                        str(result_path),
                        str(output / "verification.json"),
                    ],
                    stdout=stdout,
                    stderr=stderr,
                    stdin=subprocess.DEVNULL,
                    cwd=root,
                    timeout=matrix["replay_wall_seconds"],
                    check=False,
                )
            record["independent_replay_exit_code"] = replay.returncode
            if (output / "verification.json").exists():
                record["independent_replay_sha256"] = digest(output / "verification.json")
        write(root / "results" / (name + "-lifecycle.json"), record)
        print(json.dumps(record), flush=True)
        return record

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, enumerate(matrix["cases"])))
    unchanged()
    write(
        root / "results/batch.json",
        {
            "results": results,
            "seconds": monotonic() - started,
            "planned": len(matrix["cases"]),
            "completed": len(results),
            "source_manifest_sha256": digest(root / "source-manifest.json"),
            "all_static_pairings_included_by_exact_dual": True,
            "unknown_or_loose_bound_is_not_a_positive_construction": True,
        },
    )


if __name__ == "__main__":
    main()
