"""Prepare a corrected 267+404 full-union refinement for 16 paired cases."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from connectplay.immutable_records import read_record, write_record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_job", type=Path)
    parser.add_argument("source_run", type=Path)
    parser.add_argument("source_audit", type=Path)
    parser.add_argument("deviation", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source-job-sha256", required=True)
    parser.add_argument("--source-summary-sha256", required=True)
    parser.add_argument("--source-audit-sha256", required=True)
    parser.add_argument("--deviation-sha256", required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    source_job, source_job_sha = read_record(
        args.source_job.resolve(strict=True), args.source_job_sha256
    )
    source_summary, source_summary_sha = read_record(
        args.source_run.resolve(strict=True) / "summary.json",
        args.source_summary_sha256,
    )
    source_audit, source_audit_sha = read_record(
        args.source_audit.resolve(strict=True), args.source_audit_sha256
    )
    deviation, deviation_sha = read_record(
        args.deviation.resolve(strict=True), args.deviation_sha256
    )
    if (
        source_job_sha != args.source_job_sha256
        or source_summary_sha != args.source_summary_sha256
        or source_audit_sha != args.source_audit_sha256
        or deviation_sha != args.deviation_sha256
        or len(source_job.get("prior_types", [])) != 267
        or len(source_job.get("types", [])) != 404
        or source_summary.get("status_counts") != {"sat": 16, "unsat": 45}
        or source_audit.get("verified") is not True
        or source_audit.get("run_summary_sha256") != source_summary_sha
        or source_audit.get("combined_status_counts") != {"sat": 16, "unsat": 45}
        or deviation.get("exported_sat_models") != 16
        or deviation.get("models_rehitting_old267") != 5
        or deviation.get("closed_models") != 11
    ):
        raise ValueError("source refinement or deviation identity differs")

    old_tasks = {
        task["parent_case"]["name"]: task for task in source_job["tasks"]
    }
    tasks = []
    carried = []
    for row in source_summary["frontier"]:
        if row["combined_status"] == "unsat":
            carried.append(row)
            continue
        if row["combined_status"] != "sat":
            raise ValueError("source frontier contains an unknown row")
        source_task = old_tasks[row["parent_name"]]
        tasks.append(
            {
                **source_task,
                "name": f"full-union-{row['parent_name']}",
                "task_index": len(tasks),
                "source_incremental_proof": row["proof"],
                "source_incremental_proof_sha256": row["proof_sha256"],
            }
        )
    if len(tasks) != 16 or len(carried) != 45:
        raise ValueError("corrected scheduled/carried counts differ")
    union_types = [
        {**row, "union_library": "old267", "library_index": index}
        for index, row in enumerate(source_job["prior_types"])
    ] + [
        {**row, "union_library": "new404", "library_index": index}
        for index, row in enumerate(source_job["types"])
    ]
    job = {
        "schema": "connectplay-paired-old267-new404-full-union-job-v1",
        "scope": (
            "Rerun all 16 prior SAT cases, checking every fresh model against "
            "the union of all 267 old and 404 new forcing types."
        ),
        "source_job": str(args.source_job),
        "source_job_sha256": source_job_sha,
        "source_run": str(args.source_run),
        "source_summary_sha256": source_summary_sha,
        "source_audit": str(args.source_audit),
        "source_audit_sha256": source_audit_sha,
        "deviation": str(args.deviation),
        "deviation_sha256": deviation_sha,
        "dependencies": source_job["dependencies"],
        "prior_types": source_job["prior_types"],
        "types": union_types,
        "union_type_counts": {"old267": 267, "new404": 404, "total": 671},
        "cases": source_job["cases"],
        "tasks": tasks,
        "scheduled": 16,
        "carried_unsat": carried,
        "carried_unsat_count": 45,
        "fresh_model_contract": (
            "On every SAT round, scan old267 followed by new404. Add every "
            "embedding of the first violated union type, then request a fresh "
            "solver model. SAT is returned only when all 671 types have no embedding."
        ),
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": (
            "The old-267 library is independently audited. The corrected "
            "full-union computation is structurally meaningful, while any "
            "new-404-dependent UNSAT remains exploratory until the new-404 full "
            "forcing-tree/source cold audit completes."
        ),
    }
    output_sha = write_record(args.output, job)
    print({"job_sha256": output_sha, "scheduled": 16, "union_types": 671})


if __name__ == "__main__":
    main()
