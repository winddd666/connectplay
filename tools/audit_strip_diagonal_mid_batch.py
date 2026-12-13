"""Cold-replay the completed width-11/14 alternating-diagonal batch."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.pairing_residual import FORMAT, replay_pairing_residual
from connectplay.strip_periodic import (
    reflect_x_mask,
    strip_targets_for_corners,
    verify_periodic_strip_coverage,
)

NATIVE_SHA256 = "b6fe59509c2bb1412d2bbb17fa1a72c5e786ca62eb2ab98928284855cd7888db"
SOURCE_SHA256 = "23ef71cbf8502ee3dd8bf01318a1887419e981b129e56a9bad3c9ce89a18bd5b"
MAX_STATES = 1_000_000_000
SECONDS = 7200
ALLOWED_CPUS = [0, 3, 4, 5, 8, 13, 16, 20, 21, 24, 28, 29, 31]
RESERVED_CPUS = [cpu for cpu in range(64) if cpu not in ALLOWED_CPUS]
A_CORNERS = frozenset(("upper_left", "lower_right"))
B_CORNERS = frozenset(("upper_right", "lower_left"))
CASES = tuple(
    (f"strip-{width:02d}-diagonal-a-nodes032-seed008", width, 32, 8)
    for width in (11, 12, 13, 14)
)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text())


def audit_case(
    root, name, width, pairing_nodes, order_seed, *, max_states=MAX_STATES, seconds=SECONDS
):
    directory = root / name
    result_path = directory / "result.json"
    result = read_json(result_path)
    lifecycle = read_json(root / (name + "-lifecycle.json"))
    targets = strip_targets_for_corners(width, A_CORNERS)
    reflected_targets = strip_targets_for_corners(width, B_CORNERS)
    reflection_checked = {
        reflect_x_mask(width, mask) for mask in targets
    } == set(reflected_targets)
    coverage = verify_periodic_strip_coverage(width, (A_CORNERS, B_CORNERS))
    serialized_coverage = json.loads(json.dumps(coverage))
    target_sha = hashlib.sha256(
        json.dumps(list(targets), separators=(",", ":")).encode()
    ).hexdigest()
    geometric = read_json(directory / "geometric-coverage.json")
    native_path = directory / "native-output.json.gz"
    if (
        result.get("schema") != "connectplay-strip-diagonal-periodic-result-v1"
        or result.get("width") != width
        or result.get("height") != 4
        or result.get("size") != 4 * width
        or result.get("corner_class") != "diagonal"
        or result.get("solved_local_type") != "A"
        or result.get("local_corners") != sorted(A_CORNERS)
        or result.get("reflected_local_corners") != sorted(B_CORNERS)
        or result.get("corner_period") != [sorted(A_CORNERS), sorted(B_CORNERS)]
        or result.get("reflection_transport_checked") is not True
        or not reflection_checked
        or result.get("targets") != list(targets)
        or result.get("reflected_targets") != list(reflected_targets)
        or result.get("targets_sha256") != target_sha
        or geometric != serialized_coverage
        or coverage.get("complete") is not True
        or result.get("native_sha256") != NATIVE_SHA256
        or result.get("native_source_sha256") != SOURCE_SHA256
        or result.get("max_states") != max_states
        or result.get("native_wall_seconds") != float(seconds)
        or result.get("pairing_nodes") != pairing_nodes
        or result.get("order_seed") != order_seed
        or result.get("native_output_sha256") != digest(native_path)
        or lifecycle.get("case") != name
        or lifecycle.get("exit_code") != 0
        or lifecycle.get("hard_timeout") is not False
        or lifecycle.get("resource_stopped") is not False
        or lifecycle.get("soft_deadline_stopped") is not False
        or lifecycle.get("hard_deadline_stopped") is not False
        or lifecycle.get("direct_child_reaped") is not True
        or lifecycle.get("result_sha256") != digest(result_path)
    ):
        raise ValueError(f"strip result binding differs: {name}")
    status = result.get("status")
    proof_checked = result.get("proof_checked")
    full_defense = result.get("full_g7_defense")
    try:
        with gzip.open(native_path, "rt") as stream:
            native = json.load(stream)
    except (EOFError, gzip.BadGzipFile, json.JSONDecodeError):
        native = None
    if native is not None and (
        native.get("algorithm") != "dfpn-pairing64-portfolio-v2"
        or native.get("order_seed") != order_seed
    ):
        raise ValueError(f"strip native identity differs: {name}")
    replayed = 0
    if status in ("safe", "unsafe"):
        if (
            native is None
            or native.get("status") != status
            or native.get("certificate_format") != FORMAT
            or proof_checked is not True
            or full_defense is not (status == "safe")
        ):
            raise ValueError(f"claimed strip proof differs: {name}")
        defender = status == "safe"
        certificate = {
            "format": FORMAT,
            "size": 4 * width,
            "targets": list(targets),
            "defender": defender,
            "choices": native["residual_choices"],
            "pairing_leaves": native["residual_pairing_leaves"],
        }
        replayed = replay_pairing_residual(
            4 * width, targets, certificate, defender
        )
        if replayed != result.get("replayed_states"):
            raise ValueError(f"strip replay state count differs: {name}")
    elif isinstance(status, str) and status.startswith("unknown_"):
        if proof_checked is not False or full_defense is not False:
            raise ValueError(f"unknown strip case claimed a proof: {name}")
        if status != "unknown_native_time_limit" and (
            native is None or native.get("status") != "unknown"
        ):
            raise ValueError(f"unknown strip native output differs: {name}")
    else:
        raise ValueError(f"invalid strip case status: {name}")
    return {
        "name": name,
        "width": width,
        "corner_class": "diagonal-a",
        "pairing_nodes": pairing_nodes,
        "order_seed": order_seed,
        "status": status,
        "proof_checked": proof_checked,
        "full_g7_defense": full_defense,
        "replayed_states": replayed,
        "result_sha256": digest(result_path),
        "native_output_sha256": digest(native_path),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = args.run_root.resolve(strict=True)
    if args.output.exists():
        parser.error("audit output must be new")
    summary_path = root / "batch-summary.json"
    summary = read_json(summary_path)
    lane_cpus = summary.get("lane_cpus")
    lane_busy = summary.get("lane_cpu_busy_fraction")
    if (
        summary.get("schema") != "connectplay-strip-diagonal-wide-budget-batch-v1"
        or summary.get("cases") != 4
        or summary.get("completed_cases") != 4
        or summary.get("max_states") != MAX_STATES
        or summary.get("seconds_per_case") != SECONDS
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
        or summary.get("address_limit_bytes_per_child") != 64 * 1024**3
        or summary.get("maximum_selected_cpu_busy_fraction") != 0.2
        or summary.get("soft_stop_utc") != "2026-09-06T13:59:00Z"
        or summary.get("hard_deadline_utc") != "2026-09-06T14:00:00Z"
        or summary.get("reserved_cpus") != RESERVED_CPUS
        or not isinstance(lane_cpus, list)
        or len(lane_cpus) != 4
        or len(set(lane_cpus)) != 4
        or set(lane_cpus) & set(RESERVED_CPUS)
        or not isinstance(lane_busy, dict)
        or set(lane_busy) != {str(cpu) for cpu in lane_cpus}
        or any(type(value) not in (int, float) or value > 0.2 for value in lane_busy.values())
    ):
        raise ValueError("strip batch summary is incomplete or differs")
    control = audit_case(
        root,
        "control-strip-09-diagonal-a-nodes032-seed008",
        9,
        32,
        8,
        max_states=5_000_000,
        seconds=60,
    )
    if control["status"] != "unsafe" or control["proof_checked"] is not True:
        raise ValueError("strip width-9 cold control differs")
    cases = [audit_case(root, *spec) for spec in CASES]
    statuses = dict(sorted(Counter(row["status"] for row in cases).items()))
    report = {
        "schema": "connectplay-strip-diagonal-mid-budget-audit-v1",
        "verified": True,
        "run_root": str(root),
        "batch_summary_sha256": digest(summary_path),
        "native_sha256": NATIVE_SHA256,
        "native_source_sha256": SOURCE_SHA256,
        "control": control,
        "cases": cases,
        "status_counts": statuses,
        "full_g7_defenses": [
            row["name"] for row in cases if row["full_g7_defense"]
        ],
        "unknown_is_not_exclusion": True,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"verified": True, "status_counts": statuses}), flush=True)


if __name__ == "__main__":
    main()
