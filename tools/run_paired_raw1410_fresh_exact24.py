"""Probe and shrink the nine exact-24 games left by the 1410-type closure.

Every positive result carries a strategy checked by the independent Python
replayer.  A search limit is recorded as UNKNOWN and is never interpreted as
a game result.
"""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from pathlib import Path
from time import monotonic

from connectplay.block_native import NativeLocalGame
from connectplay.block_residual import ResidualLocalGame, replay_residual
from connectplay.block_search import LocalGame, SearchLimit, replay_local
from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "certificates/defense-paired-safe-transport-v1/full-raw1410-refinement-v1"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strategy_prune(targets: list[int], choices: list[list[int]]) -> list[int]:
    """Remove every target unnecessary for this already checked strategy."""
    current = list(targets)
    for target in list(current):
        trial = [value for value in current if value != target]
        try:
            replay_local(24, trial, choices, False)
        except ValueError:
            continue
        current = trial
    return current


def attack(binary: Path, targets: list[int], max_states: int, seconds: float):
    game = NativeLocalGame(
        24, targets, max_states, binary=binary, process_timeout=seconds
    )
    if game.safe():
        return None, game.visited
    choices = game.certificate(False)
    checked = replay_local(24, list(game.targets), choices, False)
    return {"targets": list(game.targets), "choices": choices, "checked_states": checked}, game.visited


def residual_result(binary: Path, targets: list[int], defender: bool, max_states: int,
                    seconds: float):
    game = ResidualLocalGame(
        24, targets, max_states, binary=binary, process_timeout=seconds
    )
    safe = game.safe()
    if safe is not defender:
        raise ValueError("requested residual certificate has the wrong winner")
    certificate = game.certificate(defender)
    checked = replay_residual(24, targets, certificate, defender)
    return {
        "safe": safe,
        "visited": game.visited,
        "certificate": certificate,
        "checked_states": checked,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--max-states", type=int, default=1_000_000)
    parser.add_argument("--process-seconds", type=float, default=20)
    args = parser.parse_args()
    if args.output.exists() or args.max_states < 1 or args.process_seconds <= 0:
        parser.error("a new output path and positive budgets are required")
    binary = args.native.resolve(strict=True)
    native_sha = digest(binary)
    job, job_sha = read_record(SOURCE / "job.json.gz")
    summary, summary_sha = read_record(SOURCE / "run-local-r1/summary.json")
    audit, audit_sha = read_record(SOURCE / "independent-audit-r1/audit.json")
    if (
        job_sha != summary["job_sha256"]
        or audit["run_summary_sha256"] != summary_sha
        or not audit["verified"]
        or summary["status_counts"] != {"incremental_sat": 9, "incremental_unsat": 1}
    ):
        raise ValueError("1410-type source closure is not the audited nine-case frontier")
    audited = {
        row["case_index"]: row for row in audit["rows"]
        if row["status"] == "incremental_sat"
    }
    args.output.mkdir(parents=True)
    rows = []
    for source_row in summary["rows"]:
        if source_row["status"] != "incremental_sat":
            continue
        index = source_row["case_index"]
        proof_path = SOURCE / "run-local-r1" / source_row["proof"]
        proof, proof_sha = read_record(proof_path, source_row["proof_sha256"])
        if (
            index not in audited
            or audited[index]["binding"]["proof_sha256"] != proof_sha
            or proof["status"] != "incremental_sat"
            or proof["terminal_sat_scanned_types"] != 1410
        ):
            raise ValueError("terminal SAT source binding differs")
        original = list(LocalGame(24, proof["model_targets"], 1).targets)
        started = monotonic()
        calls = []
        try:
            first, visited = attack(binary, original, args.max_states, args.process_seconds)
        except SearchLimit:
            first = None
            visited = args.max_states + 1
            status = "unknown_initial_limit"
        else:
            status = "exact24_safe" if first is None else "exact24_unsafe"
        calls.append({"kind": "initial", "target_count": len(original), "visited": visited,
                      "status": status})
        final_attack = None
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
                        found, visited = attack(
                            binary, trial, args.max_states, args.process_seconds
                        )
                    except SearchLimit:
                        deletion_checks.append({"removed": target, "status": "unknown_limit",
                                                "visited": args.max_states + 1})
                        continue
                    if found is None:
                        deletion_checks.append({"removed": target, "status": "safe",
                                                "visited": visited})
                        continue
                    current = strategy_prune(trial, found["choices"])
                    deletion_checks.append({"removed": target, "status": "unsafe",
                                            "visited": visited,
                                            "remaining_after_strategy_prune": len(current)})
                    changed = True
                    break
            final_attack = residual_result(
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
            final_attack = residual_result(
                binary, original, True, args.max_states, args.process_seconds
            )
        else:
            core = None
        record = {
            "schema": "connectplay-paired-raw1410-fresh-exact24-case-v1",
            "source": {
                "job_sha256": job_sha,
                "summary_sha256": summary_sha,
                "audit_sha256": audit_sha,
                "case_index": index,
                "proof": str(proof_path.relative_to(ROOT)),
                "proof_sha256": proof_sha,
                "shape_class": source_row["shape_class"],
            },
            "native_sha256": native_sha,
            "budgets": {"max_states": args.max_states,
                        "process_seconds": args.process_seconds},
            "normalized_model_targets": original,
            "status": status,
            "core_targets": core,
            "attack": final_attack,
            "deletion_checks": deletion_checks,
            "minimality": minimality,
            "minimality_complete": bool(minimality) and all(
                row["status"] == "safe" for row in minimality
            ),
            "elapsed_seconds": round(monotonic() - started, 3),
            "boundary": "UNKNOWN is inconclusive; only independently replayed strategies count.",
        }
        path = args.output / f"case-{index:02d}.json.gz"
        sha = write_record(path, record)
        row = {
            "case_index": index,
            "shape_class": source_row["shape_class"],
            "status": status,
            "model_targets": len(original),
            "core_targets": len(core) if core is not None else None,
            "minimality_complete": record["minimality_complete"],
            "result": path.name,
            "result_sha256": sha,
            "elapsed_seconds": record["elapsed_seconds"],
        }
        rows.append(row)
        print(row, flush=True)
    result = {
        "schema": "connectplay-paired-raw1410-fresh-exact24-summary-v1",
        "source_job_sha256": job_sha,
        "source_summary_sha256": summary_sha,
        "source_audit_sha256": audit_sha,
        "native": str(binary),
        "native_sha256": native_sha,
        "budgets": {"max_states": args.max_states, "process_seconds": args.process_seconds},
        "cases": len(rows),
        "status_counts": dict(sorted(Counter(row["status"] for row in rows).items())),
        "rows": rows,
        "tool_sha256": digest(Path(__file__)),
        "boundary": "UNKNOWN is inconclusive; exact24_safe requires a replayed defense.",
    }
    sha = write_record(args.output / "summary.json", result)
    print({"summary_sha256": sha, "status_counts": result["status_counts"]}, flush=True)


if __name__ == "__main__":
    main()
