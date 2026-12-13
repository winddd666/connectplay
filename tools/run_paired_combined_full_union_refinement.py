"""Run or resume the corrected paired old-267 plus new-404 union refinement."""

from __future__ import annotations

import argparse
import hashlib
import json
import traceback
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.run_four_batch_forcing_incremental_case import paired_solver, refine


def result_row(result: dict, proof_sha: str) -> dict:
    return {
        "task_index": result["task_index"],
        "name": result["name"],
        "parent_name": result["parent_name"],
        "status": result["status"],
        "union_clauses": len(result["new_clauses"]),
        "separation_rounds": result["separation_rounds"],
        "proof": f"results/{result['name']}.json.gz",
        "proof_sha256": proof_sha,
    }


def run_one(job: dict, job_sha: str, task: dict, output: Path) -> dict:
    solver, variables, pool, baseline_counts, source = paired_solver(task, job)
    clauses, rounds, status, core, model_targets = refine(
        solver, variables, pool, job["types"]
    )
    by_type = Counter(job["types"][index]["type_id"] for index, _ in clauses)
    by_library = Counter(
        job["types"][index]["union_library"] for index, _ in clauses
    )
    proof = {
        "schema": "connectplay-four-batch-incremental-screen-proof-v2",
        "domain": "paired",
        "name": task["name"],
        "parent_name": task["parent_case"]["name"],
        "task_index": task["task_index"],
        "job_sha256": job_sha,
        "source": source,
        "source_finite-old-plus-new-proof": task["source_incremental_proof"],
        "source_finite-old-plus-new-proof_sha256": task[
            "source_incremental_proof_sha256"
        ],
        "baseline_clause_counts": baseline_counts,
        "new_clauses": clauses,
        "new_clauses_by_type": dict(sorted(by_type.items())),
        "union_clauses_by_library": dict(sorted(by_library.items())),
        "separation_rounds": rounds,
        "status": status,
        "unsat_core": core,
        "model_targets": model_targets,
        "compact_clause_semantics": (
            "[union type index, sorted target masks]; indices 0..266 are old267 "
            "and 267..670 are new404"
        ),
        "baseline_validation": (
            "The independently audited prior SAT model and every stored old-267 "
            "clause were rebuilt before full-union separation."
        ),
        "full_union_fresh_model_contract": job["fresh_model_contract"],
    }
    proof_sha = write_record(output, proof)
    return {**proof, "proof_sha256": proof_sha}


def build_frontier(job: dict, rows: dict[int, dict]) -> list[dict]:
    carried = {row["parent_name"]: row for row in job["carried_unsat"]}
    tasks = {task["parent_case"]["name"]: task for task in job["tasks"]}
    frontier = []
    for case in job["cases"]:
        parent_name = case["parent_name"]
        base = {
            "original_model_index_zero_based": case[
                "original_model_index_zero_based"
            ],
            "parent_name": parent_name,
            "shape_class": case["shape_class"],
            "source_lattice": case["source_lattice"],
            "pairing": case["pairing"],
        }
        if parent_name in carried:
            old = carried[parent_name]
            frontier.append(
                {
                    **base,
                    "status": "unsat",
                    "source": "carried_sound_unsat",
                    "source_reason": old.get("reason", "finite-old-plus-new-unsat"),
                    "source_proof": old.get("proof"),
                    "source_proof_sha256": old.get("proof_sha256"),
                }
            )
            continue
        task = tasks[parent_name]
        row = rows.get(task["task_index"])
        if row is None:
            frontier.append({**base, "status": "unknown", "source": "pending"})
        else:
            frontier.append(
                {
                    **base,
                    "status": (
                        "unsat" if row["status"] == "incremental_unsat" else "sat"
                    ),
                    "source": "corrected_full_union_rerun",
                    "union_clauses": row["union_clauses"],
                    "separation_rounds": row["separation_rounds"],
                    "proof": row["proof"],
                    "proof_sha256": row["proof_sha256"],
                }
            )
    return frontier


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    args = parser.parse_args()
    job, job_sha = read_record(args.job.resolve(strict=True), args.job_sha256)
    if (
        job_sha != args.job_sha256
        or job.get("schema")
        != "connectplay-paired-old267-new404-full-union-job-v1"
        or job.get("union_type_counts")
        != {"old267": 267, "new404": 404, "total": 671}
        or len(job.get("tasks", [])) != 16
        or len(job.get("carried_unsat", [])) != 45
        or len(job.get("cases", [])) != 61
    ):
        raise ValueError("corrected full-union job identity differs")
    args.output.mkdir(exist_ok=True)
    results_dir = args.output / "results"
    lifecycles_dir = args.output / "lifecycles"
    checkpoints_dir = args.output / "checkpoints"
    results_dir.mkdir(exist_ok=True)
    lifecycles_dir.mkdir(exist_ok=True)
    checkpoints_dir.mkdir(exist_ok=True)
    rows = {}
    failures = {}
    for task in job["tasks"]:
        index = task["task_index"]
        proof_path = results_dir / f"{task['name']}.json.gz"
        lifecycle_path = lifecycles_dir / f"{index:03d}-{task['name']}.json"
        if proof_path.exists():
            proof, proof_sha = read_record(proof_path)
            if (
                proof.get("job_sha256") != job_sha
                or proof.get("task_index") != index
                or proof.get("name") != task["name"]
                or proof.get("status")
                not in ("incremental_sat", "incremental_unsat")
            ):
                raise ValueError("persisted corrected proof differs")
            row = result_row(proof, proof_sha)
        else:
            try:
                proof = run_one(job, job_sha, task, proof_path)
                row = result_row(proof, proof["proof_sha256"])
            except Exception as error:
                failure = {
                    "task_index": index,
                    "name": task["name"],
                    "error_type": type(error).__name__,
                    "error": str(error),
                    "traceback": traceback.format_exc(),
                }
                failures[index] = failure
                if not lifecycle_path.exists():
                    write_record(lifecycle_path, {"status": "failed", **failure})
                print(json.dumps({"failed": failure}), flush=True)
                continue
        rows[index] = row
        lifecycle = {"status": "completed", **row}
        if lifecycle_path.exists():
            old, _ = read_record(lifecycle_path)
            if old != lifecycle:
                raise ValueError("persisted corrected lifecycle differs")
        else:
            write_record(lifecycle_path, lifecycle)
        frontier = build_frontier(job, rows)
        checkpoint = {
            "schema": "connectplay-paired-full-union-progress-v1",
            "job_sha256": job_sha,
            "completed": len(rows),
            "failed": len(failures),
            "status_counts": dict(
                sorted(Counter(item["status"] for item in frontier).items())
            ),
            "last": row,
        }
        checkpoint_path = checkpoints_dir / f"progress-{len(rows):03d}.json.gz"
        if checkpoint_path.exists():
            old, checkpoint_sha = read_record(checkpoint_path)
            if old != checkpoint:
                raise ValueError("persisted corrected checkpoint differs")
        else:
            checkpoint_sha = write_record(checkpoint_path, checkpoint)
        print(
            json.dumps(
                {"completed": len(rows), "last": row, "checkpoint_sha256": checkpoint_sha}
            ),
            flush=True,
        )
    frontier = build_frontier(job, rows)
    summary = {
        "schema": "connectplay-paired-old267-new404-full-union-summary-v1",
        "job_sha256": job_sha,
        "cases": 61,
        "carried_unsat": 45,
        "scheduled": 16,
        "completed": len(rows),
        "failed": len(failures),
        "status_counts": dict(
            sorted(Counter(item["status"] for item in frontier).items())
        ),
        "frontier": frontier,
        "current_runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": job["boundary"],
    }
    if len(rows) + len(failures) == 16:
        summary_path = args.output / "summary.json"
        if summary_path.exists():
            old, summary_sha = read_record(summary_path)
            if old != summary:
                raise ValueError("persisted corrected summary differs")
        else:
            summary_sha = write_record(summary_path, summary)
        print(json.dumps({"summary_sha256": summary_sha, **summary}), flush=True)


if __name__ == "__main__":
    main()
