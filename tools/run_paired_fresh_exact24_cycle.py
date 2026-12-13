"""Run one exact24 attack/minimality cycle on an audited paired closure frontier."""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from pathlib import Path
from time import monotonic

from connectplay.block_search import LocalGame, SearchLimit
from connectplay.immutable_records import read_record, write_record
from tools.run_paired_raw1410_fresh_exact24 import (
    attack,
    residual_result,
    strategy_prune,
)

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_job", type=Path)
    parser.add_argument("source_run", type=Path)
    parser.add_argument("source_audit", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source-job-sha256", required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--max-states", type=int, default=1_000_000)
    parser.add_argument("--process-seconds", type=float, default=10)
    args = parser.parse_args()
    if args.output.exists() or args.max_states < 1 or args.process_seconds <= 0:
        parser.error("new output and positive budgets are required")
    job, job_sha = read_record(args.source_job, args.source_job_sha256)
    summary, summary_sha = read_record(args.source_run / "summary.json")
    audit, audit_sha = read_record(args.source_audit / "audit.json")
    if (
        summary["job_sha256"] != job_sha
        or audit["job_sha256"] != job_sha
        or audit["run_summary_sha256"] != summary_sha
        or not audit["verified"]
        or audit["status_counts"] != summary["status_counts"]
    ):
        raise ValueError("source closure is not fully audited")
    sat_audits = {
        row["case_index"]: row for row in audit["rows"]
        if row["status"] == "incremental_sat"
    }
    binary = args.native.resolve(strict=True)
    native_sha = digest(binary)
    args.output.mkdir(parents=True)
    rows = []
    for source_row in summary["rows"]:
        if source_row["status"] != "incremental_sat":
            continue
        index = source_row["case_index"]
        proof_path = args.source_run / source_row["proof"]
        proof, proof_sha = read_record(proof_path, source_row["proof_sha256"])
        if (
            sat_audits[index]["proof_sha256"] != proof_sha
            or proof["status"] != "incremental_sat"
            or proof["terminal_sat_scanned_types"] != len(job["types"])
        ):
            raise ValueError("terminal SAT source binding differs")
        original = list(LocalGame(24, proof["model_targets"], 1).targets)
        started = monotonic()
        try:
            first, visited = attack(binary, original, args.max_states, args.process_seconds)
        except SearchLimit:
            first, visited, status = None, args.max_states + 1, "unknown_initial_limit"
        else:
            status = "exact24_safe" if first is None else "exact24_unsafe"
        deletion_checks = []
        minimality = []
        if status == "exact24_unsafe":
            current = strategy_prune(original, first["choices"])
            changed = True
            while changed:
                changed = False
                for target in list(current):
                    trial = [value for value in current if value != target]
                    try:
                        found, visit = attack(
                            binary, trial, args.max_states, args.process_seconds
                        )
                    except SearchLimit:
                        deletion_checks.append({"removed": target, "status": "unknown_limit"})
                        continue
                    if found is None:
                        deletion_checks.append({"removed": target, "status": "safe",
                                                "visited": visit})
                        continue
                    current = strategy_prune(trial, found["choices"])
                    deletion_checks.append({"removed": target, "status": "unsafe",
                                            "visited": visit,
                                            "remaining_after_strategy_prune": len(current)})
                    changed = True
                    break
            result_strategy = residual_result(
                binary, current, False, args.max_states, args.process_seconds
            )
            for target in current:
                trial = [value for value in current if value != target]
                try:
                    checked = residual_result(
                        binary, trial, True, args.max_states, args.process_seconds
                    )
                except SearchLimit:
                    minimality.append({"removed": target, "status": "unknown_limit"})
                else:
                    minimality.append({"removed": target, "status": "safe", **checked})
            core = current
        elif status == "exact24_safe":
            core = None
            result_strategy = residual_result(
                binary, original, True, args.max_states, args.process_seconds
            )
        else:
            core = result_strategy = None
        record = {
            "schema": "connectplay-paired-fresh-exact24-cycle-case-v1",
            "source": {"job": str(args.source_job.resolve().relative_to(ROOT)),
                       "job_sha256": job_sha,
                       "summary_sha256": summary_sha, "audit_sha256": audit_sha,
                       "case_index": index,
                       "proof": str(proof_path.resolve().relative_to(ROOT)),
                       "proof_sha256": proof_sha,
                       "shape_class": source_row["shape_class"]},
            "native_sha256": native_sha,
            "budgets": {"max_states": args.max_states,
                        "process_seconds": args.process_seconds},
            "normalized_model_targets": original,
            "status": status,
            "initial_visited": visited,
            "core_targets": core,
            "strategy": result_strategy,
            "deletion_checks": deletion_checks,
            "minimality": minimality,
            "minimality_complete": bool(minimality) and all(
                item["status"] == "safe" for item in minimality
            ),
            "elapsed_seconds": round(monotonic() - started, 3),
            "boundary": "UNKNOWN is inconclusive; only cold-replayed strategies count.",
        }
        path = args.output / f"case-{index:02d}.json.gz"
        sha = write_record(path, record)
        row = {"case_index": index, "shape_class": source_row["shape_class"],
               "status": status, "model_targets": len(original),
               "core_targets": len(core) if core else None,
               "minimality_complete": record["minimality_complete"],
               "result": path.name, "result_sha256": sha,
               "elapsed_seconds": record["elapsed_seconds"]}
        rows.append(row)
        print(row, flush=True)
    result = {
        "schema": "connectplay-paired-fresh-exact24-cycle-summary-v1",
        "source_job": str(args.source_job.resolve().relative_to(ROOT)),
        "source_job_sha256": job_sha,
        "source_summary_sha256": summary_sha,
        "source_audit_sha256": audit_sha,
        "source_type_count": len(job["types"]),
        "native": str(binary), "native_sha256": native_sha,
        "budgets": {"max_states": args.max_states,
                    "process_seconds": args.process_seconds},
        "cases": len(rows),
        "status_counts": dict(sorted(Counter(row["status"] for row in rows).items())),
        "rows": rows, "tool_sha256": digest(Path(__file__)),
        "boundary": "UNKNOWN is inconclusive; exact24_safe requires cold replay.",
    }
    sha = write_record(args.output / "summary.json", result)
    print({"summary_sha256": sha, "status_counts": result["status_counts"]}, flush=True)


if __name__ == "__main__":
    main()
