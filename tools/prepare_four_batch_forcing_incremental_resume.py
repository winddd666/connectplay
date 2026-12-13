"""Derive an immutable incremental-screen remainder from a partial snapshot."""

from __future__ import annotations

import argparse
import hashlib
import re
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("snapshot_summary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--parent-sha256", required=True)
    parser.add_argument("--snapshot-sha256", required=True)
    parser.add_argument("--four-rank-min", type=int)
    parser.add_argument("--four-rank-max", type=int)
    parser.add_argument(
        "--four-rank-order",
        choices=("parent", "ascending", "descending"),
        default="parent",
    )
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("a new output below an existing directory is required")
    parent, parent_sha = read_record(args.parent.resolve(strict=True), args.parent_sha256)
    snapshot, snapshot_sha = read_record(
        args.snapshot_summary.resolve(strict=True), args.snapshot_sha256
    )
    tasks = parent.get("tasks", [])
    completed = snapshot.get("completed_rows", [])
    if (
        parent.get("schema") != "connectplay-four-batch-incremental-screen-job-v2"
        or parent_sha != args.parent_sha256
        or not tasks
        or [row.get("task_index") for row in tasks] != list(range(len(tasks)))
        or snapshot.get("schema") != "connectplay-four-batch-incremental-run-v1"
        or snapshot_sha != args.snapshot_sha256
        or snapshot.get("job_sha256") != parent_sha
        or snapshot.get("tasks") != len(tasks)
        or snapshot.get("completed") != len(completed)
    ):
        raise ValueError("incremental resume parent or snapshot identity differs")
    completed_indices = set()
    for row in completed:
        index = row.get("task_index")
        if (
            index not in range(len(tasks))
            or index in completed_indices
            or row.get("status") != "completed"
            or row.get("name") != tasks[index].get("name")
            or row.get("domain") != tasks[index].get("domain")
            or not row.get("proof_sha256")
        ):
            raise ValueError("incremental resume completed row differs")
        completed_indices.add(index)
    remaining = [dict(row) for row in tasks if row["task_index"] not in completed_indices]
    omitted = []
    filtered = []
    for task in remaining:
        if task["domain"] != "four":
            filtered.append(task)
            continue
        match = re.fullmatch(r"incremental-four-rank-(\d+)", task["name"])
        if match is None:
            raise ValueError("four task rank identity differs")
        rank = int(match.group(1))
        if (
            args.four_rank_min is not None
            and rank < args.four_rank_min
            or args.four_rank_max is not None
            and rank > args.four_rank_max
        ):
            omitted.append(task)
        else:
            filtered.append(task)
    remaining = filtered
    if args.four_rank_order != "parent":
        structural = [task for task in remaining if task["domain"] != "four"]
        four = [task for task in remaining if task["domain"] == "four"]
        four.sort(
            key=lambda task: int(task["name"].rsplit("-", 1)[1]),
            reverse=args.four_rank_order == "descending",
        )
        remaining = structural + four
    if not remaining:
        raise ValueError("incremental resume has no unfinished task")
    for index, task in enumerate(remaining):
        task["resume_root_task_index"] = task.get(
            "resume_root_task_index",
            task.get("resume_parent_task_index", task["task_index"]),
        )
        task["resume_parent_task_index"] = task["task_index"]
        task["task_index"] = index
    scheduled = dict(sorted(Counter(task["domain"] for task in remaining).items()))
    payload = {
        **{key: value for key, value in parent.items() if key not in {"tasks", "scheduled_counts"}},
        "scope": "unfinished tasks after an immutable incremental-screen snapshot",
        "parent_job_sha256": parent_sha,
        "checkpoint_summary_sha256": snapshot_sha,
        "checkpoint_completed": len(completed_indices),
        "parent_tasks": len(tasks),
        "four_rank_partition": {
            "minimum": args.four_rank_min,
            "maximum": args.four_rank_max,
            "order": args.four_rank_order,
            "omitted_unfinished_parent_tasks": len(omitted),
        },
        "scheduled_counts": scheduled,
        "tasks": remaining,
        "current_resume_preparer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "Completed rows bound by the checkpoint summary and unfinished four "
        "tasks delegated outside the declared static rank partition are omitted. Failed "
        "and unfinished in-partition rows are retried under fresh task indices.",
    }
    output_sha = write_record(args.output, payload)
    print(
        {
            "tasks": len(remaining),
            "scheduled_counts": scheduled,
            "output_sha256": output_sha,
        }
    )


if __name__ == "__main__":
    main()
