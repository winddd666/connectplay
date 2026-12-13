"""Independently replay every reported score from the paired transport heuristic."""

from __future__ import annotations

import argparse
import hashlib
import json
from itertools import pairwise
from pathlib import Path

from connectplay.immutable_records import write_record
from connectplay.label_transport import map_targets, permutation
from tools.screen_paired_safe_transport import covers, load_paired_rows, real_lines

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("log", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    inventory = json.loads(args.inventory.read_text())
    if inventory.get("schema") != "connectplay-paired-safe-family-inventory-v1":
        raise ValueError("wrong paired source inventory")
    source = ROOT / inventory["search_input"]["file"]
    if (
        digest(source) != inventory["search_input"]["sha256"]
        or source.stat().st_size != inventory["search_input"]["bytes"]
    ):
        raise ValueError("heuristic search input changed")
    families = {row["search_index"]: row for row in inventory["families"]}
    rows, screen_sources = load_paired_rows()
    lines = {}
    events = []
    for number, raw in enumerate(args.log.read_text().splitlines(), 1):
        event = json.loads(raw)
        if event.get("event") == "budget_exhausted":
            events.append(event)
            continue
        row_index = event["case_index"]
        family_index = event["family_index"]
        mapping = permutation(24, event["permutation"])
        if row_index not in range(324) or family_index not in families:
            raise ValueError("heuristic event points outside the frozen problem")
        if row_index not in lines:
            lines[row_index] = real_lines(rows[row_index])
        targets = map_targets(24, families[family_index]["targets"], mapping)
        covered = sum(
            any(target & mask == target for mask in line for target in targets)
            for line in lines[row_index]
        )
        if covered != event["covered"]:
            raise ValueError(f"reported score differs on log line {number}")
        if event["event"] == "candidate" and (
            covered != 96 or not covers(lines[row_index], targets)
        ):
            raise ValueError("false full-cover candidate")
        events.append(event)
    if not events or events[-1].get("event") not in {"budget_exhausted", "candidate"}:
        raise ValueError("heuristic log has no terminal event")
    improvements = [event for event in events if event.get("event") == "improvement"]
    if any(
        left["covered"] >= right["covered"]
        or left["evaluations"] >= right["evaluations"]
        for left, right in pairwise(improvements)
    ):
        raise ValueError("reported improvements are not strict and chronological")
    best = max((event["covered"] for event in events if "case_index" in event), default=-1)
    terminal = events[-1]
    if terminal["covered"] != best:
        raise ValueError("terminal best differs from independently replayed events")
    result = {
        "schema": "connectplay-paired-safe-transport-heuristic-audit-v1",
        "inventory_file": str(args.inventory.resolve()),
        "inventory_sha256": digest(args.inventory),
        "search_input_sha256": digest(source),
        "heuristic_log_file": str(args.log.resolve()),
        "heuristic_log_sha256": digest(args.log),
        "events": len(events),
        "improvements": len(improvements),
        "distinct_rebuilt_cases": len(lines),
        "best_covered_rooted_g7_lines": best,
        "terminal": terminal,
        "all_reported_permutations_are_bijections": True,
        "all_reported_scores_independently_rebuilt": True,
        "paired_screen_sources": screen_sources,
        "no_candidate_found": not any(event.get("event") == "candidate" for event in events),
        "budget_exhaustion_is_not_an_exclusion": True,
        "source_files": {
            str(Path(__file__).relative_to(ROOT)): digest(Path(__file__)),
            "tools/screen_paired_safe_transport.py": digest(
                ROOT / "tools/screen_paired_safe_transport.py"
            ),
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_record(args.output, result)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
