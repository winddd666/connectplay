"""Run strict anchored compensation with null initial incumbents and checked controls."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import monotonic

from tools.prepare_anchored_coverage import read_bound, write_record
from tools.run_anchored_coverage import coverage_transition


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1])
    parser.add_argument("--seconds", type=float, default=900)
    parser.add_argument("--control-seconds", type=float, default=60)
    parser.add_argument("--max-states", type=int, default=10_000_000)
    parser.add_argument("--max-rounds", type=int, default=100_000)
    parser.add_argument("--local-seconds", type=float, default=60)
    parser.add_argument("--process-timeout", type=float, default=120)
    parser.add_argument("--attack-source", type=Path, action="append", default=[])
    parser.add_argument("--minimum-free-gib", type=float, default=8)
    parser.add_argument("--require-unresolved", action="store_true",
                        help="short acceptance: real oracle calls and a saved null incumbent")
    args = parser.parse_args()
    if (args.output.exists() or not 1 <= args.workers <= 4 or args.seconds <= 0
            or args.control_seconds <= 0 or len(set(args.seeds)) != len(args.seeds)
            or args.max_states < 1 or args.max_rounds < 1 or args.minimum_free_gib < 0):
        parser.error("new output, 1..4 workers, distinct seeds and positive limits required")
    matrix, matrix_sha = read_bound(args.matrix)
    if matrix["schema"] != "connectplay-anchored-coverage-matrix-v1":
        raise ValueError("wrong anchored matrix")
    input_root = args.matrix.resolve().parent
    native = args.native.resolve(strict=True)
    library = input_root / matrix["old_library"]["path"]
    read_bound(library, matrix["old_library"]["sha256"])
    for row in matrix["cases"]:
        if row["strict_preflight_status"] != "constraint_relaxation_sat":
            raise ValueError("strict queue requires a stored necessary SAT preflight")
        for descriptor in row["files"].values():
            read_bound(input_root / row["name"] / descriptor["path"], descriptor["sha256"])
    args.output.mkdir(parents=True)
    scratch = args.output.resolve() / "tmp"
    scratch.mkdir()
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "CUDA_VISIBLE_DEVICES": "",
           "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "TMPDIR": str(scratch)}
    manifest = {"schema": "connectplay-strict-anchor-batch-v1", "matrix_sha256": matrix_sha,
                "native_sha256": hashlib.sha256(native.read_bytes()).hexdigest(),
                "arguments": {key: str(value) if isinstance(value, Path) else value
                              for key, value in vars(args).items() if key != "attack_source"},
                "attack_sources": [{"path": str(path), "sha256": hashlib.sha256(
                    path.read_bytes()).hexdigest()} for path in args.attack_source],
                "initial_certificates": None, "initial_coverage": None,
                "scope": "fixed old declared policy, stated period, all physical B union G lines"}
    write_record(args.output / "configuration.json", manifest)
    started = monotonic()

    def run_stage(row, seed):
        label = "control" if seed is None else f"random-{seed}"
        directory = args.output / row["name"] / label
        directory.parent.mkdir(parents=True, exist_ok=True)
        root = input_root / row["name"]
        parent = root / row["files"]["parent"]["path"]
        constraints = root / row["files"]["compensation"]["path"]
        if shutil.disk_usage(args.output).free < args.minimum_free_gib * 2**30:
            return {"name": row["name"], "stage": label, "status": "disk_resource_stop"}
        command = [sys.executable, "tools/search_joint_coverage.py", str(parent), str(directory),
                   "--native", str(native), "--oracle", "residual", "--no-initial",
                   "--constraints", str(constraints), "--defense-source", str(library),
                   "--seconds", str(args.control_seconds if seed is None else args.seconds),
                   "--max-states", str(args.max_states), "--max-rounds", str(args.max_rounds),
                   "--local-seconds", str(args.local_seconds),
                   "--process-timeout", str(args.process_timeout),
                   "--candidate-mode", "improve", "--exclude-setup-time"]
        if seed is None:
            command.append("--library-only")
        else:
            command.extend(("--seed", str(seed)))
            if not args.require_unresolved:
                command.append("--skip-unresolved")
            for source in args.attack_source:
                command.extend(("--attack-source", str(source.resolve())))
        with (directory.parent / f"{label}.log").open("x") as log:
            completed = subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT,
                                       check=False)
        if completed.returncode:
            raise RuntimeError(f"{row['name']}/{label} exited {completed.returncode}")
        summary = json.loads((directory / "summary.json").read_text())
        result, digest = read_bound(directory / "result.json.gz", summary["sha256"])
        declared, _ = read_bound(constraints, row["files"]["compensation"]["sha256"])
        if result["constraints"] != declared:
            raise ValueError("search changed strict physical obligations or fixed certificate")
        config = json.loads((directory / "config.json").read_text())
        if config["baseline_certificates"] is not None or config["baseline_coverage"] is not None:
            raise ValueError("strict search began with an inadmissible initial incumbent")
        obligations, _ = read_bound(root / row["files"]["obligations"]["path"],
                                    row["files"]["obligations"]["sha256"])
        transition = coverage_transition(result, obligations, digest)
        if transition["has_feasible_incumbent"]:
            if transition["missing_baseline_lines"] or transition["remaining_losses"]:
                raise ValueError("strict incumbent failed to preserve all physical B union G lines")
        elif result["coverage"] is not None:
            raise ValueError("null incumbent has a false coverage count")
        write_record(directory / "coverage-transition.json", transition)
        if (seed is not None and args.require_unresolved
                and (result["certificates"] is not None or result["coverage"] is not None
                     or summary["local_calls"] < 1 or not result["unresolved"])):
            raise ValueError("short control did not exercise saved unresolved strict synthesis")
        return {"name": row["name"], "stage": label, "summary": summary,
                "initial_incumbent_checked_null": True,
                "strict_obligations_checked": True,
                "has_feasible_incumbent": transition["has_feasible_incumbent"]}

    completed = []
    failed = False
    with (args.output / "events.jsonl").open("x", buffering=1) as events:
        for phase in ("control", "search"):
            jobs = [(row, None) for row in matrix["cases"]] if phase == "control" else [
                (row, seed) for row in matrix["cases"] for seed in args.seeds]
            with ThreadPoolExecutor(max_workers=args.workers) as pool:
                futures = {pool.submit(run_stage, row, seed): (row["name"], seed)
                           for row, seed in jobs}
                for future in as_completed(futures):
                    try:
                        result = future.result()
                    except Exception as error:
                        failed = True
                        result = {"job": futures[future], "status": "stage_failure",
                                  "error": str(error)}
                    completed.append(result)
                    events.write(json.dumps(result, separators=(",", ":")) + "\n")
                    print(json.dumps(result, separators=(",", ":")), flush=True)
            if failed:
                break
    write_record(args.output / "batch.json", {**manifest, "results": completed,
                                              "seconds": round(monotonic() - started, 3),
                                              "successful": not failed})
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
