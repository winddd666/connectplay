"""Bounded, immutable accounting for independent saved-result proof replays."""

import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--indices", type=int, nargs="+")
    parser.add_argument("--case-wall-seconds", type=float, default=1500)
    args = parser.parse_args()
    if args.workers < 1 or args.case_wall_seconds <= 0:
        parser.error("positive concurrency and per-case wall budget required")
    plan = json.loads(args.plan.read_text())
    rows = plan["validation_only"] + plan["resume_after_validation"]
    if args.indices is not None:
        if (len(set(args.indices)) != len(args.indices)
                or not set(args.indices) <= {row["index"] for row in rows}):
            parser.error("indices must be unique members of the frozen recovery plan")
        rows = [row for row in rows if row["index"] in args.indices]
    args.output.mkdir(parents=True)
    started = monotonic()
    script = Path(__file__).with_name("verify_large_area_saved.py")
    write_new(args.output / "launch.json", {
        "indices": [row["index"] for row in rows], "workers": args.workers,
        "case_wall_seconds": args.case_wall_seconds,
        "started_utc": datetime.now(UTC).isoformat(), "new_search_performed": False})

    def run(row):
        index = row["index"]
        stem = f"case-{index:03d}"
        output = args.output.resolve() / stem
        command = [sys.executable, str(script), str(args.plan.resolve()),
                   str(args.inputs.resolve() / (stem + ".json.gz")), str(output),
                   "--index", str(index)]
        with (args.output / (stem + ".stdout")).open("x") as stdout, (
                args.output / (stem + ".stderr")).open("x") as stderr:
            try:
                process = subprocess.run(command, stdout=stdout, stderr=stderr,
                                         timeout=args.case_wall_seconds, check=False)
                path = output / "verification.json"
                if path.exists():
                    result = json.loads(path.read_text())
                    result["exit_code"] = process.returncode
                    return result
                return {"index": index, "verified": False,
                        "status": "worker_failed_before_result", "exit_code": process.returncode}
            except subprocess.TimeoutExpired:
                # subprocess.run reaps only the exact direct child it created.
                # This verifier never spawns further calculation processes.
                return {"index": index, "verified": False, "status": "replay_time_limit"}

    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = {pool.submit(run, row): row["index"] for row in rows}
        for future in as_completed(pending):
            try:
                result = future.result()
            except Exception as error:
                result = {"index": pending[future], "verified": False,
                          "status": "launcher_error", "error": str(error)}
            results.append(result)
            print(json.dumps(result), flush=True)
            write_new(args.output / f"progress-{len(results):03d}.json", {
                "planned": len(rows), "results": sorted(results, key=lambda row: row["index"]),
                "elapsed_seconds": monotonic() - started})
    report = {"planned": len(rows), "verified": sum(row["verified"] for row in results),
              "results": sorted(results, key=lambda row: row["index"]),
              "elapsed_seconds": monotonic() - started, "new_search_performed": False,
              "resource_failures_are_not_exclusions": True}
    write_new(args.output / "batch.json", report)
    return 0 if report["verified"] == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
