"""Audit the frozen amax77 r7 width-11 terminal result and lifecycle."""

from __future__ import annotations

import argparse
import copy
import gzip
import hashlib
import json
import tarfile
from datetime import UTC, datetime
from pathlib import Path

from audit_strip_corner_pairing_case import audit_case

from connectplay.immutable_records import write_record

CASE = "width11-upper-nodes032-seed008"
CONTROL = "control-width09-upper-nodes032-seed008"
MEMORY_FLOOR = 128 * 1024**3
DISK_FLOOR = 100 * 1024**3
SOFT_STOP = "2026-09-06T22:03:00Z"
HARD_STOP = "2026-09-06T22:08:00Z"
EXPECTED = {
    "source_archive": "a5db57cbc7ff191063d0c91617006eccc3ae3efd9e72ece372d732cf12de02ac",
    "source_manifest": "7cdd5f2bbe718914e07e4e33805410247bb6ea85729a2899e8b159ec180fadaf",
    "runner": "fea2de36bc66a5990eb9ae6b0aa8683a8a0a52371687cf55767aa0195d047a25",
    "matrix": "323db77a6e5f882b963b120e97418fc28ba8fb98e2ad5bf5077a34af8ca7ea7d",
    "prelaunch": "3e34f85c8fddd77d478fd339de8f9332aa48702438cbb23c23d50db0b5201957",
    "launch": "313caa49c678264ccd10bc5094eebb25634bb3917ba3f3f35da2fa511b8cc5df",
    "control_audit": "cac9980ceec95980017a25c8f67cc5704f11536c23abddb6544ebf9308d9f4d2",
    "result": "aa890058221585b9b81ddbb0528fcfcfd71aa408763a3b2be407ae7b3bfa4a75",
}


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(path: Path):
    return json.loads(path.read_text())


def parse_utc(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def verify_frozen_deployment(root: Path) -> dict:
    deployment = root / "deployment-amax77-r7"
    source = deployment / "source"
    archive = deployment / "source.tar.gz"
    manifest_path = source / "source-manifest.json"
    paths = {
        "source_archive": archive,
        "source_manifest": manifest_path,
        "runner": source / "tools/run_strip_corner_pairing_manifest.py",
        "matrix": source / "matrix.json",
        "prelaunch": root / "deployment-r7-prelaunch-acceptance-v1.json",
        "launch": root / "remote-r7-launch-acceptance-v1.json",
        "control_audit": root / "remote-r7-control-cold-audit-v1.json",
    }
    actual = {name: digest(path) for name, path in paths.items()}
    if actual != {name: EXPECTED[name] for name in paths}:
        raise ValueError("frozen deployment or prior acceptance hash differs")

    manifest = load(manifest_path)
    source_files = {
        str(path.relative_to(source)): digest(path)
        for path in source.rglob("*")
        if path.is_file() and path != manifest_path
    }
    if source_files != manifest:
        raise ValueError("expanded frozen source differs from its manifest")

    archive_files = {}
    with tarfile.open(archive, "r:gz") as bundle:
        for member in bundle.getmembers():
            if member.isdir():
                continue
            if not member.isfile() or not member.name.startswith("source/"):
                raise ValueError("archive contains a non-regular or out-of-root member")
            relative = member.name.removeprefix("source/")
            stream = bundle.extractfile(member)
            if stream is None:
                raise ValueError("archive member cannot be read")
            archive_files[relative] = hashlib.sha256(stream.read()).hexdigest()
    expected_archive = dict(manifest)
    expected_archive["source-manifest.json"] = EXPECTED["source_manifest"]
    if archive_files != expected_archive:
        raise ValueError("archive contents differ from the frozen manifest")

    prelaunch = load(paths["prelaunch"])
    if any(prelaunch.get(field) != EXPECTED[name] for field, name in (
        ("source_archive_sha256", "source_archive"),
        ("source_manifest_sha256", "source_manifest"),
        ("runner_sha256", "runner"),
        ("matrix_sha256", "matrix"),
    )) or prelaunch.get("verified") is not True:
        raise ValueError("prelaunch record does not bind the accepted deployment")
    launch = load(paths["launch"])
    if (launch.get("verified") is not True
            or launch.get("prelaunch_acceptance_sha256") != EXPECTED["prelaunch"]
            or launch.get("remote_control_cold_audit_sha256") != EXPECTED["control_audit"]
            or launch.get("controller_ppid1_verified") is not True
            or launch.get("workers_nice_affinity_address_limit_and_cwd_verified") is not True):
        raise ValueError("launch acceptance does not bind the frozen run")
    return {
        **actual,
        "manifest_entries": len(manifest),
        "archive_regular_files": len(archive_files),
    }


def verify_case_identity(config: dict, result: dict, native: dict) -> None:
    immutable = {
        key: value for key, value in config.items()
        if key not in {"status", "proof_checked", "full_g7_defense"}
    }
    if any(result.get(key) != value for key, value in immutable.items()):
        raise ValueError("result differs from initial configuration")
    if (config.get("status") != "not_started" or config.get("proof_checked") is not False
            or result.get("status") != "unsafe" or result.get("proof_checked") is not True
            or result.get("full_g7_defense") is not False
            or result.get("native_exit_code") != 0 or native.get("status") != "unsafe"):
        raise ValueError("terminal result identity or status differs")
    statistics = {
        key: value for key, value in native.items()
        if key not in {"choices", "residual_choices", "residual_pairing_leaves"}
    }
    if result.get("native_statistics") != statistics:
        raise ValueError("native statistics differ from the compressed native output")


def verify_lifecycle(run: Path, result: dict, lifecycle: dict, events: list, summary: dict) -> None:
    result_path = run / CASE / "result.json"
    result_sha = digest(result_path)
    if result_sha != EXPECTED["result"] or lifecycle.get("result_sha256") != result_sha:
        raise ValueError("terminal result hash differs")
    required_lifecycle = {
        "case": CASE, "cpu": 21, "sibling_cpu": 53, "pid": 2585962,
        "exit_code": 0, "finish_reason": "completed", "direct_child_reaped": True,
        "process_group_cleared": True,
    }
    if any(lifecycle.get(key) != value for key, value in required_lifecycle.items()):
        raise ValueError("terminal lifecycle or finish reason differs")
    if len(events) != 4 or [row.get("event") for row in events] != [
        "controller_started", "case_finished", "portfolio_launch", "case_finished"
    ]:
        raise ValueError("unexpected controller event sequence")
    start, control_event, launch, finish = events
    if (start.get("pid") != 2585956 or start.get("ppid") != 1
            or start.get("memory_available", 0) < MEMORY_FLOOR
            or start.get("disk_available", 0) < DISK_FLOOR):
        raise ValueError("controller start identity or resource floor differs")
    control_lifecycle = load(run / f"{CONTROL}-lifecycle.json")
    control_hash = digest(run / CONTROL / "result.json")
    if ({key: value for key, value in control_event.items() if key != "event"}
            != control_lifecycle or control_lifecycle.get("result_sha256") != control_hash
            or control_lifecycle.get("finish_reason") != "completed"
            or control_lifecycle.get("exit_code") != 0
            or control_lifecycle.get("direct_child_reaped") is not True
            or control_lifecycle.get("process_group_cleared") is not True):
        raise ValueError("control lifecycle differs")
    if (launch.get("cpus") != [21] or launch.get("memory_available", 0) < MEMORY_FLOOR
            or launch.get("disk_available", 0) < DISK_FLOOR
            or set(launch.get("cpu_busy", {})) != {"21", "53"}
            or any(value > 0.2 for value in launch["cpu_busy"].values())):
        raise ValueError("portfolio launch resources or CPU identity differ")
    if {key: value for key, value in finish.items() if key != "event"} != lifecycle:
        raise ValueError("terminal event differs from lifecycle")
    if (summary.get("schema") != "connectplay-strip-corner-pairing-batch-summary-v1"
            or summary.get("planned_cases") != 1
            or summary.get("completed_lifecycles") != 1
            or summary.get("lifecycles") != [lifecycle]
            or summary.get("errors") != []
            or summary.get("all_children_reaped") is not True
            or summary.get("all_process_groups_cleared") is not True
            or summary.get("all_exit_zero") is not True
            or summary.get("source_unchanged") is not True
            or summary.get("soft_stop_utc") != SOFT_STOP
            or summary.get("hard_stop_utc") != HARD_STOP):
        raise ValueError("batch summary differs from the completed lifecycle")
    if not (parse_utc(result["started_utc"]) < parse_utc(result["finished_utc"])
            <= parse_utc(summary["finished_utc"]) < parse_utc(SOFT_STOP)):
        raise ValueError("terminal timestamps do not precede the soft deadline")


def expect_rejection(name: str, function, *args) -> str:
    try:
        function(*args)
    except (KeyError, TypeError, ValueError):
        return name
    raise ValueError(f"intentional tamper was accepted: {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--artifact-root", type=Path, required=True)
    parser.add_argument("--process-observation", type=Path, required=True)
    args = parser.parse_args()

    run = args.run
    case = audit_case(run / CASE, width=11, corner="upper", seed=8,
                      pairing_nodes=32, max_states=1_000_000_000, seconds=19_800)
    control = audit_case(run / CONTROL, width=9, corner="upper", seed=8,
                         pairing_nodes=32, max_states=5_000_000, seconds=120)
    deployment = verify_frozen_deployment(args.artifact_root)
    config = load(run / CASE / "config.json")
    result = load(run / CASE / "result.json")
    with gzip.open(run / CASE / "native-output.json.gz", "rt") as stream:
        native = json.load(stream)
    lifecycle = load(run / f"{CASE}-lifecycle.json")
    events = [json.loads(line) for line in (run / "events.jsonl").read_text().splitlines()]
    summary = load(run / "batch-summary.json")
    verify_case_identity(config, result, native)
    verify_lifecycle(run, result, lifecycle, events, summary)

    process_observation = load(args.process_observation)
    if (process_observation.get("host") != "amax77"
            or process_observation.get("run_root")
            != "/home/amax/xzq/connectplay-strip-corner-pairing-v1-20260906-run-r7"
            or process_observation.get("pids") != {
                "controller": {"pid": 2585956, "present": False},
                "wrapper": {"pid": 2585962, "present": False},
                "native": {"pid": 2585963, "present": False},
            }):
        raise ValueError("post-run process observation differs")

    rejected = []
    changed = copy.deepcopy(config)
    changed["pairing_nodes"] = 31
    rejected.append(expect_rejection("config_pairing_nodes", verify_case_identity,
                                     changed, result, native))
    changed = copy.deepcopy(result)
    changed["status"] = "safe"
    rejected.append(expect_rejection("result_terminal_status", verify_case_identity,
                                     config, changed, native))
    changed = copy.deepcopy(native)
    changed["visited"] += 1
    rejected.append(expect_rejection("native_statistics_visited", verify_case_identity,
                                     config, result, changed))
    changed = copy.deepcopy(lifecycle)
    changed["finish_reason"] = "external_smt_contention"
    rejected.append(expect_rejection("lifecycle_terminal_reason", verify_lifecycle,
                                     run, result, changed, events, summary))
    changed = copy.deepcopy(lifecycle)
    changed["result_sha256"] = "0" * 64
    rejected.append(expect_rejection("lifecycle_result_hash", verify_lifecycle,
                                     run, result, changed, events, summary))
    changed = copy.deepcopy(events)
    changed[-1]["result_sha256"] = "0" * 64
    rejected.append(expect_rejection("terminal_event_result_hash", verify_lifecycle,
                                     run, result, lifecycle, changed, summary))
    changed = copy.deepcopy(summary)
    changed["all_process_groups_cleared"] = False
    rejected.append(expect_rejection("batch_process_group_clear", verify_lifecycle,
                                     run, result, lifecycle, events, changed))

    inventory = {
        str(path.relative_to(run)): digest(path)
        for path in sorted(run.rglob("*")) if path.is_file()
    }
    report = {
        "schema": "connectplay-strip-corner-pairing-terminal-audit-v2",
        "verified": True,
        "created_utc": datetime.now(UTC).isoformat(),
        "case": case,
        "control": control,
        "deployment": deployment,
        "runtime_import": load(run / "runtime-import.json"),
        "lifecycle": lifecycle,
        "batch_summary_sha256": digest(run / "batch-summary.json"),
        "events_sha256": digest(run / "events.jsonl"),
        "process_observation_sha256": digest(args.process_observation),
        "raw_collection_files": inventory,
        "tamper_rejections": rejected,
        "boundary": (
            "The unsafe proof excludes only the width-11 uniform-upper fixed "
            "periodic local game. It is not a global G7 impossibility result."
        ),
        "auditor_sha256": digest(Path(__file__)),
    }
    print(json.dumps({"audit_sha256": write_record(args.output, report), "case": case,
                      "tamper_rejections": rejected}, sort_keys=True))


if __name__ == "__main__":
    main()
