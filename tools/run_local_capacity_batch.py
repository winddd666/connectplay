"""Run native positive/negative/unresolved controls before two bounded capacity questions."""

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import monotonic

from tools.prepare_anchored_coverage import read_bound, write_record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--matrix-sha256", required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--seconds", type=float, default=1200)
    parser.add_argument("--verification-seconds", type=float, default=600)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--initial-phase", action="store_true")
    parser.add_argument("--checkpoint-seconds", type=float, default=0)
    parser.add_argument("--allow-proof-preflights", action="store_true")
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 4:
        parser.error("new output and1..4 workers required")
    matrix, matrix_sha = read_bound(args.matrix, args.matrix_sha256)
    if matrix["schema"] != "connectplay-local-capacity-matrix-v1":
        raise ValueError("wrong capacity matrix")
    base = args.matrix.resolve().parent
    for entry in matrix["files"].values():
        read_bound(base / entry["path"], entry["sha256"])
    for row in [*matrix["controls"], *matrix["cases"]]:
        problem, _ = read_bound(base / row["problem"]["path"], row["problem"]["sha256"])
        if problem["problem_sha256"] != row["problem_sha256"]:
            raise ValueError("matrix and full physical problem identity differ")
    allowed = {"sat", "unsat", "unknown"} if args.allow_proof_preflights else {"sat"}
    if any(row["necessary_preflight"] not in allowed for row in matrix["cases"]):
        raise ValueError("capacity first batch requires explicit necessary SAT preflights")
    args.output.mkdir(parents=True)
    guard_sha = None
    if Path("guard-config.json").is_file():
        guard, guard_sha = read_bound(Path("guard-config.json"))
        if not any(job["identity"]["session"] == os.getsid(0) for job in guard["jobs"]):
            raise ValueError("capacity runner is outside the registered research session")
    configuration = {"schema": "connectplay-local-capacity-batch-v1", "matrix_sha256": matrix_sha,
                     "arguments": {key: str(value) if isinstance(value, Path) else value
                                   for key, value in vars(args).items()},
                     "scope": matrix["scope"], "guard_config_sha256": guard_sha,
                     "cpu_affinity": sorted(os.sched_getaffinity(0))}
    write_record(args.output / "configuration.json", configuration)
    started = monotonic()

    def run(row, control):
        name = "control-" + row["name"] if control else row["name"]
        output = args.output / name
        if not control and row["necessary_preflight"] == "unknown":
            record = {"name": name, "successful": True, "status": "preflight_unknown",
                      "local_calls": 0, "scope": "no oracle or capacity bound claimed"}
            write_record(args.output / (name + "-pending.json"), record)
            return record
        command = [sys.executable, "-m", "tools.search_local_capacity",
                   str(base / row["problem"]["path"]), str(output),
                   "--problem-file-sha256", row["problem"]["sha256"],
                   "--native", str(args.native.resolve()), "--seconds",
                   "10" if control else str(args.seconds), "--verification-seconds",
                   "30" if control else str(args.verification_seconds), "--local-seconds",
                   "2" if control else "45", "--max-states",
                   str(row["max_states"]) if control else "5000000",
                   "--max-rounds", "1000" if control else "100000",
                   "--process-timeout", "120", "--minimize-states", "100000"]
        if not control:
            command.extend(("--initial", str(base / matrix["files"]["initial"]["path"]),
                            "--attack-source", str(base / matrix["files"]["attacks"]["path"]),
                            "--skip-unresolved"))
            command.extend(("--checkpoint-seconds", str(args.checkpoint_seconds)))
            if args.initial_phase:
                command.append("--initial-phase")
        with (args.output / f"{name}.log").open("x") as log:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=False)
        if result.returncode:
            return {"name": name, "successful": False, "exit_code": result.returncode}
        summary, sha = read_bound(output / "summary.json")
        if not summary["independently_verified"]:
            raise ValueError("completed capacity result lacks its separate proof replay")
        if control and (summary["status"] != row["expected_status"]
                        or summary["local_calls"] < 1):
            raise ValueError("native capacity control did not exercise the expected real path")
        if control and row["name"] == "unresolved" and not summary["unresolved_records"]:
            raise ValueError("bounded native unknown did not preserve its exact selection")
        if not control:
            config, _ = read_bound(output / "configuration.json")
            if (config["initial_capacity"]["total"] != 88
                    or config["initial_counts_as_threshold_success"]):
                raise ValueError("known capacity88 was mistaken for capacity89 success")
            if row["necessary_preflight"] == "unsat" and (
                    summary["status"] != "threshold_infeasible" or summary["local_calls"]):
                raise ValueError("replayed-attack UNSAT preflight failed to close without oracle")
        return {"name": name, "successful": True, "summary_sha256": sha, "summary": summary}

    results = []
    with (args.output / "events.jsonl").open("x", buffering=1) as events:
        for control in (True, False):
            if not control and args.controls_only:
                break
            jobs = matrix["controls"] if control else matrix["cases"]
            with ThreadPoolExecutor(max_workers=args.workers) as executor:
                futures = [executor.submit(run, row, control) for row in jobs]
                for future in as_completed(futures):
                    try:
                        result = future.result()
                    except Exception as error:
                        result = {"successful": False, "error": str(error)}
                    results.append(result)
                    events.write(json.dumps(result, separators=(",", ":")) + "\n")
                    print(json.dumps(result), flush=True)
            if any(not result["successful"] for result in results):
                break
    success = all(result["successful"] for result in results)
    write_record(args.output / "batch.json", {**configuration, "results": results,
                                              "successful": success,
                                              "seconds": round(monotonic() - started, 3)})
    if not success:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
