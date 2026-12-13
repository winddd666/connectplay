"""Run exactly one frozen novel-triple case in an isolated child process."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.prove_novel_structural_forcing_screen import solve_triple


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expected_name(task: dict) -> str:
    return f"novel-{task['sequence']:03d}-triple-{task['case']['name']}"


def recover_row(task: dict, proof_path: Path) -> dict:
    case = task["case"]
    proof, proof_sha = read_record(proof_path)
    clauses = proof.get("novel_clauses")
    core = proof.get("unsat_core")
    if (
        proof.get("schema") != "connectplay-novel-structural-forcing-proof-v1"
        or proof.get("domain") != "triple"
        or proof.get("parent_name") != case["name"]
        or proof.get("parent_proof_file") != case["proof_file"]
        or proof.get("parent_proof_file_sha256") != case["proof_file_sha256"]
        or proof.get("shape_class") != case["shape_class"]
        or proof.get("source_lattice") != case["source_lattice"]
        or proof.get("status") not in ("novel_sat", "novel_unsat")
        or proof.get("parent_sequence") != case["parent_sequence"]
        or proof.get("triple_subgroup") != case["triple_subgroup"]
        or proof.get("triple_subgroup_mod3_kernel")
        != case["triple_subgroup_mod3_kernel"]
        or not isinstance(clauses, list)
        or not isinstance(proof.get("novel_clauses_by_type"), dict)
        or not isinstance(proof.get("separation_rounds"), int)
        or (core is not None and not isinstance(core, list))
    ):
        raise ValueError("single-case proof identity differs")
    for row in clauses:
        if (
            not isinstance(row, list)
            or len(row) != 2
            or not isinstance(row[0], int)
            or not isinstance(row[1], list)
        ):
            raise ValueError("single-case compact clause differs")
    if proof["status"] == "novel_sat" and core is not None:
        raise ValueError("SAT single-case proof has an UNSAT core")
    return {
        "name": expected_name(task),
        "domain": "triple",
        "parent_name": case["name"],
        "shape_class": case["shape_class"],
        "source_lattice": case["source_lattice"],
        "status": proof["status"],
        "novel_clauses": len(clauses),
        "novel_clauses_by_type": proof["novel_clauses_by_type"],
        "separation_rounds": proof["separation_rounds"],
        "unsat_core_clauses": None if core is None else len(core),
        "proof_file": proof_path.name,
        "proof_file_sha256": proof_sha,
        "parent_sequence": case["parent_sequence"],
        "triple_subgroup": case["triple_subgroup"],
        "triple_subgroup_mod3_kernel": case["triple_subgroup_mod3_kernel"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    parser.add_argument("--job-sha256", required=True)
    parser.add_argument("--task-index", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--row-output", type=Path, required=True)
    parser.add_argument("--expected-cpu", type=int, required=True)
    parser.add_argument("--address-limit-bytes", type=int, required=True)
    args = parser.parse_args()

    os.setpriority(os.PRIO_PROCESS, 0, 19)
    resource.setrlimit(
        resource.RLIMIT_AS,
        (args.address_limit_bytes, args.address_limit_bytes),
    )
    if os.sched_getaffinity(0) != {args.expected_cpu}:
        raise ValueError("single-case child is not pinned to its assigned CPU")
    if args.address_limit_bytes != 8 * 1024**3:
        raise ValueError("single-case address-space limit differs")
    if args.output.exists() or args.row_output.exists():
        parser.error("single-case output paths must be new")

    job_path = args.job.resolve(strict=True)
    job, job_sha = read_record(job_path, args.job_sha256)
    if (
        job.get("schema") != "connectplay-novel-triple-remote-job-v2"
        or job_sha != args.job_sha256
        or job.get("lanes") != 4
        or job.get("address_limit_bytes_per_child") != args.address_limit_bytes
        or job.get("remaining_triple_cases") != len(job.get("tasks", []))
        or not 0 <= args.task_index < len(job["tasks"])
    ):
        raise ValueError("single-case frozen job identity differs")
    source_root = job_path.parent
    catalog, catalog_sha = read_record(
        source_root / job["types_file"], job["types_file_sha256"]
    )
    compact_types = [
        {
            "type_id": row["type_id"],
            "target_count": row["target_count"],
            "abstract_targets": row["abstract_targets"],
        }
        for row in catalog["types"]
    ]
    if len(compact_types) != 267 or catalog_sha != job["types_file_sha256"]:
        raise ValueError("single-case forcing catalog differs")

    task_row = job["tasks"][args.task_index]
    task = (
        task_row["sequence"],
        task_row["case"],
        (
            str(source_root / job["depth7_proof_root"]),
            str(source_root / job["depth6_proof_root"]),
        ),
        task_row["source_row"],
        compact_types,
        str(args.output),
    )
    args.output.mkdir(parents=True)
    row = solve_triple(task)
    proof_path = args.output / row["proof_file"]
    recovered = recover_row(task_row, proof_path)
    if row != recovered:
        raise ValueError("single-case returned and recovered rows differ")
    row_sha = write_record(args.row_output, recovered)
    print(
        json.dumps(
            {
                "name": recovered["name"],
                "status": recovered["status"],
                "proof_sha256": recovered["proof_file_sha256"],
                "row_sha256": row_sha,
                "worker_sha256": digest(Path(__file__)),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
