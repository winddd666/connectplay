"""Cold-replay corrected paired old-267 plus new-404 union refinement."""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.audit_four_batch_forcing_incremental_screen import audit_one

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    job, job_sha = read_record(args.job.resolve(strict=True), args.job_sha256)
    if (
        job_sha != args.job_sha256
        or job.get("schema")
        != "connectplay-paired-old267-new404-full-union-job-v1"
        or job.get("union_type_counts")
        != {"old267": 267, "new404": 404, "total": 671}
        or len(job.get("tasks", [])) != 16
        or len(job.get("carried_unsat", [])) != 45
    ):
        raise ValueError("corrected full-union job identity differs")
    source_job, source_job_sha = read_record(
        ROOT / job["source_job"], job["source_job_sha256"]
    )
    _source_summary, source_summary_sha = read_record(
        ROOT / job["source_run"] / "summary.json",
        job["source_summary_sha256"],
    )
    source_audit, source_audit_sha = read_record(
        ROOT / job["source_audit"], job["source_audit_sha256"]
    )
    deviation, deviation_sha = read_record(
        ROOT / job["deviation"], job["deviation_sha256"]
    )
    if (
        source_job_sha != job["source_job_sha256"]
        or source_summary_sha != job["source_summary_sha256"]
        or source_audit_sha != job["source_audit_sha256"]
        or deviation_sha != job["deviation_sha256"]
        or source_audit.get("verified") is not True
        or source_audit.get("run_summary_sha256") != source_summary_sha
        or source_audit.get("combined_status_counts")
        != {"sat": 16, "unsat": 45}
        or deviation.get("models_rehitting_old267") != 5
        or source_job.get("prior_types") != job["prior_types"]
        or source_job.get("prior_types") != [
            {
                name: row[name]
                for name in (
                    "type_id",
                    "target_count",
                    "atom_counts",
                    "abstract_targets",
                )
            }
            for row in job["types"][:267]
        ]
        or source_job.get("types") != [
            {
                name: row[name]
                for name in (
                    "type_id",
                    "target_count",
                    "atom_counts",
                    "abstract_targets",
                )
            }
            for row in job["types"][267:]
        ]
    ):
        raise ValueError("corrected full-union source binding differs")
    run_root = args.run.resolve(strict=True)
    summary, summary_sha = read_record(run_root / "summary.json")
    if (
        summary.get("schema")
        != "connectplay-paired-old267-new404-full-union-summary-v1"
        or summary.get("job_sha256") != job_sha
        or summary.get("cases") != 61
        or summary.get("carried_unsat") != 45
        or summary.get("scheduled") != 16
        or summary.get("completed") != 16
        or summary.get("failed") != 0
        or summary.get("status_counts", {}).get("unknown", 0) != 0
    ):
        raise ValueError("corrected full-union run is incomplete")
    tasks = {task["parent_case"]["name"]: task for task in job["tasks"]}
    work = []
    proof_library_counts = Counter()
    for row in summary["frontier"]:
        if row["source"] != "corrected_full_union_rerun":
            if row["status"] != "unsat":
                raise ValueError("carried corrected row is not UNSAT")
            continue
        task = tasks[row["parent_name"]]
        result_status = {
            "sat": "incremental_sat",
            "unsat": "incremental_unsat",
        }[row["status"]]
        bound = {
            "proof": row["proof"],
            "proof_sha256": row["proof_sha256"],
            "job_sha256": job_sha,
            "result_status": result_status,
            "new_clauses": row["union_clauses"],
            "separation_rounds": row["separation_rounds"],
        }
        proof, _ = read_record(run_root / row["proof"], row["proof_sha256"])
        for type_index, _targets in proof["new_clauses"]:
            proof_library_counts[job["types"][type_index]["union_library"]] += 1
        work.append((task, bound, job, str(run_root)))
    if len(work) != 16:
        raise ValueError("corrected audit work count differs")
    audited = []
    for index, payload in enumerate(work, 1):
        audited.append(audit_one(payload))
        print({"audited": index, "total": len(work)}, flush=True)
    audited.sort(key=lambda row: row["task_index"])
    rerun_counts = dict(sorted(Counter(row["status"] for row in audited).items()))
    audit = {
        "schema": "connectplay-paired-old267-new404-full-union-audit-v1",
        "verified": True,
        "verified_scope": (
            "All 16 corrected cases independently rebuild their paired solver, "
            "validate every added incidence embedding from the 671-type union, "
            "and recheck the final full-union-free SAT model or UNSAT verdict. "
            "The 45 earlier UNSAT rows are carried from their independent replay."
        ),
        "job_sha256": job_sha,
        "run_summary_sha256": summary_sha,
        "source_finite_old_plus_new_audit_sha256": source_audit_sha,
        "source_deviation_sha256": deviation_sha,
        "cases": 61,
        "carried_sound_unsat": 45,
        "audited_full_union_reruns": 16,
        "rerun_status_counts": rerun_counts,
        "combined_status_counts": summary["status_counts"],
        "union_clauses_by_library": dict(sorted(proof_library_counts.items())),
        "rows": audited,
        "fresh_sat_models_rescanned_against_old267": True,
        "fresh_sat_models_rescanned_against_new404": True,
        "new404_full_forcing_library_cold_audit_complete": False,
        "certified_new404_dependent_structural_exclusion": False,
        "current_auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": (
            "This corrects the full-union fixed-point computation. New-404-dependent "
            "UNSAT rows become certified structural exclusions only after the separate "
            "new-404 full forcing-tree/source cold audit completes."
        ),
    }
    audit_sha = write_record(args.output, audit)
    print({"audit_sha256": audit_sha, **audit}, flush=True)


if __name__ == "__main__":
    main()
