"""Mine distinct exact24 attack cores from one model via varied deletion orders."""

from __future__ import annotations

import argparse
import hashlib
import random
from collections import Counter
from pathlib import Path
from time import monotonic

from connectplay.block_search import LocalGame, SearchLimit, replay_local
from connectplay.immutable_records import read_record, write_record
from tools.mine_paired_large_forcing_survivors import refined_incidence_key
from tools.run_paired_raw1410_fresh_exact24 import attack, residual_result

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ordered(values, rng, mode):
    values = list(values)
    if mode == "forward":
        return values
    if mode == "reverse":
        return list(reversed(values))
    rng.shuffle(values)
    return values


def strategy_prune(targets, choices, rng, mode):
    current = list(targets)
    for target in ordered(current, rng, mode):
        trial = [value for value in current if value != target]
        try:
            replay_local(24, trial, choices, False)
        except ValueError:
            continue
        current = trial
    return current


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_job", type=Path)
    parser.add_argument("source_run", type=Path)
    parser.add_argument("source_audit", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source-job-sha256", required=True)
    parser.add_argument("--case-index", type=int, required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--seeds", type=int, default=16)
    parser.add_argument("--max-states", type=int, default=1_000_000)
    parser.add_argument("--process-seconds", type=float, default=10)
    args = parser.parse_args()
    if args.output.exists() or args.seeds < 2:
        parser.error("new output and at least two orders required")
    job, job_sha = read_record(args.source_job, args.source_job_sha256)
    summary, summary_sha = read_record(args.source_run / "summary.json")
    audit, audit_sha = read_record(args.source_audit / "audit.json")
    if (summary["job_sha256"] != job_sha or audit["run_summary_sha256"] != summary_sha
            or not audit["verified"]):
        raise ValueError("source closure is not audited")
    row = next(row for row in summary["rows"] if row["case_index"] == args.case_index)
    audited = next(row for row in audit["rows"] if row["case_index"] == args.case_index)
    proof_path = args.source_run / row["proof"]
    proof, proof_sha = read_record(proof_path, row["proof_sha256"])
    if (row["status"] != "incremental_sat" or audited["proof_sha256"] != proof_sha
            or proof["terminal_sat_scanned_types"] != len(job["types"])):
        raise ValueError("selected source case is not a cold-audited SAT frontier")
    original = list(LocalGame(24, proof["model_targets"], 1).targets)
    binary = args.native.resolve(strict=True)
    native_sha = digest(binary)
    args.output.mkdir(parents=True)
    seen = {}
    rows = []
    for seed in range(args.seeds):
        started = monotonic()
        rng = random.Random(seed)
        mode = "forward" if seed == 0 else "reverse" if seed == 1 else "shuffle"
        first, _ = attack(binary, original, args.max_states, args.process_seconds)
        if first is None:
            raise ValueError("source model unexpectedly became exact24 safe")
        current = strategy_prune(original, first["choices"], rng, mode)
        checks = []
        changed = True
        while changed:
            changed = False
            for target in ordered(current, rng, mode):
                trial = [value for value in current if value != target]
                try:
                    found, visited = attack(binary, trial, args.max_states,
                                            args.process_seconds)
                except SearchLimit:
                    checks.append({"removed": target, "status": "unknown_limit"})
                    continue
                if found is None:
                    checks.append({"removed": target, "status": "safe",
                                   "visited": visited})
                    continue
                current = strategy_prune(trial, found["choices"], rng, mode)
                checks.append({"removed": target, "status": "unsafe", "visited": visited,
                               "remaining_after_strategy_prune": len(current)})
                changed = True
                break
        signature = refined_incidence_key(tuple(current))
        duplicate_of = seen.get(signature)
        if duplicate_of is None:
            seen[signature] = seed
            strategy = residual_result(binary, current, False, args.max_states,
                                       args.process_seconds)
            minimality = []
            for target in current:
                trial = [value for value in current if value != target]
                try:
                    checked = residual_result(binary, trial, True, args.max_states,
                                              args.process_seconds)
                except SearchLimit:
                    minimality.append({"removed": target, "status": "unknown_limit"})
                else:
                    minimality.append({"removed": target, "status": "safe", **checked})
        else:
            strategy = minimality = None
        record = {"schema": "connectplay-paired-exact24-alternative-core-v1",
                  "source": {"job": str(args.source_job.resolve().relative_to(ROOT)),
                             "job_sha256": job_sha, "summary_sha256": summary_sha,
                             "audit_sha256": audit_sha, "case_index": args.case_index,
                             "proof": str(proof_path.resolve().relative_to(ROOT)),
                             "proof_sha256": proof_sha},
                  "seed": seed, "order_mode": mode, "native_sha256": native_sha,
                  "budgets": {"max_states": args.max_states,
                              "process_seconds": args.process_seconds},
                  "normalized_model_targets": original, "core_targets": current,
                  "atom_counts": list(signature), "duplicate_of_seed": duplicate_of,
                  "strategy": strategy, "minimality": minimality,
                  "minimality_complete": minimality is not None and all(
                      item["status"] == "safe" for item in minimality),
                  "deletion_checks": checks,
                  "elapsed_seconds": round(monotonic() - started, 3),
                  "boundary": "UNKNOWN deletion checks retain targets and imply no result."}
        path = args.output / f"seed-{seed:03d}.json.gz"
        sha = write_record(path, record)
        result_row = {"seed": seed, "mode": mode, "core_targets": len(current),
                      "union_cells": len(set(
                          i for mask in current for i in range(24) if mask >> i & 1
                      )),
                      "duplicate_of_seed": duplicate_of,
                      "minimality_complete": record["minimality_complete"],
                      "result": path.name, "result_sha256": sha,
                      "elapsed_seconds": record["elapsed_seconds"]}
        rows.append(result_row)
        print(result_row, flush=True)
    result = {"schema": "connectplay-paired-exact24-alternative-core-summary-v1",
              "source_job_sha256": job_sha, "source_summary_sha256": summary_sha,
              "source_audit_sha256": audit_sha, "source_case_index": args.case_index,
              "source_proof_sha256": proof_sha, "native_sha256": native_sha,
              "orders": len(rows), "unique_types": len(seen),
              "core_size_counts": dict(sorted(Counter(r["core_targets"] for r in rows).items())),
              "rows": rows, "tool_sha256": digest(Path(__file__)),
              "boundary": "Only unique rows with replayed strategies are reusable types."}
    sha = write_record(args.output / "summary.json", result)
    print({"summary_sha256": sha, "orders": len(rows), "unique_types": len(seen)}, flush=True)


if __name__ == "__main__":
    main()
