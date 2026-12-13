"""Checkpoint varied-order exact24 cores without factorial canonicalization."""

from __future__ import annotations

import argparse
import hashlib
import random
from collections import Counter
from pathlib import Path
from time import monotonic

from connectplay.block_search import LocalGame, SearchLimit
from connectplay.immutable_records import read_record, write_record
from tools.audit_paired_retry_forcing_types import cold_has_embedding
from tools.run_paired_raw1410_fresh_exact24 import attack, residual_result

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def order(values, seed):
    values = list(values)
    if seed == 0:
        return values, "forward"
    if seed == 1:
        return list(reversed(values)), "reverse"
    if seed == 2:
        return sorted(values, key=lambda x: (x.bit_count(), x)), "size_ascending"
    if seed == 3:
        return sorted(values, key=lambda x: (-x.bit_count(), x)), "size_descending"
    random.Random(seed).shuffle(values)
    return values, "shuffle"


def abstract_family(targets):
    vertices = sorted({i for mask in targets for i in range(24) if mask >> i & 1})
    labels = {old: new for new, old in enumerate(vertices)}
    abstract = sorted(sum(1 << labels[i] for i in vertices if mask >> i & 1)
                      for mask in targets)
    return abstract, vertices


def isomorphic(targets, abstract):
    vertices = {i for mask in targets for i in range(24) if mask >> i & 1}
    return (len(targets) == len(abstract)
            and len(vertices) == max((m.bit_length() for m in abstract), default=0)
            and cold_has_embedding(tuple(targets), tuple(abstract)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_job", type=Path)
    parser.add_argument("source_run", type=Path)
    parser.add_argument("source_audit", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source-job-sha256", required=True)
    parser.add_argument("--case-index", type=int, required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--seeds", type=int, default=8)
    parser.add_argument("--max-states", type=int, default=1_000_000)
    parser.add_argument("--process-seconds", type=float, default=10)
    args = parser.parse_args()
    if args.output.exists() or args.seeds < 4:
        parser.error("new output and at least four orders required")
    job, job_sha = read_record(args.source_job, args.source_job_sha256)
    summary, summary_sha = read_record(args.source_run / "summary.json")
    audit, audit_sha = read_record(args.source_audit / "audit.json")
    if (summary["job_sha256"] != job_sha or audit["run_summary_sha256"] != summary_sha
            or not audit["verified"]):
        raise ValueError("source closure is not audited")
    row = next(r for r in summary["rows"] if r["case_index"] == args.case_index)
    checked = next(r for r in audit["rows"] if r["case_index"] == args.case_index)
    proof_path = args.source_run / row["proof"]
    proof, proof_sha = read_record(proof_path, row["proof_sha256"])
    if (row["status"] != "incremental_sat" or checked["proof_sha256"] != proof_sha
            or proof["terminal_sat_scanned_types"] != len(job["types"])):
        raise ValueError("source case is not a cold-audited SAT model")
    original = list(LocalGame(24, proof["model_targets"], 1).targets)
    binary = args.native.resolve(strict=True)
    native_sha = digest(binary)
    args.output.mkdir(parents=True)
    unique_abstracts = []
    rows = []
    for seed in range(args.seeds):
        started = monotonic()
        deletion_order, mode = order(original, seed)
        current = list(original)
        decisions = []
        for step, target in enumerate(deletion_order):
            trial = [value for value in current if value != target]
            try:
                found, visited = attack(binary, trial, args.max_states,
                                        args.process_seconds)
            except SearchLimit:
                decisions.append({"step": step, "removed": target,
                                  "status": "unknown_limit"})
                continue
            status = "safe" if found is None else "unsafe"
            decisions.append({"step": step, "removed": target,
                              "status": status, "visited": visited})
            if found is not None:
                current = trial
        abstract, vertex_map = abstract_family(current)
        duplicate_of = next((old_seed for old_seed, old in unique_abstracts
                             if isomorphic(current, old)), None)
        # Publish the expensive deletion outcome before certificate generation.
        raw = {"schema": "connectplay-paired-exact24-alternative-raw-checkpoint-v1",
               "source_job_sha256": job_sha, "source_proof_sha256": proof_sha,
               "seed": seed, "order_mode": mode, "core_targets": current,
               "abstract_targets": abstract, "source_vertices": vertex_map,
               "duplicate_of_seed": duplicate_of, "deletion_checks": decisions}
        raw_path = args.output / f"seed-{seed:03d}-raw.json.gz"
        raw_sha = write_record(raw_path, raw)
        if duplicate_of is None:
            unique_abstracts.append((seed, abstract))
            strategy = residual_result(binary, current, False, args.max_states,
                                       args.process_seconds)
            minimality = []
            for target in current:
                trial = [value for value in current if value != target]
                try:
                    result = residual_result(binary, trial, True, args.max_states,
                                             args.process_seconds)
                except SearchLimit:
                    minimality.append({"removed": target, "status": "unknown_limit"})
                else:
                    minimality.append({"removed": target, "status": "safe", **result})
        else:
            strategy = minimality = None
        record = {"schema": "connectplay-paired-exact24-alternative-core-v2",
                  "source": {"job": str(args.source_job.resolve().relative_to(ROOT)),
                             "job_sha256": job_sha, "summary_sha256": summary_sha,
                             "audit_sha256": audit_sha, "case_index": args.case_index,
                             "proof": str(proof_path.resolve().relative_to(ROOT)),
                             "proof_sha256": proof_sha},
                  "seed": seed, "order_mode": mode, "native_sha256": native_sha,
                  "budgets": {"max_states": args.max_states,
                              "process_seconds": args.process_seconds},
                  "normalized_model_targets": original, "core_targets": current,
                  "abstract_targets": abstract, "source_vertices": vertex_map,
                  "duplicate_of_seed": duplicate_of, "strategy": strategy,
                  "minimality": minimality,
                  "minimality_complete": minimality is not None and all(
                      r["status"] == "safe" for r in minimality),
                  "deletion_checkpoint_sha256": raw_sha,
                  "elapsed_seconds": round(monotonic() - started, 3),
                  "boundary": "UNKNOWN deletion checks retain targets and imply no result."}
        path = args.output / f"seed-{seed:03d}.json.gz"
        sha = write_record(path, record)
        result_row = {"seed": seed, "mode": mode, "core_targets": len(current),
                      "union_cells": len(vertex_map), "duplicate_of_seed": duplicate_of,
                      "minimality_complete": record["minimality_complete"],
                      "raw_checkpoint_sha256": raw_sha, "result": path.name,
                      "result_sha256": sha, "elapsed_seconds": record["elapsed_seconds"]}
        rows.append(result_row)
        print(result_row, flush=True)
    result = {"schema": "connectplay-paired-exact24-alternative-core-summary-v2",
              "source_job_sha256": job_sha, "source_summary_sha256": summary_sha,
              "source_audit_sha256": audit_sha, "source_case_index": args.case_index,
              "source_proof_sha256": proof_sha, "native_sha256": native_sha,
              "orders": len(rows), "unique_types": len(unique_abstracts),
              "core_size_counts": dict(sorted(Counter(r["core_targets"] for r in rows).items())),
              "rows": rows, "tool_sha256": digest(Path(__file__)),
              "boundary": "Every expensive deletion pass is checkpointed before proof generation."}
    sha = write_record(args.output / "summary.json", result)
    print({"summary_sha256": sha, "orders": len(rows),
           "unique_types": len(unique_abstracts)}, flush=True)


if __name__ == "__main__":
    main()
