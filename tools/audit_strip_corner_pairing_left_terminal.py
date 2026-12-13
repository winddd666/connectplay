"""Audit the complete width-11 uniform-left remote terminal lifecycle."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from connectplay.immutable_records import write_record

PROJECT = Path(__file__).resolve().parents[1]
CASE = "width11-left-nodes032-seed008"
CONTROL = "control-width09-left-nodes032-seed008"
MEMORY_FLOOR = 128 * 1024**3
DISK_FLOOR = 100 * 1024**3


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("deployment", type=Path)
    parser.add_argument("case_audit", type=Path)
    parser.add_argument("control_audit", type=Path)
    parser.add_argument("prelaunch", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    raw = args.raw.resolve(strict=True)
    deployment = args.deployment.resolve(strict=True)

    case_result_path = raw / CASE / "result.json"
    control_result_path = raw / CONTROL / "result.json"
    case_result = load(case_result_path)
    control_result = load(control_result_path)
    if (
        case_result.get("status") != "unsafe"
        or case_result.get("proof_checked") is not True
        or case_result.get("full_g7_defense") is not False
        or case_result.get("native_statistics", {}).get("visited") != 463
        or case_result.get("replayed_states") != 241
        or control_result.get("status") != "unsafe"
        or control_result.get("proof_checked") is not True
        or control_result.get("native_statistics", {}).get("visited") != 365
        or control_result.get("replayed_states") != 191
    ):
        raise ValueError("terminal mathematical identity differs")

    case_audit = load(args.case_audit)
    control_audit = load(args.control_audit)
    if (
        case_audit.get("verified") is not True
        or case_audit.get("case", {}).get("result_sha256") != digest(case_result_path)
        or control_audit.get("verified") is not True
        or control_audit.get("case", {}).get("result_sha256") != digest(control_result_path)
    ):
        raise ValueError("cold replay audit differs")

    lifecycle = load(raw / f"{CASE}-lifecycle.json")
    control_lifecycle = load(raw / f"{CONTROL}-lifecycle.json")
    for expected_name, item, result_path in (
        (CASE, lifecycle, case_result_path),
        (CONTROL, control_lifecycle, control_result_path),
    ):
        if (
            item.get("case") != expected_name
            or item.get("cpu") != 23
            or item.get("sibling_cpu") != 55
            or item.get("exit_code") != 0
            or item.get("finish_reason") != "completed"
            or item.get("result_sha256") != digest(result_path)
            or item.get("direct_child_reaped") is not True
            or item.get("process_group_cleared") is not True
        ):
            raise ValueError(f"lifecycle differs: {expected_name}")

    summary = load(raw / "batch-summary.json")
    if (
        summary.get("planned_cases") != 1
        or summary.get("completed_lifecycles") != 1
        or summary.get("lifecycles") != [lifecycle]
        or summary.get("all_children_reaped") is not True
        or summary.get("all_process_groups_cleared") is not True
        or summary.get("all_exit_zero") is not True
        or summary.get("source_unchanged") is not True
        or summary.get("errors") != []
        or summary.get("hard_stop_utc") != "2026-09-06T22:08:00Z"
    ):
        raise ValueError("batch summary differs")

    events = [json.loads(line) for line in (raw / "events.jsonl").read_text().splitlines()]
    if [event.get("event") for event in events] != [
        "controller_started", "case_finished", "portfolio_launch", "case_finished"
    ]:
        raise ValueError("event sequence differs")
    if events[1] != {"event": "case_finished", **control_lifecycle}:
        raise ValueError("control terminal event differs")
    if events[3] != {"event": "case_finished", **lifecycle}:
        raise ValueError("case terminal event differs")
    launch = events[2]
    if (
        launch.get("cpus") != [23]
        or launch.get("cpu_busy", {}).keys() != {"23", "55"}
        or any(value > 0.2 for value in launch["cpu_busy"].values())
        or launch.get("memory_available", 0) < MEMORY_FLOOR
        or launch.get("disk_available", 0) < DISK_FLOOR
    ):
        raise ValueError("launch resource acceptance differs")

    runtime = load(raw / "runtime-import.json")
    if (
        runtime.get("returncode") != 0
        or runtime.get("stdout", "").strip() != "4.16.0"
        or runtime.get("stderr") != ""
    ):
        raise ValueError("frozen runtime import differs")
    stderr_files = sorted(path for path in raw.rglob("*.stderr"))
    if any(path.read_bytes() for path in stderr_files):
        raise ValueError("a case stderr is nonempty")

    prelaunch = load(args.prelaunch)
    package_manifest = deployment / "source/source-manifest.json"
    if (
        prelaunch.get("verified") is not True
        or prelaunch.get("manifest_sha256") != digest(package_manifest)
        or prelaunch.get("archive_sha256") != digest(deployment / "source.tar.gz")
        or prelaunch.get("case", {}).get("name") != CASE
    ):
        raise ValueError("prelaunch acceptance differs")

    raw_manifest = {
        str(path.relative_to(raw)): digest(path)
        for path in sorted(item for item in raw.rglob("*") if item.is_file())
    }
    report = {
        "schema": "connectplay-strip-corner-left-terminal-acceptance-v1",
        "created_utc": datetime.now(UTC).isoformat(),
        "verified": True,
        "status": "unsafe",
        "mathematical_scope": "width-11 four-row uniform-left fixed periodic local game",
        "visited": 463,
        "replayed_states": 241,
        "independent_physical_lines_checked": case_audit["case"][
            "independent_physical_lines_checked"
        ],
        "case_result_sha256": digest(case_result_path),
        "case_cold_audit_sha256": digest(args.case_audit),
        "control_cold_audit_sha256": digest(args.control_audit),
        "prelaunch_acceptance_sha256": digest(args.prelaunch),
        "package_archive_sha256": digest(deployment / "source.tar.gz"),
        "package_manifest_sha256": digest(package_manifest),
        "raw_collection": raw_manifest,
        "raw_collection_digest": hashlib.sha256(
            json.dumps(raw_manifest, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "resource_launch": launch,
        "lifecycle": lifecycle,
        "auditor_sha256": digest(Path(__file__)),
        "boundary": (
            "The checked attack certificate excludes only this fixed local family. "
            "It is not an unrestricted global Maker strategy and does not settle G7."
        ),
    }
    print(json.dumps({"sha256": write_record(args.output, report)}))


if __name__ == "__main__":
    main()
