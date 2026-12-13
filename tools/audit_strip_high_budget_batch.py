"""Cold-replay a completed width-15/16 high-budget strip batch."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.pairing_residual import FORMAT, replay_pairing_residual
from connectplay.strip_defense import strip_targets, verify_strip_coverage

NATIVE_SHA256 = "cb28f865559d5c306f361b402c6ace9a5f589ab7853df612f891d7e349ca2ec0"
SOURCE_SHA256 = "4cc4390615d19dee9419127c830b97718a6928212704d05074f5c62b3d3bab5c"
MAX_STATES = 1_000_000_000
SECONDS = 7200
PAIRING_NODES = 32
CASES = tuple(
    (f"strip-{width:02d}-{corner}-pairing-032", width, corner)
    for width in (15, 16)
    for corner in ("upper", "lower", "left", "right")
)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text())


def audit_case(root, name, width, corner):
    directory = root / name
    result_path = directory / "result.json"
    result = read_json(result_path)
    lifecycle = read_json(root / (name + "-lifecycle.json"))
    targets = strip_targets(width, corner)
    coverage = verify_strip_coverage(width, targets)
    serialized_coverage = json.loads(json.dumps(coverage))
    target_sha = hashlib.sha256(
        json.dumps(list(targets), separators=(",", ":")).encode()
    ).hexdigest()
    geometric = read_json(directory / "geometric-coverage.json")
    native_path = directory / "native-output.json.gz"
    if (
        result.get("schema") != "connectplay-strip-pairing-result-v1"
        or result.get("width") != width
        or result.get("height") != 4
        or result.get("size") != 4 * width
        or result.get("corner") != corner
        or result.get("targets") != list(targets)
        or result.get("targets_sha256") != target_sha
        or geometric != serialized_coverage
        or coverage.get("complete") is not True
        or result.get("native_sha256") != NATIVE_SHA256
        or result.get("native_source_sha256") != SOURCE_SHA256
        or result.get("max_states") != MAX_STATES
        or result.get("native_wall_seconds") != float(SECONDS)
        or result.get("pairing_nodes") != PAIRING_NODES
        or result.get("native_output_sha256") != digest(native_path)
        or lifecycle.get("case") != name
        or lifecycle.get("exit_code") != 0
        or lifecycle.get("hard_timeout") is not False
        or lifecycle.get("resource_stopped") is not False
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
        "corner": corner,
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
    if (
        summary.get("schema") != "connectplay-strip-high-budget-batch-v1"
        or summary.get("cases") != 8
        or summary.get("completed_cases") != 8
        or summary.get("max_states") != MAX_STATES
        or summary.get("seconds_per_case") != SECONDS
        or summary.get("pairing_nodes") != PAIRING_NODES
        or summary.get("all_exit_zero") is not True
        or summary.get("all_children_reaped") is not True
        or summary.get("no_hard_timeouts") is not True
        or summary.get("no_resource_stops") is not True
        or summary.get("source_unchanged") is not True
        or summary.get("supervisor_error") is not None
        or summary.get("native_sha256") != NATIVE_SHA256
        or summary.get("native_source_sha256") != SOURCE_SHA256
    ):
        raise ValueError("strip batch summary is incomplete or differs")
    control = audit_case(root, "control-strip-09-upper-pairing-032", 9, "upper")
    if control["status"] != "unsafe" or control["proof_checked"] is not True:
        raise ValueError("strip width-9 cold control differs")
    cases = [audit_case(root, *spec) for spec in CASES]
    statuses = dict(sorted(Counter(row["status"] for row in cases).items()))
    report = {
        "schema": "connectplay-strip-high-budget-audit-v1",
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
