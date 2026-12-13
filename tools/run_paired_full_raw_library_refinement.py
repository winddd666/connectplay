"""Checkpoint every fresh-model round of the paired 1410-type experiment."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

import z3

from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import enumerate_embeddings
from tools.analyze_paired_full_union_survivors import ROOT, digest
from tools.prepare_paired_full_raw_library_refinement import enforce_local_envelope
from tools.run_four_batch_forcing_incremental_case import paired_solver


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    args = parser.parse_args()
    enforce_local_envelope()
    job, job_sha = read_record(args.job, args.job_sha256)
    if job["type_counts"] != {"old267": 267, "new404": 404, "raw739": 739, "total": 1410}:
        raise ValueError("type census differs")
    args.output.mkdir(exist_ok=True)
    (args.output / "results").mkdir(exist_ok=True)
    (args.output / "rounds").mkdir(exist_ok=True)
    rows = []
    for task in job["tasks"]:
        index = task["task_index"]
        proof_path = args.output / "results" / f"case-{index:02d}.json.gz"
        if proof_path.exists():
            proof, proof_sha = read_record(proof_path)
            if proof["job_sha256"] != job_sha or proof["task_index"] != index:
                raise ValueError("case resume identity differs")
        else:
            solver, variables, pool, baseline_counts, source = paired_solver(task, job)
            model_binding = task["full_union_model"]
            warm, warm_sha = read_record(
                ROOT / model_binding["proof"], model_binding["proof_sha256"]
            )
            clauses = []
            seen = set()

            def add(compact, seen=seen, clauses=clauses, solver=solver, variables=variables):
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
            round_dir = args.output / "rounds" / f"case-{index:02d}"
            round_dir.mkdir(exist_ok=True)
            completed_rounds = []
            for path in sorted(round_dir.glob("round-*.json.gz")):
                checkpoint, checkpoint_sha = read_record(path)
                if checkpoint["job_sha256"] != job_sha or checkpoint["case_index"] != index:
                    raise ValueError("round checkpoint identity differs")
                for compact in checkpoint["added_clauses"]:
                    add(compact)
                completed_rounds.append(checkpoint_sha)
            while True:
                verdict = solver.check()
                if verdict == z3.unsat:
                    status = "incremental_unsat"
                    model_targets = None
                    core = sorted(str(label) for label in solver.unsat_core())
                    break
                if verdict != z3.sat:
                    raise ValueError(f"solver returned {verdict}")
                model = solver.model()
                selected = tuple(
                    mask
                    for mask in pool
                    if z3.is_true(model.eval(variables[mask], model_completion=True))
                )
                found = []
                scanned = 0
                for type_index, row in enumerate(job["types"]):
                    scanned += 1
                    embeddings = enumerate_embeddings(selected, tuple(row["abstract_targets"]))
                    if embeddings:
                        found = [[type_index, list(e["targets"])] for e in embeddings]
                        break
                if not found:
                    if scanned != 1410:
                        raise ValueError("terminal model not scanned against all types")
                    status = "incremental_sat"
                    model_targets = list(selected)
                    core = None
                    break
                checkpoint = {
                    "job_sha256": job_sha,
                    "case_index": index,
                    "round": len(completed_rounds),
                    "model_targets": list(selected),
                    "types_scanned_before_first_hit": scanned,
                    "added_clauses": found,
                }
                checkpoint_sha = write_record(
                    round_dir / f"round-{len(completed_rounds):04d}.json.gz", checkpoint
                )
                completed_rounds.append(checkpoint_sha)
                for compact in found:
                    add(compact)
                print(
                    {
                        "case": index,
                        "round": len(completed_rounds),
                        "clauses": len(clauses),
                        "type": job["types"][found[0][0]]["type_id"],
                    },
                    flush=True,
                )
            proof = {
                "schema": "connectplay-paired-full-raw1410-proof-v1",
                "job_sha256": job_sha,
                "task_index": index,
                "name": task["name"],
                "source": source,
                "baseline_clause_counts": baseline_counts,
                "warm_proof_sha256": warm_sha,
                "warm_clauses": warm_count,
                "new_clauses": clauses,
                "round_checkpoint_sha256s": completed_rounds,
                "status": status,
                "model_targets": model_targets,
                "unsat_core": core,
                "terminal_sat_scanned_types": 1410 if status == "incremental_sat" else None,
                "clauses_by_library": dict(
                    sorted(Counter(job["types"][i]["union_library"] for i, _ in clauses).items())
                ),
                "boundary": job["boundary"],
            }
            proof_sha = write_record(proof_path, proof)
        row = {
            "case_index": index,
            "parent_name": task["parent_case"]["name"],
            "original_model_index_zero_based": task["full_union_model"][
                "original_model_index_zero_based"
            ],
            "shape_class": task["full_union_model"]["shape_class"],
            "status": proof["status"],
            "clauses": len(proof["new_clauses"]),
            "warm_clauses": proof["warm_clauses"],
            "clauses_by_library": proof["clauses_by_library"],
            "proof": str(proof_path.relative_to(args.output)),
            "proof_sha256": proof_sha,
        }
        rows.append(row)
        print({"completed": len(rows), **row}, flush=True)
    summary = {
        "schema": "connectplay-paired-full-raw1410-summary-v1",
        "job_sha256": job_sha,
        "cases": len(rows),
        "status_counts": dict(sorted(Counter(r["status"] for r in rows).items())),
        "rows": rows,
        "tool_sha256": digest(Path(__file__)),
        "boundary": job["boundary"],
    }
    sha = write_record(args.output / "summary.json", summary)
    print({"summary_sha256": sha, "status_counts": summary["status_counts"]}, flush=True)


if __name__ == "__main__":
    main()
