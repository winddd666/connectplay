"""Cold-replay a large-type fresh paired model and every learned incidence clause."""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from pathlib import Path

import z3

from connectplay.immutable_records import read_record, write_record
from tools.audit_paired_large_forcing_checkpointed import ROOT, cold_has_embedding
from tools.prepare_paired_large_refinement import DEFAULT_JOB
from tools.run_four_batch_forcing_incremental_case import paired_solver


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("proof", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    job, job_sha = read_record(args.job)
    proof, proof_sha = read_record(args.proof)
    old, _ = read_record(DEFAULT_JOB, job["prior_job_sha256"])
    if (
        proof["job_sha256"] != job_sha
        or job["prior_types"] != old["prior_types"]
        or job["types"][:671] != old["prior_types"] + old["types"]
        or job.get("full_library_separation") is not True
        or job["dependencies"] != old["dependencies"]
    ):
        raise ValueError("fresh refinement library binding differs")
    for item, type_row in zip(job["large_type_audits"], job["types"][671:], strict=True):
        audit, _ = read_record(ROOT / item["audit"], item["audit_sha256"])
        if (
            audit["result"]["status"] != "proved"
            or audit["identity"]["minimization_sha256"] != item["minimization_sha256"]
        ):
            raise ValueError("large type cold binding differs")
        snapshot = args.job.parent / "cold-snapshot-r1"
        row, _ = read_record(
            snapshot / "minimized" / f"minimize-{item['index']:03d}.json.gz",
            item["minimization_sha256"],
        )
        if any(
            type_row[key] != row[key] for key in ("target_count", "atom_counts", "abstract_targets")
        ):
            raise ValueError("large type atoms differ")
    task = job["tasks"][proof["task_index"]]
    if task["name"] != proof["name"] or task["domain"] != "paired":
        raise ValueError("fresh task identity differs")
    original = next(
        row for row in old["tasks"] if row["parent_case"]["name"] == task["parent_case"]["name"]
    )
    if any(task[key] != original[key] for key in original if key not in ("name", "task_index")):
        raise ValueError("fresh task geometry differs")
    solver, variables, pool, counts, source = paired_solver(task, job)
    if counts != proof["baseline_clause_counts"] or source != proof["source"]:
        raise ValueError("fresh baseline differs")
    seen = set()
    by_type = Counter()
    for index, (kind, family) in enumerate(proof["new_clauses"]):
        if type(kind) is not int or not 0 <= kind < len(job["types"]):
            raise ValueError("invalid type index")
        row = job["types"][kind]
        key = kind, tuple(family)
        if (
            key in seen
            or family != sorted(set(family))
            or not set(family) <= set(pool)
            or len(family) != row["target_count"]
            or not cold_has_embedding(tuple(family), tuple(row["abstract_targets"]))
        ):
            raise ValueError("learned clause is not a new incidence embedding")
        seen.add(key)
        by_type[row["type_id"]] += 1
        solver.assert_and_track(
            z3.Or([z3.Not(variables[mask]) for mask in family]), z3.Bool(f"F{index}")
        )
    if dict(by_type) != proof["new_clauses_by_type"]:
        raise ValueError("clause type counts differ")
    if proof["status"] == "incremental_sat":
        selected = proof["model_targets"]
        if (
            selected != sorted(set(selected))
            or not set(selected) <= set(pool)
            or proof["unsat_core"] is not None
        ):
            raise ValueError("invalid fresh SAT model")
        solver.add(
            [variables[mask] if mask in selected else z3.Not(variables[mask]) for mask in pool]
        )
        if solver.check() != z3.sat:
            raise ValueError("fresh model violates reconstructed solver")
        if any(
            cold_has_embedding(tuple(selected), tuple(row["abstract_targets"]))
            for row in job["types"]
        ):
            raise ValueError("fresh model still contains a forbidden type")
    elif proof["status"] == "incremental_unsat":
        if proof["model_targets"] is not None or solver.check() != z3.unsat:
            raise ValueError("fresh UNSAT replay differs")
    else:
        raise ValueError("unexpected fresh status")
    payload = {
        "schema": "connectplay-paired-large-fresh-refinement-audit-v1",
        "verified": True,
        "job_sha256": job_sha,
        "proof_sha256": proof_sha,
        "status": proof["status"],
        "new_clauses": len(seen),
        "clauses_by_type": dict(by_type),
        "auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "Verifies fresh geometry, clauses and final SAT/UNSAT only. "
        "Library source/tree audits remain separate; SAT is not local safety.",
    }
    print(write_record(args.output, payload), payload)


if __name__ == "__main__":
    main()
