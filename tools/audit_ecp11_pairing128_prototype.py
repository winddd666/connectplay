"""Audit the bounded ECP11 prototype identity and its inconclusive boundary."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.strip_edge_coupled import (
    edge_coupled_pair_targets,
    verify_edge_coupled_pair_coverage,
)

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--acceptance", type=Path)
    parser.add_argument("--run-sha256", required=True)
    parser.add_argument("--acceptance-sha256", required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    run_path = args.run.resolve(strict=True)
    run, run_sha = read_record(run_path, args.run_sha256)
    acceptance_path = (
        args.acceptance.resolve(strict=True)
        if args.acceptance
        else ROOT / run["acceptance"]
    )
    acceptance, acceptance_sha = read_record(
        acceptance_path, args.acceptance_sha256
    )
    native = ROOT / run["native"]
    deviation = ROOT / (
        "certificates/defense-strip-edge-coupled-v1/"
        "width11-prototype-scheduling-deviation-v1.json"
    )
    targets = edge_coupled_pair_targets(11)
    coverage = verify_edge_coupled_pair_coverage(11)
    target_sha = hashlib.sha256(
        json.dumps(list(targets), separators=(",", ":")).encode()
    ).hexdigest()
    native_result = run["native_result"]
    checks = {
        "acceptance": acceptance.get("accepted") is True,
        "tamper_rejections": (
            all(acceptance["tamper_rejections"].values())
            and acceptance["tamper_rejections"].get(
                "one_bit_target_mask_mutation"
            )
            is True
        ),
        "native_binding": (
            digest(native)
            == run["native_sha256"]
            == acceptance["sources"][run["native"]]
        ),
        "target_binding": (
            run["targets"] == list(targets)
            and run["targets_sha256"] == target_sha
        ),
        "coverage": coverage["complete"]
        and run["coverage"] == json.loads(json.dumps(coverage)),
        "budget": run["parameters"]
        == {
            "max_states": 10_000_000,
            "process_seconds": 300.0,
            "address_space_gib": 4,
            "pairing_nodes": 32,
            "order_seed": 8,
        },
        "unknown_boundary": (
            run["status"] == "unknown_memory_limit"
            and native_result["status"] == "unknown"
            and native_result["reason"] == "memory_limit"
            and run["proof"] is None
            and run["proof_checked"] is False
            and run["checked_states"] is None
        ),
        "clean_exit": run["returncode"] == 0 and run["stderr_tail"] == "",
        "scheduling_deviation_disclosed": deviation.is_file(),
    }
    if not all(checks.values()):
        raise ValueError(f"ECP11 prototype audit failed: {checks}")
    report = {
        "schema": "connectplay-ecp11-pairing128-prototype-audit-v2",
        "prototype_original_acceptance_sha256": run["acceptance_sha256"],
        "verified": True,
        "run": str(run_path.relative_to(ROOT)),
        "run_sha256": run_sha,
        "acceptance_sha256": acceptance_sha,
        "checks": checks,
        "status": run["status"],
        "elapsed_seconds": run["elapsed_seconds"],
        "visited": native_result["visited"],
        "proof_checked": False,
        "scheduling_deviation": str(deviation.relative_to(ROOT)),
        "scheduling_deviation_sha256": digest(deviation),
        "tool_sha256": digest(Path(__file__)),
        "boundary": (
            "The run is a verified unknown caused by its 4 GiB address-space "
            "limit; no game result is claimed."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sha = write_record(args.output, report)
    print(json.dumps({"verified": True, "sha256": sha}))


if __name__ == "__main__":
    main()
