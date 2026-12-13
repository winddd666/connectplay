"""Prepare audited, independent forcing-tree tasks from the 48-cell batch."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EXPLORATION = ROOT / (
    "certificates/defense-four-batch-forcing-v1/exploration-v1/"
    "canonical-types.json.gz"
)
DEFAULT_AUDIT = ROOT / (
    "certificates/defense-four-tile-defense-v1/"
    "deployment-ranks13-899-v4/remote-run-r1/"
    "independent-audit-v1/audit.json"
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--exploration", type=Path, default=DEFAULT_EXPLORATION)
    parser.add_argument("--batch-audit", type=Path, default=DEFAULT_AUDIT)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output directory must be new")
    exploration_path = args.exploration.resolve(strict=True)
    audit_path = args.batch_audit.resolve(strict=True)
    exploration, exploration_sha = read_record(exploration_path)
    audit, audit_sha = read_record(audit_path)
    source = exploration["batch_source"]
    if (
        exploration.get("schema")
        != "connectplay-four-batch-forcing-type-exploration-v1"
        or len(exploration.get("new_types", [])) != 731
        or audit.get("schema") != "connectplay-four-tile-cover-batch-audit-v1"
        or audit.get("verified") is not True
        or audit.get("cases") != 887
        or audit.get("status_counts")
        != {
            "excluded_local_games": 118,
            "unknown_local_budget": 1,
            "unknown_template_time": 768,
        }
        or audit.get("batch_summary_sha256") != source["batch_summary_sha256"]
    ):
        raise ValueError("exploration and independent batch audit are not bound")
    args.output.mkdir(parents=True)
    cases = []
    by_count = Counter()
    for index, row in enumerate(exploration["new_types"], 1):
        by_count[row["target_count"]] += 1
        name = f"forcing-{index:04d}-t{row['target_count']}"
        task = {
            "schema": "connectplay-four-batch-forcing-task-v1",
            "sequence": index,
            "name": name,
            "target_count": row["target_count"],
            "union_cells": row["union_cells"],
            "atom_counts": row["atom_counts"],
            "observed_cores": row["observed_cores"],
            "observed_statuses": row["observed_statuses"],
            "representative": row["representative"],
            "maximum_maker_moves": 8,
            "verified_board_sizes": [24, 36, 48],
            "exploration_sha256": exploration_sha,
            "batch_audit_sha256": audit_sha,
        }
        task_path = args.output / f"{name}.json.gz"
        task_sha = write_record(task_path, task)
        cases.append(
            {
                "sequence": index,
                "name": name,
                "target_count": row["target_count"],
                "task": task_path.name,
                "task_sha256": task_sha,
            }
        )
    expected = {4: 1, 5: 16, 6: 98, 7: 241, 8: 375}
    if dict(sorted(by_count.items())) != expected:
        raise ValueError("new forcing type counts differ")
    manifest = {
        "schema": "connectplay-four-batch-forcing-task-manifest-v1",
        "scope": "all new canonical 4--8-target types learned in the audited "
        "48-cell ranks 13--899 exact batch",
        "exploration": str(exploration_path.relative_to(ROOT)),
        "exploration_sha256": exploration_sha,
        "batch_audit": str(audit_path.relative_to(ROOT)),
        "batch_audit_sha256": audit_sha,
        "batch_summary_sha256": source["batch_summary_sha256"],
        "cases_count": len(cases),
        "input_type_counts": {str(key): value for key, value in expected.items()},
        "maximum_maker_moves": 8,
        "verified_board_sizes": [24, 36, 48],
        "cases": cases,
        "required_tool_sha256": {
            "tools/run_four_batch_forcing_type.py": hashlib.sha256(
                (ROOT / "tools/run_four_batch_forcing_type.py").read_bytes()
            ).hexdigest()
        },
        "boundary": "Tasks require an explicit inclusion-minimal Maker tree. "
        "A later audit must bind every result and replay source attack evidence.",
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "cases": len(cases),
                "input_type_counts": manifest["input_type_counts"],
                "manifest_sha256": manifest_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
