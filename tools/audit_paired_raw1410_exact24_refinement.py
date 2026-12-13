"""Independently replay the 1419-type paired fresh-model closure."""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import permutations, product
from pathlib import Path

import z3

from connectplay.block_residual import replay_residual
from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import atom_counts, targets_from_atoms
from tools.analyze_paired_full_union_survivors import ROOT
from tools.audit_paired_retry_forcing_types import cold_has_embedding
from tools.run_four_batch_forcing_incremental_case import paired_solver


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@lru_cache(maxsize=None)
def cold_canonical(targets: tuple[int, ...]) -> tuple[int, ...]:
    """Independent color refinement followed by exact within-color ordering."""
    labels = tuple(mask.bit_count() for mask in targets)
    while True:
        signatures = []
        for i in range(len(targets)):
            pairs = Counter(
                (labels[j], (targets[i] & targets[j]).bit_count())
                for j in range(len(targets)) if j != i
            )
            signatures.append((labels[i], tuple(sorted(pairs.items()))))
        rank = {value: i for i, value in enumerate(sorted(set(signatures)))}
        updated = tuple(rank[value] for value in signatures)
        if len(set(updated)) == len(set(labels)):
            labels = updated
            break
        labels = updated
    groups = defaultdict(list)
    for i, label in enumerate(labels):
        groups[label].append(i)
    return min(
        atom_counts(tuple(targets[i] for block in ordering for i in block))
        for ordering in product(*(
            permutations(tuple(groups[label])) for label in sorted(groups)
        ))
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    job, job_sha = read_record(args.job, args.job_sha256)
    old_job, old_job_sha = read_record(
        ROOT / job["source_1410_job"], job["source_1410_job_sha256"]
    )
    library, library_sha = read_record(
        ROOT / job["exact24_library"], job["exact24_library_sha256"]
    )
    if (
        job["types"][:1410] != old_job["types"]
        or job["types"][1410:] != library["types"]
        or len(job["types"]) != 1419
        or not library["verified"]
        or library["types_count"] != 9
    ):
        raise ValueError("1419 source library identity differs")
    source_replays = []
    new_signatures = set()
    old_signatures = {cold_canonical(tuple(row["abstract_targets"])) for row in old_job["types"]}
    for row in library["types"]:
        source, source_sha = read_record(
            ROOT / row["source_replay"], row["source_replay_sha256"]
        )
        states = replay_residual(
            24, source["source_targets"], source["source_attack"], False
        )
        signature = cold_canonical(tuple(source["source_targets"]))
        abstract = tuple(targets_from_atoms(signature))
        if (
            states != source["checked_states"]
            or signature != tuple(row["atom_counts"])
            or abstract != tuple(row["abstract_targets"])
            or not cold_has_embedding(tuple(source["source_targets"]), abstract)
            or signature in old_signatures
            or signature in new_signatures
        ):
            raise ValueError("new exact24 type source or incidence differs")
        new_signatures.add(signature)
        source_replays.append({"type_id": row["type_id"], "states": states,
                               "source_replay_sha256": source_sha})
    summary, summary_sha = read_record(args.run / "summary.json")
    if summary["job_sha256"] != job_sha or summary["cases"] != 9:
        raise ValueError("run summary identity differs")
    tasks = {task["task_index"]: task for task in job["tasks"]}
    args.output.mkdir(parents=True)
    rows = []
    for summary_row in summary["rows"]:
        index = summary_row["case_index"]
        task = tasks[index]
        proof, proof_sha = read_record(
            args.run / summary_row["proof"], summary_row["proof_sha256"]
        )
        if proof["job_sha256"] != job_sha or proof["task_index"] != index:
            raise ValueError("case proof identity differs")
        solver, variables, pool, baseline_counts, source = paired_solver(task, job)
        if baseline_counts != proof["baseline_clause_counts"] or source != proof["source"]:
            raise ValueError("baseline solver reconstruction differs")
        pool_set = set(pool)
        seen = set()
        by_library = Counter()
        for clause_index, (type_index, family) in enumerate(proof["new_clauses"]):
            if type(type_index) is not int or type_index not in range(1419):
                raise ValueError("learned type index is invalid")
            key = type_index, tuple(family)
            abstract = tuple(job["types"][type_index]["abstract_targets"])
            if (
                key in seen
                or family != sorted(set(family))
                or not set(family) <= pool_set
                or not cold_has_embedding(tuple(family), abstract)
            ):
                raise ValueError("learned clause is not an exact incidence copy")
            seen.add(key)
            by_library[job["types"][type_index]["union_library"]] += 1
            solver.assert_and_track(
                z3.Or([z3.Not(variables[mask]) for mask in family]),
                z3.Bool(f"F{clause_index}"),
            )
        if dict(sorted(by_library.items())) != proof["clauses_by_library"]:
            raise ValueError("library clause counts differ")
        if proof["status"] == "incremental_unsat":
            if proof["model_targets"] is not None or solver.check() != z3.unsat:
                raise ValueError("UNSAT replay differs")
            model_size = None
            rescanned = None
        elif proof["status"] == "incremental_sat":
            selected = proof["model_targets"]
            if selected != sorted(set(selected)) or not set(selected) <= pool_set:
                raise ValueError("terminal model is invalid")
            solver.add([
                variables[mask] if mask in selected else z3.Not(variables[mask])
                for mask in pool
            ])
            if solver.check() != z3.sat:
                raise ValueError("terminal model cannot be pinned")
            if any(cold_has_embedding(tuple(selected), tuple(row["abstract_targets"]))
                   for row in job["types"]):
                raise ValueError("terminal SAT model contains a forbidden type")
            model_size, rescanned = len(selected), 1419
        else:
            raise ValueError("invalid closure status")
        audit_row = {
            "schema": "connectplay-paired-raw1410-exact24-case-audit-v1",
            "verified": True,
            "case_index": index,
            "proof_sha256": proof_sha,
            "status": proof["status"],
            "checked_learned_clauses": len(seen),
            "clauses_by_library": dict(sorted(by_library.items())),
            "model_targets": model_size,
            "terminal_types_rescanned": rescanned,
        }
        audit_sha = write_record(args.output / f"case-{index:02d}.json", audit_row)
        rows.append({**audit_row, "audit_sha256": audit_sha})
        print(rows[-1], flush=True)
    result = {
        "schema": "connectplay-paired-raw1410-exact24-cold-audit-v1",
        "verified": True,
        "job_sha256": job_sha,
        "run_summary_sha256": summary_sha,
        "source_1410_job_sha256": old_job_sha,
        "exact24_library_sha256": library_sha,
        "source_replays": source_replays,
        "cases": len(rows),
        "status_counts": dict(sorted(Counter(row["status"] for row in rows).items())),
        "rows": rows,
        "tool_sha256": digest(Path(__file__)),
        "boundary": job["boundary"],
    }
    sha = write_record(args.output / "audit.json", result)
    print({"audit_sha256": sha, "status_counts": result["status_counts"]}, flush=True)


if __name__ == "__main__":
    main()
