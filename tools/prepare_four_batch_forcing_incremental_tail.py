"""Derive the reverse second half of the four-domain incremental screen."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from connectplay.immutable_records import read_record, write_record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--parent-sha256", required=True)
    parser.add_argument("--skip", type=int, default=387)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir() or args.skip < 0:
        parser.error("a new output below an existing directory and nonnegative skip are required")
    parent, parent_sha = read_record(args.parent.resolve(strict=True), args.parent_sha256)
    four = [dict(row) for row in parent.get("tasks", []) if row.get("domain") == "four"]
    if (
        parent.get("schema") != "connectplay-four-batch-incremental-screen-job-v2"
        or parent_sha != args.parent_sha256
        or len(parent.get("tasks", [])) != 959
        or len(four) != 773
        or args.skip >= len(four)
    ):
        raise ValueError("parent three-domain incremental job differs")
    tasks = list(reversed(four[args.skip :]))
    for index, task in enumerate(tasks):
        task["parent_task_index"] = task["task_index"]
        task["task_index"] = index
    payload = {
        **{key: value for key, value in parent.items() if key != "tasks"},
        "scope": "reverse second half of the exact-UNKNOWN four-tile cases",
        "parent_job_sha256": parent_sha,
        "parent_four_cases": len(four),
        "skipped_four_prefix": args.skip,
        "scheduled_counts": {"four": len(tasks)},
        "tasks": tasks,
        "current_tail_preparer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "This immutable tail job is disjoint from the first 387 four-domain "
        "tasks in the parent ordering and runs from the final case backward.",
    }
    output_sha = write_record(args.output, payload)
    print({"tasks": len(tasks), "output_sha256": output_sha})


if __name__ == "__main__":
    main()
