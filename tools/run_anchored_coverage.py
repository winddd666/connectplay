"""Run bounded fixed-policy controls and synthesis cases from a frozen matrix."""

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

from connectplay.block_coverage import physical_lines, verify_partial
from connectplay.block_grouped import decode_tiling
from tools.prepare_anchored_coverage import _covering_parts, read_bound, write_record


def coverage_transition(result, obligations, digest):
    """Record actual responsible block intersections, bound to the checked result."""
    if result["certificates"] is None:
        return {"source_result_sha256": digest, "has_feasible_incumbent": False}
    lines = physical_lines(decode_tiling(result["tiling"]), result["k"], result["certificates"])
    covered = {index for index, line in enumerate(lines) if line["covered"]}
    baseline = set(obligations["baseline_covered_lines"])
    gained, lost = set(obligations["gained_lines"]), set(obligations["lost_lines"])
    if len(covered) != result["coverage"]["covered"] or not gained <= covered:
        raise ValueError("result physical coverage changed or failed to retain declared gains")
    return {"source_result_sha256": digest, "has_feasible_incumbent": True,
            "constraints_sha256": result["constraints_sha256"],
            "covered_lines": sorted(covered), "retained_gains": sorted(gained & covered),
            "recovered_losses": sorted(lost & covered), "remaining_losses": sorted(lost - covered),
            "new_gains_from_baseline": sorted(covered - baseline),
            "missing_baseline_lines": sorted(baseline - covered),
            "lines": [{"index": index, **lines[index],
                       "covering_parts": _covering_parts(lines[index], result["certificates"])}
                      for index in sorted(gained | lost)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--seconds", type=float, default=600)
    parser.add_argument("--control-seconds", type=float, default=60)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--max-rounds", type=int, default=100_000)
    parser.add_argument("--local-seconds", type=float, default=30)
    parser.add_argument("--process-timeout", type=float, default=120)
    parser.add_argument("--mode", choices=("compensation", "gain", "both"), default="gain")
    parser.add_argument("--attack-source", type=Path, action="append", default=[])
    parser.add_argument("--minimum-free-gib", type=float, default=8)
    parser.add_argument("--case", action="append", default=[])
    args = parser.parse_args()
    if (args.output.exists() or not 1 <= args.workers <= 32 or args.seconds <= 0
            or args.control_seconds <= 0 or args.minimum_free_gib < 0):
        parser.error("new output, 1..32 workers and positive budgets are required")
    matrix, matrix_sha = read_bound(args.matrix)
    if matrix.get("schema") != "connectplay-anchored-coverage-matrix-v1":
        raise ValueError("wrong anchored matrix schema")
    input_root = args.matrix.resolve().parent
    native = args.native.resolve(strict=True)
    library = input_root / matrix["old_library"]["path"]
    read_bound(library, matrix["old_library"]["sha256"])
    cases = matrix["cases"]
    if args.case:
        wanted = set(args.case)
        cases = [row for row in cases if row["name"] in wanted]
        if {row["name"] for row in cases} != wanted:
            raise ValueError("requested case is absent from frozen matrix")
    for row in cases:
        for descriptor in row["files"].values():
            read_bound(input_root / row["name"] / descriptor["path"], descriptor["sha256"])
    args.output.mkdir(parents=True)
    scratch = args.output.resolve() / "tmp"
    scratch.mkdir()
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "CUDA_VISIBLE_DEVICES": "",
           "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "TMPDIR": str(scratch)}
    manifest = {"schema": "connectplay-anchored-campaign-v1", "matrix_sha256": matrix_sha,
                "native_sha256": hashlib.sha256(native.read_bytes()).hexdigest(),
                "arguments": {key: str(value) if isinstance(value, Path) else value
                              for key, value in vars(args).items()
                              if key != "attack_source"},
                "attack_sources": [{"path": str(path), "sha256": hashlib.sha256(
                    path.read_bytes()).hexdigest()} for path in args.attack_source],
                "cases": [{"name": row["name"], "baseline_covered": row["baseline_covered"],
                           "anchored_covered": row["anchored_covered"], "total": row["total"]}
                          for row in cases]}
    write_record(args.output / "configuration.json", manifest)
    started = monotonic()

    def run_case(row):
        directory = args.output / row["name"]
        directory.mkdir()
        parent = input_root / row["name"] / row["files"]["parent"]["path"]
        descriptor = row["files"]["obligations"]
        obligations, _ = read_bound(input_root / row["name"] / descriptor["path"],
                                    descriptor["sha256"])
        modes = ["control", *(('compensation', 'gain') if args.mode == "both" else (args.mode,))]
        summaries = {}
        for mode in modes:
            if mode == "compensation" and row.get("strict_preflight_status") == "infeasible":
                descriptor = row["files"]["strict_preflight"]
                preflight, _ = read_bound(input_root / row["name"] / descriptor["path"],
                                          descriptor["sha256"])
                descriptor = row["files"]["compensation"]
                declared, _ = read_bound(input_root / row["name"] / descriptor["path"],
                                         descriptor["sha256"])
                verify_partial(preflight)
                if (preflight["status"] != "infeasible"
                        or preflight["constraints"] != declared):
                    raise ValueError("strict preflight does not certify the declared problem")
                summaries[mode] = {"status": "infeasible", "covered": None, "local_calls": 0,
                                   "basis": "checked frozen strict_preflight, no new computation"}
                continue
            if shutil.disk_usage(args.output).free < args.minimum_free_gib * 2**30:
                summaries[mode] = {"status": "disk_resource_stop"}
                break
            scope = "gain" if mode == "control" else mode
            constraints = input_root / row["name"] / row["files"][scope]["path"]
            command = [sys.executable, "tools/search_joint_coverage.py", str(parent),
                       str(directory / mode), "--native", str(native), "--oracle", "residual",
                       "--constraints", str(constraints), "--defense-source", str(library),
                       "--seconds", str(args.control_seconds if mode == "control"
                                        else args.seconds),
                       "--max-states", str(args.max_states), "--max-rounds", str(args.max_rounds),
                       "--local-seconds", str(args.local_seconds),
                       "--process-timeout", str(args.process_timeout),
                       "--candidate-mode", "improve", "--skip-unresolved", "--exclude-setup-time"]
            if mode == "control":
                command.append("--library-only")
            elif mode == "compensation":
                command.append("--no-initial")
            for source in args.attack_source:
                command.extend(("--attack-source", str(source.resolve())))
            with (directory / f"{mode}.log").open("x") as log:
                completed = subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT,
                                           check=False)
            summary_path = directory / mode / "summary.json"
            summaries[mode] = (json.loads(summary_path.read_text()) if summary_path.exists() else
                               {"status": "process_failure", "exit_code": completed.returncode})
            if completed.returncode:
                summaries[mode]["exit_code"] = completed.returncode
            elif summary_path.exists():
                digest = summaries[mode]["sha256"]
                checked_result, _ = read_bound(directory / mode / "result.json.gz", digest)
                write_record(directory / mode / "coverage-transition.json", coverage_transition(
                    checked_result, obligations, digest))
        control = summaries.get("control", {})
        comparisons = {}
        for mode in ("compensation", "gain"):
            summary = summaries.get(mode, {})
            count = summary.get("covered")
            comparisons[mode] = {
                "above_geometric_baseline": count is not None and count > row["baseline_covered"],
                "above_proved_fixed_library_optimum": (None if count is None
                    or control.get("status") != "library_optimal" else count > control["covered"])}
        result = {"name": row["name"], "summaries": summaries, "comparisons": comparisons}
        write_record(directory / "case-summary.json", result)
        return result

    completed = []
    with ((args.output / "events.jsonl").open("x", buffering=1) as journal,
          ThreadPoolExecutor(max_workers=args.workers) as pool):
        futures = {pool.submit(run_case, row): row["name"] for row in cases}
        for future in as_completed(futures):
            try:
                result = future.result()
            except Exception as error:
                result = {"name": futures[future], "status": "campaign_case_failure",
                          "error": str(error)}
            completed.append(result)
            journal.write(json.dumps(result, separators=(",", ":")) + "\n")
            print(json.dumps(result, separators=(",", ":")), flush=True)
    write_record(args.output / "batch.json", {**manifest, "results": completed,
                                              "seconds": round(monotonic() - started, 3)})


if __name__ == "__main__":
    main()
