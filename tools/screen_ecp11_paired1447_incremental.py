"""Extend the bound ECP11 paired containment screen from 1439 to 1447 types."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from time import monotonic

from connectplay.immutable_records import read_record, write_record
from connectplay.strip_edge_coupled import edge_coupled_pair_targets
from tools.screen_strip_forcing_containment import find_containment

ROOT = Path(__file__).resolve().parents[1]
OLD_JOB = ROOT / (
    "certificates/defense-paired-safe-transport-v1/"
    "raw1410-fresh-exact24-v1/cycle-08-full1438-r1/job.json.gz"
)
OLD_SCREEN = ROOT / (
    "certificates/defense-strip-edge-coupled-v1/"
    "width11-paired1439-containment-screen-v1.json"
)
NEW_JOB = ROOT / (
    "certificates/defense-paired-safe-transport-v1/"
    "raw1410-fresh-exact24-v1/cycle-17-full1447-r1/job.json.gz"
)
FINAL_LIBRARY_SHA = (
    "e0c2246c33c33642bf04e28d3fba298c4ce3e1517cea51d29998a6933b0a9ba7"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_gzip(path: Path) -> dict:
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def canonical(rows: list[dict]) -> list[dict]:
    answer = [
        {
            "type_id": row["type_id"],
            "abstract_targets": sorted(set(row["abstract_targets"])),
        }
        for row in rows
    ]
    answer.sort(key=lambda row: row["type_id"])
    return answer


def rows_sha(rows: list[dict]) -> str:
    return hashlib.sha256(
        json.dumps(rows, separators=(",", ":"), sort_keys=True).encode()
    ).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    old_screen, old_screen_sha = read_record(OLD_SCREEN)
    old_job = read_gzip(OLD_JOB)
    new_job = read_gzip(NEW_JOB)
    old_rows = canonical(old_job["types"])
    if (
        len(old_rows) != 1438
        or digest(OLD_JOB) != old_screen["sources"]["full1438_job_sha256"]
        or old_screen.get("status") != "no_direct_containment"
        or old_screen.get("tested_types") != 1439
    ):
        raise ValueError("the inherited 1439-type screen identity differs")
    new_rows = canonical(new_job["types"])
    if (
        len(new_rows) != 1447
        or new_job["exact24_library_sha256"] != FINAL_LIBRARY_SHA
        or len({row["type_id"] for row in new_rows}) != 1447
    ):
        raise ValueError("the final 1447-type library identity differs")
    old_by_id = {row["type_id"]: row["abstract_targets"] for row in old_rows}
    new_by_id = {row["type_id"]: row["abstract_targets"] for row in new_rows}
    if any(new_by_id.get(key) != value for key, value in old_by_id.items()):
        raise ValueError("a type inherited by full1447 changed incidence")
    additions = [row for row in new_rows if row["type_id"] not in old_by_id]
    if (
        len(additions) != 9
        or additions[0]["type_id"] != "fresh-exact24-cycle-09-00"
    ):
        raise ValueError("full1447 does not add the nine cycle-9-through-17 types")

    pool = edge_coupled_pair_targets(11)
    started = monotonic()
    hit = None
    rows = []
    for row in additions:
        witness = find_containment(pool, tuple(row["abstract_targets"]), 88)
        result = {
            "type_id": row["type_id"],
            "target_count": len(row["abstract_targets"]),
            "status": "direct_containment" if witness else "no_direct_containment",
            "witness": witness,
        }
        rows.append(result)
        if witness is not None:
            hit = result
            break
    status = "direct_containment" if hit else "no_direct_containment"
    report = {
        "schema": "connectplay-ecp11-paired1447-containment-screen-v1",
        "status": status,
        "candidate_targets": 106,
        "inherited_types": 1438,
        "rescreened_cycle09_types": 1,
        "incremental_cycle10_through_17_types": 8,
        "tested_cycle09_through_17_types": len(rows),
        "combined_types": 1447 if hit is None else 1438 + len(rows),
        "rows": rows,
        "hit": hit,
        "elapsed_seconds": round(monotonic() - started, 3),
        "old_screen": str(OLD_SCREEN.relative_to(ROOT)),
        "old_screen_sha256": old_screen_sha,
        "old_type_set_sha256": rows_sha(old_rows),
        "full1447_job": str(NEW_JOB.relative_to(ROOT)),
        "full1447_job_sha256": digest(NEW_JOB),
        "full1447_library_sha256": FINAL_LIBRARY_SHA,
        "full1447_type_set_sha256": rows_sha(new_rows),
        "source_prefix_identity_checked": True,
        "containment_tool_sha256": digest(
            ROOT / "tools/screen_strip_forcing_containment.py"
        ),
        "tool_sha256": digest(Path(__file__)),
        "independent_solver_audit": False,
        "boundary": (
            "A combined miss excludes direct incidence-containment transport of "
            "these 1447 types only; it is not a LocalGame safety certificate."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sha = write_record(args.output, report)
    print(json.dumps({"status": status, "sha256": sha, "rows": len(rows)}))


if __name__ == "__main__":
    main()
