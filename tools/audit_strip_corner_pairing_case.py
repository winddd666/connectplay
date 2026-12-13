"""Cold-check a uniform-corner compact DFPN result and its physical coverage."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from connectplay.immutable_records import write_record
from connectplay.pairing_residual import FORMAT, replay_pairing_residual
from connectplay.strip_defense import strip_targets, verify_strip_coverage

NATIVE_SHA256 = "2767ee091a7cfbe91aa7060ddd30d93a7390041c4493f6fb8de45db25ba6be82"
SOURCE_SHA256 = "28a8cf1de27e9431df05f2997c36653df453f9b7e990e3c234133d147b38acc7"


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def physical_coverage(width, targets):
    """Group each physical seven-line by tile; test containment in each part.

    This does not call the production coverage checker or use its witnesses.
    Negative coordinates and reversed slopes exercise floor-based translation.
    """
    local = [{i for i in range(4 * width) if mask >> i & 1} for mask in targets]
    tested = 0
    for y in range(-4, 8):
        for x in range(-width, 2 * width):
            for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1)):
                parts = {}
                for step in range(7):
                    px, py = x + step * dx, y + step * dy
                    tx, lx = divmod(px, width)
                    ty, ly = divmod(py, 4)
                    parts.setdefault((tx, ty), set()).add(ly * width + lx)
                if not any(target <= part for part in parts.values() for target in local):
                    raise ValueError(f"uncovered physical seven-line {(x, y, dx, dy)}")
                tested += 1
    return tested


def audit_case(directory, *, width, corner, seed, pairing_nodes, max_states, seconds):
    directory = Path(directory)
    result_path = directory / "result.json"
    result = json.loads(result_path.read_text())
    config_path = directory / "config.json"
    config = json.loads(config_path.read_text())
    targets = strip_targets(width, corner)
    target_sha = hashlib.sha256(json.dumps(list(targets), separators=(",", ":")).encode())
    expected = {
        "schema": "connectplay-strip-corner-pairing-result-v1",
        "width": width, "height": 4, "size": 4 * width, "corner": corner,
        "targets": list(targets), "targets_sha256": target_sha.hexdigest(),
        "native_sha256": NATIVE_SHA256, "native_source_sha256": SOURCE_SHA256,
        "max_states": max_states, "native_wall_seconds": seconds,
        "pairing_nodes": pairing_nodes, "order_seed": seed,
        "unknown_is_not_exclusion": True,
    }
    for field, value in expected.items():
        if result.get(field) != value or config.get(field) != value:
            raise ValueError(f"uniform-corner identity differs: {field}")
    if config.get("status") != "not_started" or config.get("proof_checked") is not False:
        raise ValueError("invalid initial config")
    for field, value in config.items():
        if (field not in {"status", "proof_checked", "full_g7_defense"}
                and result.get(field) != value):
            raise ValueError(f"result changed frozen config: {field}")
    coverage_path = directory / "geometric-coverage.json"
    expected_coverage = verify_strip_coverage(width, targets)
    if json.loads(coverage_path.read_text()) != json.loads(json.dumps(expected_coverage)):
        raise ValueError("saved geometric coverage differs")
    physical_lines = physical_coverage(width, targets)
    native_path = directory / "native-output.json.gz"
    if result.get("native_output_sha256") != digest(native_path):
        raise ValueError("native output hash differs")
    status = result.get("status")
    replayed = 0
    native = None
    if status != "unknown_native_time_limit":
        with gzip.open(native_path, "rt") as stream:
            native = json.load(stream)
        if (native.get("algorithm") != "dfpn-pairing64-portfolio-v2"
                or native.get("order_seed") != seed or result.get("native_exit_code") != 0):
            raise ValueError("native algorithm, seed or exit differs")
        statistics = {key: value for key, value in native.items()
                      if key not in {"choices", "residual_choices", "residual_pairing_leaves"}}
        if result.get("native_statistics") != statistics:
            raise ValueError("reported native statistics differ")
    if status in {"safe", "unsafe"}:
        defender = status == "safe"
        if (native.get("status") != status or native.get("certificate_format") != FORMAT
                or result.get("proof_checked") is not True
                or result.get("full_g7_defense") is not defender):
            raise ValueError("terminal proof identity differs")
        certificate = {
            "format": FORMAT, "size": 4 * width, "targets": list(targets),
            "defender": defender, "choices": native["residual_choices"],
            "pairing_leaves": native["residual_pairing_leaves"],
        }
        replayed = replay_pairing_residual(4 * width, targets, certificate, defender)
        if result.get("replayed_states") != replayed:
            raise ValueError("terminal replay count differs")
    elif isinstance(status, str) and status.startswith("unknown_"):
        if result.get("proof_checked") is not False or result.get("full_g7_defense") is not False:
            raise ValueError("unknown result claims proof")
        if status == "unknown_native_time_limit":
            if result.get("native_exit_code") != -9:
                raise ValueError("time-limit result lacks killed-child exit")
        elif native.get("status") != "unknown" or status != "unknown_" + native.get(
                "reason", "state_limit"):
            raise ValueError("unknown reason differs")
    else:
        raise ValueError("result is neither checked terminal nor inconclusive search")
    return {
        "width": width, "corner": corner, "seed": seed, "status": status,
        "replayed_states": replayed, "independent_physical_lines_checked": physical_lines,
        "visited": (native or {}).get("visited"),
        "result_sha256": digest(result_path), "config_sha256": digest(config_path),
        "coverage_sha256": digest(coverage_path), "native_output_sha256": digest(native_path),
        "full_g7_defense": result["full_g7_defense"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=int, required=True)
    parser.add_argument("--corner", choices=("upper", "lower", "left", "right"), default="upper")
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--pairing-nodes", type=int, required=True)
    parser.add_argument("--max-states", type=int, required=True)
    parser.add_argument("--seconds", type=float, required=True)
    args = parser.parse_args()
    case = audit_case(args.directory, width=args.width, corner=args.corner, seed=args.seed,
                      pairing_nodes=args.pairing_nodes, max_states=args.max_states,
                      seconds=args.seconds)
    report = {
        "schema": "connectplay-strip-corner-pairing-cold-audit-v1", "verified": True,
        "created_utc": datetime.now(UTC).isoformat(), "case": case,
        "auditor_sha256": digest(Path(__file__)),
        "boundary": "Unsafe excludes only this uniform-corner local game; unknown is inconclusive. "
                    "A safe proof plus physical coverage establishes a tiled full G7 defense.",
    }
    print(json.dumps({"audit_sha256": write_record(args.output, report), "case": case}))


if __name__ == "__main__":
    main()
