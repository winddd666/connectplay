"""Check combined SAT witnesses against every old-267 and new-404 type."""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.audit_paired_retry_forcing_types import cold_has_embedding


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    parser.add_argument("--summary-sha256", required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    job, job_sha = read_record(args.job.resolve(strict=True), args.job_sha256)
    run_root = args.run.resolve(strict=True)
    summary, summary_sha = read_record(
        run_root / "summary.json", args.summary_sha256
    )
    if (
        job_sha != args.job_sha256
        or summary_sha != args.summary_sha256
        or len(job.get("prior_types", [])) != 267
        or len(job.get("types", [])) != 404
        or summary.get("job_sha256") != job_sha
        or summary.get("status_counts") != {"sat": 16, "unsat": 45}
    ):
        raise ValueError("combined job or summary identity differs")

    rows = []
    for frontier in summary["frontier"]:
        if frontier["combined_status"] != "sat":
            continue
        proof, proof_sha = read_record(
            run_root / frontier["proof"], frontier["proof_sha256"]
        )
        selected = tuple(proof["model_targets"])
        if (
            proof_sha != frontier["proof_sha256"]
            or proof.get("status") != "incremental_sat"
            or len(selected) != len(set(selected))
        ):
            raise ValueError("combined SAT proof identity differs")
        prior_hits = [
            index
            for index, type_row in enumerate(job["prior_types"])
            if cold_has_embedding(selected, tuple(type_row["abstract_targets"]))
        ]
        new_hits = [
            index
            for index, type_row in enumerate(job["types"])
            if cold_has_embedding(selected, tuple(type_row["abstract_targets"]))
        ]
        rows.append(
            {
                "original_model_index_zero_based": frontier[
                    "original_model_index_zero_based"
                ],
                "parent_name": frontier["parent_name"],
                "proof_sha256": proof_sha,
                "model_targets": list(selected),
                "old267_hit_indices": prior_hits,
                "old267_hit_type_ids": [
                    job["prior_types"][index]["type_id"] for index in prior_hits
                ],
                "old267_hits": len(prior_hits),
                "new404_hit_indices": new_hits,
                "new404_hits": len(new_hits),
                "full_old267_plus_new404_closed": not prior_hits and not new_hits,
            }
        )
        print(
            {
                "checked": len(rows),
                "old267_hits": len(prior_hits),
                "new404_hits": len(new_hits),
            },
            flush=True,
        )
    counts = Counter(row["full_old267_plus_new404_closed"] for row in rows)
    audit = {
        "schema": "connectplay-paired-combined-sat-prior-closure-audit-v1",
        "verified": True,
        "verified_scope": (
            "All 16 exported incremental SAT witnesses were independently checked "
            "against every old-267 and new-404 abstract incidence type."
        ),
        "job_sha256": job_sha,
        "run_summary_sha256": summary_sha,
        "exported_sat_models": len(rows),
        "closed_models": counts[True],
        "models_rehitting_old267": sum(bool(row["old267_hits"]) for row in rows),
        "models_rehitting_new404": sum(bool(row["new404_hits"]) for row in rows),
        "rows": rows,
        "deviation": (
            "The original refinement scanned only job['types'] (new-404) after "
            "loading the finite old clauses stored by the prior run. Its SAT label "
            "therefore did not establish closure under every job['prior_types'] "
            "member. Any witness with an old-267 hit must be downgraded and rerun "
            "with separation over the union library. Existing UNSAT proofs remain "
            "valid because all asserted clauses are sound exclusions."
        ),
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    audit_sha = write_record(args.output, audit)
    print({"audit_sha256": audit_sha, **audit}, flush=True)


if __name__ == "__main__":
    main()
