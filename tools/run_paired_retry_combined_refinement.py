"""Run or resume the 29 pending cases in the paired old-267/new-404 frontier."""

from __future__ import annotations

import argparse
import hashlib
import json
import traceback
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.run_four_batch_forcing_incremental_case import run_case


def completed_row(result: dict, result_sha: str) -> dict:
    return {
        "task_index": result["task_index"],
        "name": result["name"],
        "status": result["status"],
        "new_clauses": len(result["new_clauses"]),
        "separation_rounds": result["separation_rounds"],
        "proof": f"results/{result['name']}.json.gz",
        "proof_sha256": result_sha,
    }


def build_frontier(job: dict, rows: dict[int, dict], failures: dict[int, dict]) -> list[dict]:
    by_parent = {task["parent_case"]["name"]: task for task in job["tasks"]}
    frontier = []
    for case in job["cases"]:
        task = by_parent.get(case["parent_name"])
        base = {
            "original_model_index_zero_based": case["original_model_index_zero_based"],
            "parent_name": case["parent_name"],
            "shape_class": case["shape_class"],
            "source_lattice": case["source_lattice"],
            "pairing": case["pairing"],
            "old267_status": case["old267_status"],
        }
        if task is None:
            frontier.append(
                {**base, "combined_status": "unsat", "new404_rounds": 0, "reason": "old267_unsat"}
            )
            continue
        index = task["task_index"]
        if index in rows:
            row = rows[index]
            frontier.append(
                {
                    **base,
                    "combined_status": "unsat" if row["status"] == "incremental_unsat" else "sat",
                    "new404_rounds": row["separation_rounds"],
                    "new404_clauses": row["new_clauses"],
                    "proof": row["proof"],
                    "proof_sha256": row["proof_sha256"],
                }
            )
        elif index in failures:
            frontier.append(
                {
                    **base,
                    "combined_status": "unknown",
                    "new404_rounds": None,
                    "reason": "worker_failure",
                }
            )
        else:
            frontier.append(
                {**base, "combined_status": "unknown", "new404_rounds": None, "reason": "pending"}
            )
    return frontier


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    args = parser.parse_args()
    job, job_sha = read_record(args.job.resolve(strict=True), args.job_sha256)
    if (
        job_sha != args.job_sha256
        or job.get("schema") != "connectplay-four-batch-incremental-screen-job-v2"
        or job.get("scheduled_counts") != {"paired": 29}
        or len(job.get("types", [])) != 404
        or len(job.get("prior_types", [])) != 267
        or len(job.get("tasks", [])) != 29
        or len(job.get("cases", [])) != 61
    ):
        raise ValueError("paired combined-refinement job identity differs")

    args.output.mkdir(exist_ok=True)
    results = args.output / "results"
    lifecycles = args.output / "lifecycles"
    checkpoints = args.output / "checkpoints"
    results.mkdir(exist_ok=True)
    lifecycles.mkdir(exist_ok=True)
    checkpoints.mkdir(exist_ok=True)
    rows: dict[int, dict] = {}
    failures: dict[int, dict] = {}
    for task in job["tasks"]:
        index = task["task_index"]
        result_path = results / f"{task['name']}.json.gz"
        lifecycle_path = lifecycles / f"{index:03d}-{task['name']}.json"
        if result_path.exists():
            result, result_sha = read_record(result_path)
            if (
                result.get("job_sha256") != job_sha
                or result.get("task_index") != index
                or result.get("name") != task["name"]
                or result.get("status") not in ("incremental_sat", "incremental_unsat")
            ):
                raise ValueError(f"persisted result {index} differs")
            row = completed_row(result, result_sha)
        else:
            try:
                returned = run_case(
                    job_path=args.job,
                    output=result_path,
                    job_expected_sha=job_sha,
                    task_index=index,
                )
                result, result_sha = read_record(result_path, returned["proof_sha256"])
                row = completed_row(result, result_sha)
            except Exception as error:
                failure = {
                    "task_index": index,
                    "name": task["name"],
                    "error_type": type(error).__name__,
                    "error": str(error),
                    "traceback": traceback.format_exc(),
                }
                failures[index] = failure
                if not lifecycle_path.exists():
                    write_record(lifecycle_path, {"status": "failed", **failure})
                print(json.dumps({"failed": failure}), flush=True)
                continue
        rows[index] = row
        lifecycle = {"status": "completed", **row}
        if lifecycle_path.exists():
            old, _ = read_record(lifecycle_path)
            if old != lifecycle:
                raise ValueError(f"persisted lifecycle {index} differs")
        else:
            write_record(lifecycle_path, lifecycle)
        frontier = build_frontier(job, rows, failures)
        checkpoint = {
            "schema": "connectplay-paired-old267-new404-progress-v1",
            "job_sha256": job_sha,
            "completed_scheduled": len(rows),
            "failed_scheduled": len(failures),
            "status_counts": dict(
                sorted(Counter(row["combined_status"] for row in frontier).items())
            ),
            "cases": frontier,
        }
        checkpoint_path = checkpoints / f"progress-{len(rows):03d}.json.gz"
        if not checkpoint_path.exists():
            checkpoint_sha = write_record(checkpoint_path, checkpoint)
        else:
            old, checkpoint_sha = read_record(checkpoint_path)
            if old != checkpoint:
                raise ValueError(f"persisted checkpoint {len(rows)} differs")
        print(
            json.dumps(
                {
                    "completed_scheduled": len(rows),
                    "failed_scheduled": len(failures),
                    "last": row,
                    "checkpoint_sha256": checkpoint_sha,
                }
            ),
            flush=True,
        )

    frontier = build_frontier(job, rows, failures)
    summary = {
        "schema": "connectplay-paired-old267-new404-summary-v1",
        "job_sha256": job_sha,
        "cases": 61,
        "scheduled": 29,
        "completed_scheduled": len(rows),
        "failed_scheduled": len(failures),
        "status_counts": dict(sorted(Counter(row["combined_status"] for row in frontier).items())),
        "frontier": frontier,
        "current_runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": job["boundary"],
    }
    if len(rows) + len(failures) == len(job["tasks"]):
        if (args.output / "summary.json").exists():
            old, summary_sha = read_record(args.output / "summary.json")
            if old != summary:
                raise ValueError("persisted final summary differs")
        else:
            summary_sha = write_record(args.output / "summary.json", summary)
        print(json.dumps({"summary_sha256": summary_sha, **summary}), flush=True)


if __name__ == "__main__":
    main()
