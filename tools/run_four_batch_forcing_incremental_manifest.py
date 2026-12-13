"""Run a resumable four-batch incremental screen with persistent worker lanes."""

from __future__ import annotations

import argparse
import hashlib
import json
import traceback
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.run_four_batch_forcing_incremental_case import run_case


def run_one(job: str, job_sha: str, results: str, task: dict) -> dict:
    output = Path(results) / f"{task['name']}.json.gz"
    return run_case(Path(job), output, job_sha, task["task_index"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 8:
        parser.error("a new output directory and 1..8 workers are required")
    job, job_sha = read_record(args.job.resolve(strict=True), args.job_sha256)
    tasks = job.get("tasks", [])
    if (
        job.get("schema") != "connectplay-four-batch-incremental-screen-job-v2"
        or job_sha != args.job_sha256
        or not 1 <= len(tasks) <= 959
        or [row.get("task_index") for row in tasks] != list(range(len(tasks)))
    ):
        raise ValueError("incremental screen job identity differs")

    args.output.mkdir()
    results = args.output / "results"
    lifecycles = args.output / "lifecycles"
    results.mkdir()
    lifecycles.mkdir()
    completed = []
    failures = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(
                run_one, str(args.job.resolve()), job_sha, str(results), task
            ): task
            for task in tasks
        }
        for count, future in enumerate(as_completed(futures), 1):
            task = futures[future]
            try:
                row = future.result()
                lifecycle = {
                    "schema": "connectplay-four-batch-incremental-lifecycle-v1",
                    "task_index": task["task_index"],
                    "name": task["name"],
                    "domain": task["domain"],
                    "status": "completed",
                    "result_status": row["status"],
                    "new_clauses": row["new_clauses"],
                    "separation_rounds": row["separation_rounds"],
                    "proof": f"results/{row['proof']}",
                    "proof_sha256": row["proof_sha256"],
                }
                completed.append(lifecycle)
            except Exception as error:  # preserve one failure without stopping lanes
                lifecycle = {
                    "schema": "connectplay-four-batch-incremental-lifecycle-v1",
                    "task_index": task["task_index"],
                    "name": task["name"],
                    "domain": task["domain"],
                    "status": "failed",
                    "error_type": type(error).__name__,
                    "error": str(error),
                    "traceback": traceback.format_exc(),
                }
                failures.append(lifecycle)
            write_record(
                lifecycles / f"{task['task_index']:04d}-{task['name']}.json.gz",
                lifecycle,
            )
            if count % 10 == 0 or count == len(tasks):
                print(
                    json.dumps(
                        {
                            "lifecycles": count,
                            "completed": len(completed),
                            "failed": len(failures),
                        }
                    ),
                    flush=True,
                )

    completed.sort(key=lambda row: row["task_index"])
    failures.sort(key=lambda row: row["task_index"])
    summary = {
        "schema": "connectplay-four-batch-incremental-run-v1",
        "job_sha256": job_sha,
        "tasks": len(tasks),
        "completed": len(completed),
        "failed": len(failures),
        "domain_result_status_counts": {
            domain: dict(
                sorted(
                    Counter(
                        row["result_status"]
                        for row in completed
                        if row["domain"] == domain
                    ).items()
                )
            )
            for domain in ("paired", "triple", "four")
        },
        "completed_rows": completed,
        "failed_rows": failures,
        "current_runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "Every completed result is preserved independently. A failed "
        "or unfinished task remains structurally UNKNOWN.",
    }
    summary_sha = write_record(args.output / "summary.json", summary)
    print(json.dumps({"summary_sha256": summary_sha, **summary}), flush=True)


if __name__ == "__main__":
    main()
