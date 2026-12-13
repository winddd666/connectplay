"""Cold-replay the paired old-267 plus new-404 fresh-model refinement."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.audit_four_batch_forcing_incremental_screen import audit_one

ROOT = Path(__file__).resolve().parents[1]


def reduced_types(catalog: dict) -> list[dict]:
    return [
        {
            "type_id": row["type_id"],
            "target_count": row["target_count"],
            "atom_counts": row["atom_counts"],
            "abstract_targets": row["abstract_targets"],
        }
        for row in catalog["types"]
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 4:
        parser.error("a new audit output and 1..4 workers are required")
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

    library = job["library"]
    new_manifest, new_manifest_sha = read_record(
        ROOT / library["manifest"], library["manifest_sha256"]
    )
    new_catalog, new_catalog_sha = read_record(
        ROOT / library["catalog"], library["catalog_sha256"]
    )
    hit_audit, hit_audit_sha = read_record(
        ROOT / library["hit_only_audit"], library["hit_only_audit_sha256"]
    )
    prior = job["dependencies"]["prior_screen"]
    prior_manifest, prior_manifest_sha = read_record(
        ROOT / prior["manifest"], prior["manifest_sha256"]
    )
    parent_audit, parent_audit_sha = read_record(
        ROOT / prior["parent_audit"], prior["parent_audit_sha256"]
    )
    old = prior["prior_library"]
    old_manifest, old_manifest_sha = read_record(
        ROOT / old["manifest"], old["manifest_sha256"]
    )
    old_audit, old_audit_sha = read_record(
        ROOT / old["audit"], old["audit_sha256"]
    )
    old_catalog, old_catalog_sha = read_record(
        ROOT / old["catalog"], old["catalog_sha256"]
    )
    if (
        new_manifest_sha != library["manifest_sha256"]
        or new_catalog_sha != library["catalog_sha256"]
        or hit_audit_sha != library["hit_only_audit_sha256"]
        or new_manifest.get("retained_types") != 404
        or hit_audit.get("verified") is not True
        or hit_audit.get("proof_manifest_sha256") != new_manifest_sha
        or hit_audit.get("types_file_sha256") != new_catalog_sha
        or reduced_types(new_catalog) != job["types"]
        or prior_manifest_sha != prior["manifest_sha256"]
        or parent_audit_sha != prior["parent_audit_sha256"]
        or parent_audit.get("verified") is not True
        or parent_audit.get("proof_manifest_sha256")
        != prior_manifest["parent_manifest_sha256"]
        or old_manifest_sha != old["manifest_sha256"]
        or old_audit_sha != old["audit_sha256"]
        or old_catalog_sha != old["catalog_sha256"]
        or old_audit.get("verified") is not True
        or old_audit.get("proof_manifest_sha256") != old_manifest_sha
        or old_manifest.get("forcing_types") != 267
        or reduced_types(old_catalog) != job["prior_types"]
    ):
        raise ValueError("paired combined-refinement dependency binding differs")

    run_root = args.run.resolve(strict=True)
    summary, summary_sha = read_record(run_root / "summary.json")
    if (
        summary.get("schema") != "connectplay-paired-old267-new404-summary-v1"
        or summary.get("job_sha256") != job_sha
        or summary.get("cases") != 61
        or summary.get("scheduled") != 29
        or summary.get("completed_scheduled") != 29
        or summary.get("failed_scheduled") != 0
        or summary.get("status_counts", {}).get("unknown", 0) != 0
    ):
        raise ValueError("paired combined-refinement run is incomplete")
    tasks = {row["parent_case"]["name"]: row for row in job["tasks"]}
    work = []
    for row in summary["frontier"]:
        task = tasks.get(row["parent_name"])
        if task is None:
            if (
                row["old267_status"] != "novel_unsat"
                or row["combined_status"] != "unsat"
                or row["new404_rounds"] != 0
            ):
                raise ValueError("carried old-267 UNSAT case differs")
            continue
        result_status = {
            "sat": "incremental_sat",
            "unsat": "incremental_unsat",
        }.get(row["combined_status"])
        if result_status is None:
            raise ValueError("scheduled combined case remained unknown")
        bound = {
            "proof": row["proof"],
            "proof_sha256": row["proof_sha256"],
            "job_sha256": job_sha,
            "result_status": result_status,
            "new_clauses": row["new404_clauses"],
            "separation_rounds": row["new404_rounds"],
        }
        work.append((task, bound, job, str(run_root)))
    if len(work) != 29:
        raise ValueError("scheduled audit work count differs")

    audited = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, row in enumerate(executor.map(audit_one, work, chunksize=1), 1):
            audited.append(row)
            print(json.dumps({"audited": index, "total": len(work)}), flush=True)
    audited.sort(key=lambda row: row["task_index"])
    incremental_counts = dict(sorted(Counter(row["status"] for row in audited).items()))
    audit = {
        "schema": "connectplay-paired-old267-new404-audit-v1",
        "verified": True,
        "verified_scope": (
            "All 61 status rows are bound; 32 audited old-267 UNSAT cases are carried, "
            "and all 29 scheduled cases have their baseline, embedding clauses, final "
            "fresh SAT model or UNSAT verdict independently reconstructed."
        ),
        "job_sha256": job_sha,
        "run_summary_sha256": summary_sha,
        "cases": 61,
        "carried_old267_unsat": 32,
        "audited_incremental": len(audited),
        "incremental_status_counts": incremental_counts,
        "combined_status_counts": summary["status_counts"],
        "new404_clauses": sum(row["new_clauses"] for row in audited),
        "rows": audited,
        "new404_full_forcing_library_cold_audit_complete": False,
        "certified_structural_exclusion": False,
        "current_auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": (
            "This verifies the refinement computation and incidence embeddings.  The "
            "new-404 full independent forcing-tree/source audit is still incomplete, so "
            "new-404-dependent UNSAT rows remain exploratory structural exclusions."
        ),
    }
    args.output.mkdir(parents=True)
    audit_sha = write_record(args.output / "audit.json", audit)
    print(json.dumps({"audit_sha256": audit_sha, **audit}), flush=True)


if __name__ == "__main__":
    main()
