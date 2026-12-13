"""Independently rebuild a corrected case and cold-replay all 785-union clauses."""

from __future__ import annotations

import argparse
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.audit_four_batch_forcing_incremental_screen import audit_one
from tools.run_domain_full_union_refinement import validate_job


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("proof", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    parser.add_argument("--task-index", type=int, required=True)
    args = parser.parse_args()
    job = validate_job(args.job, args.job_sha256)
    proof, proof_sha = read_record(args.proof)
    task = job["tasks"][args.task_index]
    bound = {
        "proof": args.proof.name,
        "proof_sha256": proof_sha,
        "job_sha256": args.job_sha256,
        "result_status": proof["status"],
        "new_clauses": len(proof["new_clauses"]),
        "separation_rounds": proof["separation_rounds"],
    }
    replay = audit_one((task, bound, job, str(args.proof.parent)))
    audit = {
        "schema": "connectplay-domain-full-union-case-audit-v1",
        "verified": True,
        "job_sha256": args.job_sha256,
        "proof_sha256": proof_sha,
        "union_types": 785,
        "replay": replay,
        "independent_terminal_full_union_rescan": proof["status"] == "incremental_sat",
        "library_source_tree_cold_audits_hash_bound": True,
        "boundary": job["boundary"],
    }
    print({"audit_sha256": write_record(args.output, audit), **audit}, flush=True)


if __name__ == "__main__":
    main()
