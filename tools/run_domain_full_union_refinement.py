"""Resumable per-case triple/four full-union closure; independent audit after each case."""

from __future__ import annotations

import argparse
import json
import resource
import subprocess
import sys
from collections import Counter
from pathlib import Path

import z3

from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import atom_counts, enumerate_embeddings
from tools.audit_four_batch_forcing_incremental_screen import incidence_orbit
from tools.run_four_batch_forcing_incremental_case import four_solver, triple_solver

ROOT = Path(__file__).resolve().parents[1]


def validate_job(path, sha):
    job, actual = read_record(path, sha)
    source, _ = read_record(ROOT / job["source_job"], job["source_job_sha256"])
    if job["schema"] != "connectplay-domain-full-union-job-v1" or actual != sha:
        raise ValueError("job identity differs")
    stripped = [
        {k: row[k] for k in ("type_id", "target_count", "atom_counts", "abstract_targets")}
        for row in job["types"]
    ]
    if stripped != source["prior_types"] + source["types"] or len(stripped) != 785:
        raise ValueError("complete ordered union differs")
    if job["prior_types"] != source["prior_types"] or job["dependencies"] != source["dependencies"]:
        raise ValueError("base dependency binding differs")
    for binding in (source["library"], source["dependencies"]["prior_screen"]["prior_library"]):
        audit, _ = read_record(ROOT / binding["audit"], binding["audit_sha256"])
        _, manifest_sha = read_record(ROOT / binding["manifest"], binding["manifest_sha256"])
        read_record(ROOT / binding["catalog"], binding["catalog_sha256"])
        if audit.get("verified") is not True or audit.get("proof_manifest_sha256") != manifest_sha:
            raise ValueError("library lacks matching cold audit")
    return job


def run_one(job, sha, index, output):
    task = job["tasks"][index]
    solver, variables, pool, counts, source = {"triple": triple_solver, "four": four_solver}[
        task["domain"]
    ](task, job)
    prior, _ = read_record(
        ROOT / task["source_incremental"]["proof"], task["source_incremental"]["proof_sha256"]
    )
    if prior["name"] != task["name"] or prior["status"] != "incremental_sat":
        raise ValueError("historical SAT source differs")
    clauses, seen = [], set()

    def add(type_index, targets):
        family = tuple(targets)
        key = type_index, family
        if key in seen:
            return
        seen.add(key)
        solver.assert_and_track(
            z3.Or([z3.Not(variables[m]) for m in family]), z3.Bool(f"F{len(clauses)}")
        )
        clauses.append([type_index, list(family)])

    # Each historical clause is checked before reuse; no historical SAT claim is trusted.
    for old_index, targets in prior["new_clauses"]:
        if type(old_index) is not int or old_index not in range(518):
            raise ValueError("warm clause index differs")
        union_index = old_index + 267
        row = job["types"][union_index]
        if (
            targets != sorted(set(targets))
            or not set(targets) <= set(pool)
            or len(targets) != row["target_count"]
            or bytes(atom_counts(tuple(targets)))
            not in incidence_orbit(tuple(row["abstract_targets"]))
        ):
            raise ValueError("warm clause incidence differs")
        add(union_index, targets)
    warm = len(clauses)
    rounds = 0
    while True:
        verdict = solver.check()
        if verdict == z3.unsat:
            status, core, selected = (
                "incremental_unsat",
                sorted(str(x) for x in solver.unsat_core()),
                None,
            )
            break
        if verdict != z3.sat:
            raise ValueError(f"solver returned {verdict}")
        rounds += 1
        model = solver.model()
        selected = [m for m in pool if z3.is_true(model.eval(variables[m], model_completion=True))]
        found = False
        for type_index, row in enumerate(job["types"]):
            hits = enumerate_embeddings(tuple(selected), tuple(row["abstract_targets"]))
            if hits:
                before = len(clauses)
                for hit in sorted(hits, key=lambda h: tuple(h["targets"])):
                    add(type_index, hit["targets"])
                if len(clauses) == before:
                    raise ValueError("SAT model violates asserted clause")
                found = True
                break
        if not found:
            status, core = "incremental_sat", None
            break
    proof = {
        "schema": "connectplay-four-batch-incremental-screen-proof-v2",
        "domain": task["domain"],
        "name": task["name"],
        "task_index": index,
        "job_sha256": sha,
        "source": source,
        "baseline_clause_counts": counts,
        "new_clauses": clauses,
        "new_clauses_by_type": dict(
            sorted(Counter(job["types"][i]["type_id"] for i, _ in clauses).items())
        ),
        "separation_rounds": rounds,
        "status": status,
        "unsat_core": core,
        "model_targets": selected,
        "union_clauses_by_library": dict(
            Counter(job["types"][i]["union_library"] for i, _ in clauses)
        ),
        "warm_verified_new518_clauses": warm,
        "full_union_contract": job["contract"],
        "boundary": job["boundary"],
    }
    print(
        {"proof_sha256": write_record(output, proof), "name": task["name"], "status": status},
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    parser.add_argument("--task-index", type=int)
    parser.add_argument("--case-seconds", type=int, default=600)
    parser.add_argument("--domain", choices=["triple", "four"])
    args = parser.parse_args()
    job = validate_job(args.job, args.job_sha256)
    if args.task_index is not None:
        run_one(job, args.job_sha256, args.task_index, args.output)
        return
    args.output.mkdir(exist_ok=True)
    for name in ["results", "audits", "lifecycles", "logs"]:
        (args.output / name).mkdir(exist_ok=True)
    for task in job["tasks"]:
        if args.domain and task["domain"] != args.domain:
            continue
        index = task["task_index"]
        proof = args.output / "results" / f"{index:03d}.json.gz"
        audit = args.output / "audits" / f"{index:03d}.json"
        lifecycle = args.output / "lifecycles" / f"{index:03d}.json"
        if lifecycle.exists():
            continue
        with (args.output / "logs" / f"{index:03d}.log").open("a") as log:
            cmd = [
                sys.executable,
                "-m",
                "tools.run_domain_full_union_refinement",
                str(args.job),
                str(proof),
                "--job-sha256",
                args.job_sha256,
                "--task-index",
                str(index),
            ]
            if not proof.exists():
                proc = subprocess.run(
                    ["timeout", "--signal=TERM", "--kill-after=5", str(args.case_seconds), *cmd],
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
                if proc.returncode:
                    write_record(
                        lifecycle,
                        {
                            "task_index": index,
                            "status": "unknown_worker_exit",
                            "returncode": proc.returncode,
                        },
                    )
                    continue
            proc = subprocess.run(
                [
                    "timeout",
                    "--signal=TERM",
                    "--kill-after=5",
                    str(args.case_seconds),
                    sys.executable,
                    "-m",
                    "tools.audit_domain_full_union_refinement",
                    str(args.job),
                    str(proof),
                    str(audit),
                    "--job-sha256",
                    args.job_sha256,
                    "--task-index",
                    str(index),
                ],
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            if proc.returncode:
                write_record(
                    lifecycle,
                    {"task_index": index, "status": "audit_pending", "returncode": proc.returncode},
                )
                continue
        result, proof_sha = read_record(proof)
        _, audit_sha = read_record(audit)
        row = {
            "task_index": index,
            "name": task["name"],
            "domain": task["domain"],
            "status": result["status"],
            "proof_sha256": proof_sha,
            "audit_sha256": audit_sha,
        }
        write_record(lifecycle, row)
        print(json.dumps(row), flush=True)


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_AS, (8 * 1024**3, 8 * 1024**3))
    main()
