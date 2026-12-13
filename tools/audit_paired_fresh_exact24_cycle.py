"""Cold replay one generic paired exact24 frontier cycle and its tamper controls."""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from pathlib import Path

from connectplay.block_residual import replay_residual
from connectplay.block_search import LocalGame
from connectplay.immutable_records import read_record, write_record
from tools.audit_paired_raw1410_fresh_exact24 import tamper_checks

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    summary, summary_sha = read_record(args.run / "summary.json")
    source_job, source_job_sha = read_record(ROOT / summary["source_job"],
                                             summary["source_job_sha256"])
    # Every case binds its exact source proof; no runner code is imported here.
    args.output.mkdir(parents=True)
    rows = []
    tampered = Counter()
    for row in summary["rows"]:
        record, record_sha = read_record(args.run / row["result"], row["result_sha256"])
        proof, proof_sha = read_record(ROOT / record["source"]["proof"],
                                       record["source"]["proof_sha256"])
        if (
            record["source"]["job_sha256"] != source_job_sha
            or proof["status"] != "incremental_sat"
            or proof["terminal_sat_scanned_types"] != len(source_job["types"])
            or record["normalized_model_targets"]
            != list(LocalGame(24, proof["model_targets"], 1).targets)
        ):
            raise ValueError("source model binding differs")
        strategy = record["strategy"]
        minimality_checked = 0
        if record["status"] == "exact24_unsafe":
            core = record["core_targets"]
            if not core or not set(core) <= set(record["normalized_model_targets"]):
                raise ValueError("attack core is not a model subfamily")
            states = replay_residual(24, core, strategy["certificate"], False)
            if states != strategy["checked_states"] or strategy["safe"]:
                raise ValueError("attack replay differs")
            tampered.update(tamper_checks(core, strategy["certificate"], False))
            for check in record["minimality"]:
                if check["status"] != "safe":
                    continue
                smaller = [value for value in core if value != check["removed"]]
                checked = replay_residual(24, smaller, check["certificate"], True)
                if checked != check["checked_states"] or not check["safe"]:
                    raise ValueError("minimality defense replay differs")
                minimality_checked += 1
            if record["minimality_complete"] != (minimality_checked == len(core)):
                raise ValueError("minimality flag differs")
        elif record["status"] == "exact24_safe":
            core = record["normalized_model_targets"]
            states = replay_residual(24, core, strategy["certificate"], True)
            if states != strategy["checked_states"] or not strategy["safe"]:
                raise ValueError("defense replay differs")
            tampered.update(tamper_checks(core, strategy["certificate"], True))
        elif record["status"].startswith("unknown_"):
            core, states = [], 0
        else:
            raise ValueError("invalid exact24 status")
        checked_row = {"schema": "connectplay-paired-fresh-exact24-cycle-case-audit-v1",
                       "verified": True, "case_index": row["case_index"],
                       "result_sha256": record_sha, "status": record["status"],
                       "core_targets": len(core), "checked_states": states,
                       "minimality_defenses_replayed": minimality_checked}
        sha = write_record(args.output / f"case-{row['case_index']:02d}.json", checked_row)
        rows.append({**checked_row, "audit_sha256": sha})
        print(rows[-1], flush=True)
    result = {"schema": "connectplay-paired-fresh-exact24-cycle-cold-audit-v1",
              "verified": True, "run_summary_sha256": summary_sha,
              "source_job_sha256": source_job_sha, "cases": len(rows),
              "status_counts": dict(sorted(Counter(r["status"] for r in rows).items())),
              "attack_states": sum(r["checked_states"] for r in rows),
              "minimality_defenses_replayed": sum(
                  r["minimality_defenses_replayed"] for r in rows),
              "tamper_rejections": dict(sorted(tampered.items())),
              "rows": rows, "tool_sha256": digest(Path(__file__)),
              "boundary": "UNKNOWN remains inconclusive; every claimed winner was cold replayed."}
    sha = write_record(args.output / "audit.json", result)
    print({"audit_sha256": sha, "status_counts": result["status_counts"]}, flush=True)


if __name__ == "__main__":
    main()
