"""Cold-replay completed three-domain four-batch incremental screen results."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from itertools import permutations
from pathlib import Path

import z3

from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import atom_counts, enumerate_embeddings
from tools.run_four_batch_forcing_incremental_case import (
    four_solver,
    paired_solver,
    triple_solver,
)

ROOT = Path(__file__).resolve().parents[1]


@cache
def incidence_orbit(abstract_targets: tuple[int, ...]):
    return frozenset(
        bytes(atom_counts(tuple(abstract_targets[index] for index in order)))
        for order in permutations(range(len(abstract_targets)))
    )


def audit_one(payload):
    task, result_row, job, run_root_text = payload
    run_root = Path(run_root_text)
    proof, proof_sha = read_record(
        run_root / result_row["proof"], result_row["proof_sha256"]
    )
    if (
        proof.get("schema")
        != "connectplay-four-batch-incremental-screen-proof-v2"
        or proof_sha != result_row["proof_sha256"]
        or proof.get("job_sha256") != result_row["job_sha256"]
        or proof.get("task_index") != task["task_index"]
        or proof.get("name") != task["name"]
        or proof.get("domain") != task["domain"]
        or proof.get("status") != result_row["result_status"]
    ):
        raise ValueError("incremental proof identity differs")
    builders = {"paired": paired_solver, "triple": triple_solver, "four": four_solver}
    solver, variables, pool, baseline_counts, source = builders[task["domain"]](
        task, job
    )
    if proof["baseline_clause_counts"] != baseline_counts or proof["source"] != source:
        raise ValueError("incremental baseline replay differs")
    pool_set = set(pool)
    seen = set()
    by_type = Counter()
    clauses = []
    for compact in proof["new_clauses"]:
        if not isinstance(compact, list) or len(compact) != 2:
            raise ValueError("incremental compact clause differs")
        type_index, target_list = compact
        if type(type_index) is not int or type_index not in range(len(job["types"])):
            raise ValueError("incremental type index differs")
        targets = tuple(target_list)
        type_row = job["types"][type_index]
        key = type_index, targets
        if (
            key in seen
            or targets != tuple(sorted(targets))
            or len(set(targets)) != len(targets)
            or len(targets) != type_row["target_count"]
            or not set(targets) <= pool_set
            or bytes(atom_counts(targets))
            not in incidence_orbit(tuple(type_row["abstract_targets"]))
        ):
            raise ValueError("incremental clause is not a new-library embedding")
        seen.add(key)
        clauses.append(targets)
        by_type[type_row["type_id"]] += 1
    if (
        len(clauses) != result_row["new_clauses"]
        or dict(sorted(by_type.items())) != proof["new_clauses_by_type"]
        or proof["separation_rounds"] != result_row["separation_rounds"]
    ):
        raise ValueError("incremental clause aggregate differs")
    for index, targets in enumerate(clauses):
        solver.assert_and_track(
            z3.Or([z3.Not(variables[mask]) for mask in targets]),
            z3.Bool(f"F{index}"),
        )

    if proof["status"] == "incremental_unsat":
        core = proof["unsat_core"]
        prefix_by_count = {
            "paired": {
                "coverage": "L",
                "pair_forks": "P",
                "forcing_embeddings": "Q",
                "depth5_clauses": "D",
                "depth6_clauses": "S",
                "depth7_clauses": "T",
                "prior_novel_clauses": "O",
            },
            "triple": {
                "coverage": "L",
                "pair_forks": "P",
                "depth6_clauses": "B",
                "depth7_clauses": "T",
                "prior_novel_clauses": "O",
            },
            "four": {
                "coverage": "L",
                "pair_forks": "P",
                "exact_local_game_cores": "E",
            },
        }[task["domain"]]
        valid_labels = {
            f"{prefix_by_count[name]}{index}"
            for name, count in baseline_counts.items()
            for index in range(count)
        } | {f"F{index}" for index in range(len(clauses))}
        if (
            not core
            or core != sorted(set(core))
            or any(label not in valid_labels for label in core)
            or proof["model_targets"] is not None
            or solver.check() != z3.unsat
        ):
            raise ValueError("incremental UNSAT replay differs")
    elif proof["status"] == "incremental_sat":
        selected = tuple(proof["model_targets"])
        if proof["unsat_core"] is not None or len(selected) != len(set(selected)):
            raise ValueError("incremental SAT fields differ")
        selected_set = set(selected)
        if not selected_set <= pool_set:
            raise ValueError("incremental SAT model lies outside the target pool")
        solver.add(
            [
                variables[mask]
                if mask in selected_set
                else z3.Not(variables[mask])
                for mask in pool
            ]
        )
        if solver.check() != z3.sat:
            raise ValueError("incremental SAT model violates replayed clauses")
        for type_row in job["types"]:
            if enumerate_embeddings(selected, tuple(type_row["abstract_targets"])):
                raise ValueError("incremental SAT model still contains a new type")
    else:
        raise ValueError("incremental status differs")
    return {
        "task_index": task["task_index"],
        "name": task["name"],
        "domain": task["domain"],
        "status": proof["status"],
        "new_clauses": len(clauses),
        "proof_sha256": proof_sha,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 8:
        parser.error("a new audit output and 1..8 workers are required")
    job, job_sha = read_record(args.job.resolve(strict=True), args.job_sha256)
    library = job["library"]
    new_manifest, new_manifest_sha = read_record(
        ROOT / library["manifest"], library["manifest_sha256"]
    )
    new_audit, new_audit_sha = read_record(
        ROOT / library["audit"], library["audit_sha256"]
    )
    new_catalog, new_catalog_sha = read_record(
        ROOT / library["catalog"], library["catalog_sha256"]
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
    four = job["dependencies"]["four_exact"]
    _top12, top12_sha = read_record(
        ROOT / four["top12_manifest"], four["top12_manifest_sha256"]
    )
    top12_audit, top12_audit_sha = read_record(
        ROOT / four["top12_audit"], four["top12_audit_sha256"]
    )
    batch_audit, batch_audit_sha = read_record(
        ROOT / four["ranks13_899_audit"], four["ranks13_899_audit_sha256"]
    )
    if (
        new_manifest_sha != library["manifest_sha256"]
        or new_audit_sha != library["audit_sha256"]
        or new_catalog_sha != library["catalog_sha256"]
        or new_audit.get("verified") is not True
        or new_audit.get("proof_manifest_sha256") != new_manifest_sha
        or new_manifest.get("forcing_types") != len(job["types"])
        or [
            {
                "type_id": row["type_id"],
                "target_count": row["target_count"],
                "atom_counts": row["atom_counts"],
                "abstract_targets": row["abstract_targets"],
            }
            for row in new_catalog["types"]
        ]
        != job["types"]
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
        or old_manifest.get("forcing_types") != len(job["prior_types"])
        or [
            {
                "type_id": row["type_id"],
                "target_count": row["target_count"],
                "atom_counts": row["atom_counts"],
                "abstract_targets": row["abstract_targets"],
            }
            for row in old_catalog["types"]
        ]
        != job["prior_types"]
        or top12_sha != four["top12_manifest_sha256"]
        or top12_audit_sha != four["top12_audit_sha256"]
        or top12_audit.get("verified") is not True
        or top12_audit.get("probe_manifest_sha256") != top12_sha
        or batch_audit_sha != four["ranks13_899_audit_sha256"]
        or batch_audit.get("verified") is not True
        or batch_audit.get("cases") != 887
    ):
        raise ValueError("incremental screen dependency binding differs")
    run_root = args.run.resolve(strict=True)
    summary, summary_sha = read_record(run_root / "summary.json")
    if (
        job.get("schema") != "connectplay-four-batch-incremental-screen-job-v2"
        or job_sha != args.job_sha256
        or summary.get("schema") != "connectplay-four-batch-incremental-run-v1"
        or summary.get("job_sha256") != job_sha
        or summary.get("completed") + summary.get("failed") != len(job["tasks"])
        or summary.get("tasks") != len(job["tasks"])
    ):
        raise ValueError("incremental screen run binding differs")
    tasks = {row["task_index"]: row for row in job["tasks"]}
    work = []
    for row in summary["completed_rows"]:
        bound = {**row, "job_sha256": job_sha}
        work.append((tasks[row["task_index"]], bound, job, str(run_root)))
    audited = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, row in enumerate(executor.map(audit_one, work, chunksize=1), 1):
            audited.append(row)
            if index % 10 == 0 or index == len(work):
                print(json.dumps({"audited": index, "total": len(work)}), flush=True)
    audited.sort(key=lambda row: row["task_index"])
    counts = {
        domain: dict(
            sorted(
                Counter(
                    row["status"] for row in audited if row["domain"] == domain
                ).items()
            )
        )
        for domain in ("paired", "triple", "four")
    }
    if counts != summary["domain_result_status_counts"]:
        raise ValueError("incremental screen audited totals differ")
    args.output.mkdir(parents=True)
    audit = {
        "schema": "connectplay-four-batch-incremental-screen-audit-v1",
        "verified": True,
        "job_sha256": job_sha,
        "run_summary_sha256": summary_sha,
        "completed": len(audited),
        "failed": summary["failed"],
        "domain_result_status_counts": counts,
        "new_clauses": sum(row["new_clauses"] for row in audited),
        "rows": audited,
        "current_auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "Every completed result reconstructs its baseline, cold-checks "
        "all prior and new incidence clauses, and independently verifies its final "
        "SAT model or UNSAT verdict. Failed tasks remain UNKNOWN.",
    }
    audit_sha = write_record(args.output / "audit.json", audit)
    print(json.dumps({"audit_sha256": audit_sha, **audit}), flush=True)


if __name__ == "__main__":
    main()
