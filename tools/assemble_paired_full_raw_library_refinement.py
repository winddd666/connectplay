"""Assemble the 1410-type experiment after the 739-type and 679-closure audits."""

from __future__ import annotations

import argparse
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.analyze_paired_full_union_survivors import BASE, ROOT, UNION
from tools.prepare_paired_full_raw_library_refinement import enforce_local_envelope


def immutable(path, value):
    if path.exists():
        raise ValueError("assembled job must use a new output path")
    return write_record(path, value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    enforce_local_envelope()
    args.output = args.output.resolve(strict=True)
    library, library_sha = read_record(args.output / "raw739-library.json.gz")
    if not library["verified"] or library["types_count"] != 739 or library["board_size"] != 24:
        raise ValueError("raw library audit is incomplete")
    types = library["types"]
    previous = BASE / "full-union-raw24-refinement-v1"
    previous_job, previous_job_sha = read_record(previous / "job.json.gz")
    previous_summary, previous_summary_sha = read_record(previous / "run-local-r1/summary.json")
    previous_audit, previous_audit_sha = read_record(previous / "independent-audit-r1/audit.json")
    if (
        not previous_audit["verified"]
        or previous_audit["run_summary_sha256"] != previous_summary_sha
    ):
        raise ValueError("previous 679-type closure is not cold audited")
    union, union_sha = read_record(UNION / "job.json.gz", previous_job["source_union_job_sha256"])
    all_types = union["types"] + types
    by_id = {row["type_id"]: i for i, row in enumerate(all_types)}
    if len(by_id) != 1410:
        raise ValueError("combined library IDs are not unique")
    remapping = [by_id[row["type_id"]] for row in previous_job["types"]]
    tasks = []
    for row in previous_summary["rows"]:
        if row["status"] != "incremental_sat":
            continue
        old_task = previous_job["tasks"][row["case_index"]]
        proof_path = previous / "run-local-r1" / row["proof"]
        proof, proof_sha = read_record(proof_path, row["proof_sha256"])
        old_model = old_task["full_union_model"]
        model = {
            **old_model,
            "model_targets": proof["model_targets"],
            "proof": str(proof_path.relative_to(ROOT)),
            "proof_sha256": proof_sha,
        }
        tasks.append(
            {
                **old_task,
                "task_index": len(tasks),
                "name": "fullraw-" + old_task["name"],
                "full_union_model": model,
                "warm_type_remapping": remapping,
            }
        )
    if len(tasks) != 10:
        raise ValueError("expected ten survivors of audited 679 closure")
    job = {
        "schema": "connectplay-paired-full-raw1410-job-v1",
        "types": all_types,
        "type_counts": {"old267": 267, "new404": 404, "raw739": 739, "total": 1410},
        "tasks": tasks,
        "dependencies": union["dependencies"],
        "prior_types": union["prior_types"],
        "source_union_job": str((UNION / "job.json.gz").relative_to(ROOT)),
        "source_union_job_sha256": union_sha,
        "raw_library": str((args.output / "raw739-library.json.gz").relative_to(ROOT)),
        "raw_library_sha256": library_sha,
        "previous_job_sha256": previous_job_sha,
        "previous_summary_sha256": previous_summary_sha,
        "previous_audit_sha256": previous_audit_sha,
        "contract": "Every fresh model is separated against the entire 1410-type library.",
        "boundary": (
            "SAT is structural-library avoidance, not LocalGame safety; "
            "new404-dependent UNSAT still awaits the new404 full cold audit. "
            "Raw types are exact 24-cell attacks only."
        ),
    }
    job_sha = immutable(args.output / "job.json.gz", job)
    print(
        {
            "raw_library_sha256": library_sha,
            "job_sha256": job_sha,
            "checked_states": library["checked_states"],
            "cases": len(tasks),
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
