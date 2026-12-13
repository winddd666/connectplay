"""Freeze completed incremental screen rows into an auditable partial run."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from connectplay.immutable_records import read_record, write_record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new snapshot output is required")
    job, job_sha = read_record(args.job.resolve(strict=True), args.job_sha256)
    run = args.run.resolve(strict=True)
    tasks = job.get("tasks", [])
    if (
        job.get("schema") != "connectplay-four-batch-incremental-screen-job-v2"
        or job_sha != args.job_sha256
        or not tasks
        or [row.get("task_index") for row in tasks] != list(range(len(tasks)))
    ):
        raise ValueError("partial snapshot job identity differs")
    lifecycle_files = sorted((run / "lifecycles").glob("*.json.gz"))
    rows = []
    for path in lifecycle_files:
        row, row_sha = read_record(path)
        if (
            row.get("schema") != "connectplay-four-batch-incremental-lifecycle-v1"
            or row.get("task_index") not in range(len(tasks))
            or row.get("name") != tasks[row["task_index"]]["name"]
            or row.get("domain") != tasks[row["task_index"]]["domain"]
        ):
            raise ValueError(f"partial lifecycle differs: {path.name}")
        rows.append((row, row_sha))
    if len({row["task_index"] for row, _ in rows}) != len(rows):
        raise ValueError("partial lifecycle task indices repeat")

    args.output.mkdir(parents=True)
    results = args.output / "results"
    results.mkdir()
    completed = []
    failed = []
    observed = set()
    lifecycle_hashes = {}
    for row, row_sha in rows:
        observed.add(row["task_index"])
        lifecycle_hashes[str(row["task_index"])] = row_sha
        if row["status"] == "completed":
            proof, proof_sha = read_record(run / row["proof"], row["proof_sha256"])
            if (
                proof_sha != row["proof_sha256"]
                or proof.get("task_index") != row["task_index"]
                or proof.get("name") != row["name"]
                or proof.get("domain") != row["domain"]
                or proof.get("status") != row["result_status"]
            ):
                raise ValueError("partial proof binding differs")
            target = results / Path(row["proof"]).name
            with target.open("xb") as stream:
                stream.write((run / row["proof"]).read_bytes())
            completed.append(
                {
                    **row,
                    "new_clauses": len(proof["new_clauses"]),
                    "separation_rounds": proof["separation_rounds"],
                    "proof": f"results/{target.name}",
                }
            )
        elif row["status"] == "failed":
            failed.append(row)
        else:
            raise ValueError("partial lifecycle status differs")
    for task in tasks:
        if task["task_index"] not in observed:
            failed.append(
                {
                    "task_index": task["task_index"],
                    "name": task["name"],
                    "domain": task["domain"],
                    "status": "unfinished_at_snapshot",
                }
            )
    completed.sort(key=lambda row: row["task_index"])
    failed.sort(key=lambda row: row["task_index"])
    counts = {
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
    }
    summary = {
        "schema": "connectplay-four-batch-incremental-run-v1",
        "job_sha256": job_sha,
        "tasks": len(tasks),
        "completed": len(completed),
        "failed": len(failed),
        "domain_result_status_counts": counts,
        "completed_rows": completed,
        "failed_rows": failed,
        "snapshot_utc": datetime.now(UTC).isoformat(),
        "source_run": str(run),
        "source_lifecycle_sha256": lifecycle_hashes,
        "current_snapshot_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "Completed proof files are byte-copied from one immutable snapshot. "
        "Failed and unfinished tasks remain structurally UNKNOWN.",
    }
    summary_sha = write_record(args.output / "summary.json", summary)
    print(
        json.dumps(
            {
                "summary_sha256": summary_sha,
                "completed": len(completed),
                "failed_or_unfinished": len(failed),
                "domain_result_status_counts": counts,
            }
        )
    )


if __name__ == "__main__":
    main()
