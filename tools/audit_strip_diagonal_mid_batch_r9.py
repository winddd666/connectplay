"""Cold-audit the completed 2640-second width-11/14 r9 batch."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import write_record
from tools.audit_strip_diagonal_mid_batch import audit_case


NATIVE_SHA256 = "b6fe59509c2bb1412d2bbb17fa1a72c5e786ca62eb2ab98928284855cd7888db"
SOURCE_SHA256 = "23ef71cbf8502ee3dd8bf01318a1887419e981b129e56a9bad3c9ce89a18bd5b"
CASES = tuple(
    (f"strip-{width:02d}-diagonal-a-nodes032-seed008", width, 32, 8)
    for width in (11, 12, 13, 14)
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    root = args.run_root.resolve(strict=True)
    archive = args.archive.resolve(strict=True)
    if args.output.exists():
        parser.error("audit output must be new")
    summary_path = root / "batch-summary.json"
    summary = json.loads(summary_path.read_text())
    lane_cpus = summary.get("lane_cpus")
    lane_busy = summary.get("lane_cpu_busy_fraction")
    if (
        summary.get("schema") != "connectplay-strip-diagonal-wide-budget-batch-v1"
        or summary.get("cases") != 4
        or summary.get("completed_cases") != 4
        or summary.get("max_states") != 1_000_000_000
        or summary.get("seconds_per_case") != 2640
        or summary.get("widths") != [11, 12, 13, 14]
        or summary.get("pairing_nodes") != [32]
        or summary.get("order_seeds") != [8]
        or summary.get("all_exit_zero") is not True
        or summary.get("all_children_reaped") is not True
        or summary.get("no_hard_timeouts") is not True
        or summary.get("no_resource_stops") is not True
        or summary.get("no_soft_deadline_stops") is not True
        or summary.get("no_hard_deadline_stops") is not True
        or summary.get("source_unchanged") is not True
        or summary.get("supervisor_error") is not None
        or summary.get("native_sha256") != NATIVE_SHA256
        or summary.get("native_source_sha256") != SOURCE_SHA256
        or summary.get("memory_floor_bytes") != 256 * 1024**3
        or summary.get("disk_floor_bytes") != 100 * 1024**3
        or summary.get("address_limit_bytes_per_child") != 160 * 1024**3
        or summary.get("maximum_selected_cpu_busy_fraction") != 0.2
        or summary.get("soft_stop_utc") != "2026-09-06T13:59:00Z"
        or summary.get("hard_deadline_utc") != "2026-09-06T14:00:00Z"
        or lane_cpus != [0, 2, 3, 4]
        or not isinstance(lane_busy, dict)
        or set(lane_busy) != {str(cpu) for cpu in lane_cpus}
        or any(type(value) not in (int, float) or value > 0.2 for value in lane_busy.values())
    ):
        raise ValueError("r9 batch summary is incomplete or differs")

    control = audit_case(
        root,
        "control-strip-09-diagonal-a-nodes032-seed008",
        9,
        32,
        8,
        max_states=5_000_000,
        seconds=60,
    )
    if control["status"] != "unsafe" or control["replayed_states"] != 2735:
        raise ValueError("r9 cold control differs")
    cases = [audit_case(root, *spec, seconds=2640) for spec in CASES]
    statuses = dict(sorted(Counter(row["status"] for row in cases).items()))
    if statuses != {"unknown_native_time_limit": 3, "unsafe": 1}:
        raise ValueError("r9 status vector differs")
    report = {
        "schema": "connectplay-strip-diagonal-mid-r9-cold-audit-v1",
        "verified": True,
        "method": "fresh local geometry reconstruction and independent Python replay of every terminal residual certificate",
        "run_root": str(root),
        "archive": str(archive),
        "archive_sha256": digest(archive),
        "archive_bytes": archive.stat().st_size,
        "batch_summary_sha256": digest(summary_path),
        "native_sha256": NATIVE_SHA256,
        "native_source_sha256": SOURCE_SHA256,
        "control": control,
        "cases": cases,
        "status_counts": statuses,
        "terminal_replayed_states": sum(row["replayed_states"] for row in cases),
        "current_tool_sha256": digest(Path(__file__)),
        "base_audit_tool_sha256": digest(
            Path(__file__).with_name("audit_strip_diagonal_mid_batch.py")
        ),
        "boundary": (
            "Unsafe excludes only the fixed alternating diagonal A/B local model at that width; "
            "unknown_native_time_limit remains inconclusive."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sha = write_record(args.output, report)
    print(
        json.dumps(
            {
                "verified": True,
                "status_counts": statuses,
                "terminal_replayed_states": report["terminal_replayed_states"],
                "audit_sha256": sha,
            }
        )
    )


if __name__ == "__main__":
    main()
