"""Cold replay the exact-24 strategies for the nine 1410-library survivors."""

from __future__ import annotations

import argparse
import copy
import hashlib
from collections import Counter
from pathlib import Path

from connectplay.block_residual import replay_residual
from connectplay.block_search import LocalGame
from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "certificates/defense-paired-safe-transport-v1/full-raw1410-refinement-v1"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rejected(size, targets, certificate, defender):
    try:
        replay_residual(size, targets, certificate, defender)
    except ValueError:
        return True
    return False


def tamper_checks(targets, certificate, defender):
    checks = {}
    wrong_side = copy.deepcopy(certificate)
    wrong_side["defender"] = not defender
    checks["wrong_side"] = rejected(24, targets, wrong_side, defender)
    wrong_size = copy.deepcopy(certificate)
    wrong_size["size"] = 22
    checks["wrong_size"] = rejected(24, targets, wrong_size, defender)
    wrong_target = copy.deepcopy(certificate)
    wrong_target["targets"] = list(wrong_target["targets"]) + [1 << 24]
    checks["invalid_target"] = rejected(24, targets, wrong_target, defender)
    missing = copy.deepcopy(certificate)
    if not missing["choices"]:
        raise ValueError("nontrivial certificate unexpectedly has no choices")
    missing["choices"].pop(0)
    checks["missing_choice"] = rejected(24, targets, missing, defender)
    if not all(checks.values()):
        raise ValueError("tampered certificate was accepted")
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("audit output must be new")
    summary, summary_sha = read_record(args.run / "summary.json")
    source_job, source_job_sha = read_record(SOURCE / "job.json.gz")
    source_summary, source_summary_sha = read_record(SOURCE / "run-local-r1/summary.json")
    source_audit, source_audit_sha = read_record(SOURCE / "independent-audit-r1/audit.json")
    if (
        summary["source_job_sha256"] != source_job_sha
        or summary["source_summary_sha256"] != source_summary_sha
        or summary["source_audit_sha256"] != source_audit_sha
        or not source_audit["verified"]
        or summary["cases"] != 9
    ):
        raise ValueError("source frontier binding differs")
    source_rows = {row["case_index"]: row for row in source_summary["rows"]}
    args.output.mkdir(parents=True)
    rows = []
    tampered = Counter()
    for summary_row in summary["rows"]:
        index = summary_row["case_index"]
        record, record_sha = read_record(
            args.run / summary_row["result"], summary_row["result_sha256"]
        )
        source_row = source_rows[index]
        proof, proof_sha = read_record(
            SOURCE / "run-local-r1" / source_row["proof"], source_row["proof_sha256"]
        )
        if (
            record["source"]["proof_sha256"] != proof_sha
            or proof["status"] != "incremental_sat"
            or proof["terminal_sat_scanned_types"] != 1410
            or record["normalized_model_targets"]
            != list(LocalGame(24, proof["model_targets"], 1).targets)
        ):
            raise ValueError("case source model differs")
        checked_states = 0
        minimality_checked = 0
        if record["status"] == "exact24_unsafe":
            core = record["core_targets"]
            if not core or not set(core) <= set(record["normalized_model_targets"]):
                raise ValueError("attack core is not a source-model subfamily")
            attack = record["attack"]
            checked_states = replay_residual(24, core, attack["certificate"], False)
            if checked_states != attack["checked_states"] or attack["safe"]:
                raise ValueError("attack replay differs")
            tests = tamper_checks(core, attack["certificate"], False)
            tampered.update(tests)
            for check in record["minimality"]:
                if check["status"] != "safe":
                    continue
                smaller = [value for value in core if value != check["removed"]]
                states = replay_residual(24, smaller, check["certificate"], True)
                if states != check["checked_states"] or not check["safe"]:
                    raise ValueError("minimality defense replay differs")
                minimality_checked += 1
            if record["minimality_complete"] != (minimality_checked == len(core)):
                raise ValueError("minimality completeness flag differs")
        elif record["status"] == "exact24_safe":
            defense = record["attack"]
            checked_states = replay_residual(
                24, record["normalized_model_targets"], defense["certificate"], True
            )
            if checked_states != defense["checked_states"] or not defense["safe"]:
                raise ValueError("defense replay differs")
            tests = tamper_checks(
                record["normalized_model_targets"], defense["certificate"], True
            )
            tampered.update(tests)
        elif not record["status"].startswith("unknown_"):
            raise ValueError("invalid exact24 status")
        audit_row = {
            "schema": "connectplay-paired-raw1410-fresh-exact24-case-audit-v1",
            "verified": True,
            "case_index": index,
            "result_sha256": record_sha,
            "status": record["status"],
            "core_targets": len(record["core_targets"] or []),
            "checked_states": checked_states,
            "minimality_defenses_replayed": minimality_checked,
        }
        audit_sha = write_record(args.output / f"case-{index:02d}.json", audit_row)
        rows.append({**audit_row, "audit_sha256": audit_sha})
        print(rows[-1], flush=True)
    result = {
        "schema": "connectplay-paired-raw1410-fresh-exact24-cold-audit-v1",
        "verified": True,
        "run_summary_sha256": summary_sha,
        "source_job_sha256": source_job_sha,
        "source_summary_sha256": source_summary_sha,
        "source_audit_sha256": source_audit_sha,
        "cases": len(rows),
        "status_counts": dict(sorted(Counter(row["status"] for row in rows).items())),
        "attack_states": sum(row["checked_states"] for row in rows),
        "minimality_defenses_replayed": sum(
            row["minimality_defenses_replayed"] for row in rows
        ),
        "tamper_rejections": dict(sorted(tampered.items())),
        "rows": rows,
        "tool_sha256": digest(Path(__file__)),
        "boundary": "UNKNOWN remains inconclusive; every claimed winner was cold replayed.",
    }
    sha = write_record(args.output / "audit.json", result)
    print({"audit_sha256": sha, "status_counts": result["status_counts"]}, flush=True)


if __name__ == "__main__":
    main()
