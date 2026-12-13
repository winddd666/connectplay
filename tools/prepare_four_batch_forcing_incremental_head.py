"""Derive the first half of the four-domain incremental screen."""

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
    parser.add_argument("--take", type=int, default=386)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir() or args.take <= 0:
        parser.error("a new output below an existing directory and positive take are required")
    parent, parent_sha = read_record(args.parent.resolve(strict=True), args.parent_sha256)
    four = [dict(row) for row in parent.get("tasks", []) if row.get("domain") == "four"]
    if (
        parent.get("schema") != "connectplay-four-batch-incremental-screen-job-v2"
        or parent_sha != args.parent_sha256
        or len(parent.get("tasks", [])) != 959
        or len(four) != 773
        or args.take > len(four)
    ):
        raise ValueError("parent three-domain incremental job differs")
    tasks = four[: args.take]
    for index, task in enumerate(tasks):
        task["parent_task_index"] = task["task_index"]
        task["task_index"] = index
    payload = {
        **{key: value for key, value in parent.items() if key != "tasks"},
        "scope": "first half of the exact-UNKNOWN four-tile cases",
        "parent_job_sha256": parent_sha,
        "parent_four_cases": len(four),
        "scheduled_counts": {"four": len(tasks)},
        "tasks": tasks,
        "current_head_preparer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "This immutable head job contains the first 386 four-domain tasks "
        "and is disjoint from the reverse tail beginning after the first 387 tasks.",
    }
    output_sha = write_record(args.output, payload)
    print({"tasks": len(tasks), "output_sha256": output_sha})


if __name__ == "__main__":
    main()
