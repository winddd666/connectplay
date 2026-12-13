"""Run fresh-model closure for the 1410 library plus nine exact24 types."""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from pathlib import Path

import z3

from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import enumerate_embeddings
from tools.analyze_paired_full_union_survivors import ROOT
from tools.run_four_batch_forcing_incremental_case import paired_solver


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    job, job_sha = read_record(args.job, args.job_sha256)
    if len(job["types"]) != 1419 or job["type_counts"].get("fresh_exact24") != 9:
        raise ValueError("expanded type census differs")
    args.output.mkdir(parents=True)
    (args.output / "results").mkdir()
    (args.output / "rounds").mkdir()
    rows = []
    for task in job["tasks"]:
        index = task["task_index"]
        solver, variables, pool, baseline_counts, source = paired_solver(task, job)
        warm, warm_sha = read_record(
            ROOT / task["full_union_model"]["proof"],
            task["full_union_model"]["proof_sha256"],
        )
        clauses = []
        seen = set()

        def add(compact):
            type_index, family = compact
            key = type_index, tuple(family)
            if key in seen:
                raise ValueError("duplicate learned clause")
            seen.add(key)
            label = f"F{len(clauses)}"
            solver.assert_and_track(
                z3.Or([z3.Not(variables[mask]) for mask in family]), z3.Bool(label)
            )
            clauses.append([type_index, list(family)])

        for type_index, family in warm["new_clauses"]:
            add([task["warm_type_remapping"][type_index], family])
        warm_count = len(clauses)
        checkpoints = []
        while True:
            verdict = solver.check()
            if verdict == z3.unsat:
                status, model_targets = "incremental_unsat", None
                core = sorted(str(label) for label in solver.unsat_core())
                break
            if verdict != z3.sat:
                raise ValueError(f"solver returned {verdict}")
            model = solver.model()
            selected = tuple(
                mask for mask in pool
                if z3.is_true(model.eval(variables[mask], model_completion=True))
            )
            found = []
            for type_index, row in enumerate(job["types"]):
                embeddings = enumerate_embeddings(selected, tuple(row["abstract_targets"]))
                if embeddings:
                    found = [[type_index, list(embedding["targets"])] for embedding in embeddings]
                    break
            if not found:
                status, model_targets, core = "incremental_sat", list(selected), None
                break
            checkpoint = {
                "schema": "connectplay-paired-raw1410-exact24-round-v1",
                "job_sha256": job_sha,
                "case_index": index,
                "round": len(checkpoints),
                "model_targets": list(selected),
                "types_scanned_before_first_hit": type_index + 1,
                "added_clauses": found,
            }
            path = args.output / "rounds" / f"case-{index:02d}-round-{len(checkpoints):04d}.json.gz"
            checkpoint_sha = write_record(path, checkpoint)
            checkpoints.append(checkpoint_sha)
            for compact in found:
                add(compact)
            print({"case": index, "round": len(checkpoints), "type":
                   job["types"][found[0][0]]["type_id"]}, flush=True)
        proof = {
            "schema": "connectplay-paired-raw1410-exact24-proof-v1",
            "job_sha256": job_sha,
            "task_index": index,
            "source_1410_case_index": task["source_1410_case_index"],
            "name": task["name"],
            "source": source,
            "baseline_clause_counts": baseline_counts,
            "warm_proof_sha256": warm_sha,
            "warm_clauses": warm_count,
            "new_clauses": clauses,
            "round_checkpoint_sha256s": checkpoints,
            "status": status,
            "model_targets": model_targets,
            "unsat_core": core,
            "terminal_sat_scanned_types": 1419 if status == "incremental_sat" else None,
            "clauses_by_library": dict(sorted(Counter(
                job["types"][i]["union_library"] for i, _ in clauses
            ).items())),
            "boundary": job["boundary"],
        }
        proof_path = args.output / "results" / f"case-{index:02d}.json.gz"
        proof_sha = write_record(proof_path, proof)
        row = {
            "case_index": index,
            "source_1410_case_index": task["source_1410_case_index"],
            "shape_class": task["full_union_model"]["shape_class"],
            "status": status,
            "clauses": len(clauses),
            "warm_clauses": warm_count,
            "clauses_by_library": proof["clauses_by_library"],
            "proof": str(proof_path.relative_to(args.output)),
            "proof_sha256": proof_sha,
        }
        rows.append(row)
        print({"completed": len(rows), **row}, flush=True)
    summary = {
        "schema": "connectplay-paired-raw1410-exact24-summary-v1",
        "job_sha256": job_sha,
        "cases": len(rows),
        "status_counts": dict(sorted(Counter(row["status"] for row in rows).items())),
        "rows": rows,
        "tool_sha256": digest(Path(__file__)),
        "boundary": job["boundary"],
    }
    sha = write_record(args.output / "summary.json", summary)
    print({"summary_sha256": sha, "status_counts": summary["status_counts"]}, flush=True)


if __name__ == "__main__":
    main()
