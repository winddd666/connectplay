"""Run a frozen subset of the novel structural screen on triple-tile cases."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import traceback
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.prove_novel_structural_forcing_screen import solve_triple


def initialize_worker(address_limit_bytes):
    resource.setrlimit(
        resource.RLIMIT_AS, (address_limit_bytes, address_limit_bytes)
    )
    os.nice(max(0, 19 - os.nice(0)))


def guarded_solve(task):
    sequence, case, *_rest = task
    try:
        return solve_triple(task)
    except BaseException as error:
        return {
            "name": f"unknown-{sequence:03d}-triple-{case['name']}",
            "domain": "triple",
            "parent_name": case["name"],
            "shape_class": case["shape_class"],
            "source_lattice": case["source_lattice"],
            "status": "novel_unknown",
            "error_type": type(error).__name__,
            "error": str(error),
            "traceback": traceback.format_exc(),
            "mathematical_conclusion": False,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--address-limit-bytes", type=int, default=8 * 1024**3)
    args = parser.parse_args()
    if (
        args.output.exists()
        or args.workers != 8
        or args.address_limit_bytes != 8 * 1024**3
    ):
        parser.error("a new output, eight workers, and the frozen 8 GiB limit are required")
    job, job_sha = read_record(args.job.resolve(strict=True))
    if (
        job.get("schema") != "connectplay-novel-triple-remote-job-v1"
        or job.get("workers") != 8
        or job.get("address_limit_bytes_per_child") != 8 * 1024**3
        or len(job.get("tasks", [])) != job.get("remaining_triple_cases")
    ):
        raise ValueError("frozen novel triple job identity differs")
    source_root = args.job.resolve().parent
    types_path = source_root / job["types_file"]
    catalog, catalog_sha = read_record(types_path, job["types_file_sha256"])
    compact_types = [
        {
            "type_id": row["type_id"],
            "target_count": row["target_count"],
            "abstract_targets": row["abstract_targets"],
        }
        for row in catalog["types"]
    ]
    if len(compact_types) != 267 or catalog_sha != job["types_file_sha256"]:
        raise ValueError("frozen novel forcing catalog differs")
    args.output.mkdir(parents=True)
    d7_root = source_root / job["depth7_proof_root"]
    t6_root = source_root / job["depth6_proof_root"]
    tasks = [
        (
            task["sequence"],
            task["case"],
            (str(d7_root), str(t6_root)),
            task["source_row"],
            compact_types,
            str(args.output),
        )
        for task in job["tasks"]
    ]
    completed = []
    with ProcessPoolExecutor(
        max_workers=args.workers,
        initializer=initialize_worker,
        initargs=(args.address_limit_bytes,),
        max_tasks_per_child=4,
    ) as executor:
        pending = {executor.submit(guarded_solve, task): task for task in tasks}
        for index, future in enumerate(as_completed(pending), 1):
            task = pending[future]
            try:
                row = future.result()
            except BaseException as error:
                sequence, case, *_rest = task
                row = {
                    "name": f"unknown-{sequence:03d}-triple-{case['name']}",
                    "domain": "triple",
                    "parent_name": case["name"],
                    "shape_class": case["shape_class"],
                    "source_lattice": case["source_lattice"],
                    "status": "novel_unknown",
                    "error_type": type(error).__name__,
                    "error": str(error),
                    "mathematical_conclusion": False,
                }
            completed.append(row)
            if index % 10 == 0:
                print(json.dumps({"completed": index}), flush=True)
    completed.sort(key=lambda row: row["name"])
    statuses = dict(sorted(Counter(row["status"] for row in completed).items()))
    manifest = {
        "schema": "connectplay-novel-triple-remote-batch-v1",
        "job_file": args.job.name,
        "job_file_sha256": job_sha,
        "expected_cases": len(tasks),
        "completed_cases": len(completed),
        "status_counts": statuses,
        "novel_clauses": sum(row.get("novel_clauses", 0) for row in completed),
        "cases": completed,
        "unknown_semantics": "UNKNOWN has no mathematical conclusion and is retained.",
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {"status_counts": statuses, "manifest_sha256": manifest_sha}
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
