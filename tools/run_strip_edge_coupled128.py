"""Run one bounded two-word residual search for the ECP target family."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from time import monotonic

from connectplay.immutable_records import read_record, write_record
from connectplay.pairing_residual128 import FORMAT128, replay_pairing_residual128
from connectplay.strip_edge_coupled import (
    edge_coupled_pair_targets,
    verify_edge_coupled_pair_coverage,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_NATIVE = ROOT / (
    "certificates/defense-strip-edge-coupled-v1/build-pairing128-v1/"
    "pairing-dfpn128-static"
)
DEFAULT_ACCEPTANCE = ROOT / (
    "certificates/defense-strip-edge-coupled-v1/pairing128-acceptance-v1.json"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=int, default=11)
    parser.add_argument("--native", type=Path, default=DEFAULT_NATIVE)
    parser.add_argument("--acceptance", type=Path, default=DEFAULT_ACCEPTANCE)
    parser.add_argument("--max-states", type=int, default=10_000_000)
    parser.add_argument("--seconds", type=float, default=300)
    parser.add_argument("--memory-gib", type=int, default=4)
    parser.add_argument("--pairing-nodes", type=int, default=32)
    parser.add_argument("--order-seed", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    if (
        args.width < 4
        or args.width > 16
        or args.max_states < 1
        or args.seconds <= 0
        or args.memory_gib < 1
        or not 0 <= args.pairing_nodes <= 100_000
        or not 0 <= args.order_seed < 2**64
    ):
        parser.error("invalid search parameter")

    native = args.native.resolve(strict=True)
    acceptance_path = args.acceptance.resolve(strict=True)
    acceptance, acceptance_sha = read_record(acceptance_path)
    native_relative = str(native.relative_to(ROOT))
    native_sha = digest(native)
    if (
        acceptance.get("accepted") is not True
        or acceptance.get("sources", {}).get(native_relative) != native_sha
        or not all(acceptance.get("tamper_rejections", {}).values())
    ):
        raise ValueError("the two-word backend has not passed acceptance")

    targets = edge_coupled_pair_targets(args.width)
    size = 8 * args.width
    coverage = verify_edge_coupled_pair_coverage(args.width)
    if not coverage["complete"]:
        raise ValueError("ECP physical coverage is incomplete")
    target_bytes = json.dumps(list(targets), separators=(",", ":")).encode()
    request = " ".join(
        map(str, (size, args.max_states, 2, len(targets), *targets))
    ) + "\n"
    command = [
        "prlimit",
        f"--as={args.memory_gib * 1024**3}",
        "--",
        str(native),
    ]
    started = monotonic()
    try:
        completed = subprocess.run(
            command,
            input=request,
            text=True,
            capture_output=True,
            check=False,
            timeout=args.seconds,
            env={
                **os.environ,
                "CONNECTPLAY_PAIRING_NODES": str(args.pairing_nodes),
                "CONNECTPLAY_ORDER_SEED": str(args.order_seed),
            },
        )
    except subprocess.TimeoutExpired as error:
        native_result = None
        status = "unknown_process_time_limit"
        stderr = (error.stderr or "")[-1000:]
        returncode = None
    else:
        stderr = completed.stderr[-1000:]
        returncode = completed.returncode
        if completed.returncode:
            native_result = None
            status = "unknown_process_failure"
        else:
            native_result = json.loads(completed.stdout)
            status = (
                native_result["status"]
                if native_result["status"] != "unknown"
                else f"unknown_{native_result['reason']}"
            )
    elapsed = monotonic() - started

    proof = None
    checked_states = None
    if status in ("safe", "unsafe"):
        if native_result.get("certificate_format") != FORMAT128:
            raise ValueError("two-word native certificate format differs")
        defender = status == "safe"
        proof = {
            "format": FORMAT128,
            "size": size,
            "targets": list(targets),
            "defender": defender,
            "choices": native_result["residual_choices"],
            "pairing_leaves": native_result["residual_pairing_leaves"],
        }
        checked_states = replay_pairing_residual128(
            size, targets, proof, defender
        )

    report = {
        "schema": "connectplay-strip-edge-coupled128-run-v1",
        "width": args.width,
        "size": size,
        "period": [2 * args.width, 4],
        "targets": list(targets),
        "targets_sha256": hashlib.sha256(target_bytes).hexdigest(),
        "coverage": coverage,
        "acceptance": str(acceptance_path.relative_to(ROOT)),
        "acceptance_sha256": acceptance_sha,
        "native": native_relative,
        "native_sha256": native_sha,
        "parameters": {
            "max_states": args.max_states,
            "process_seconds": args.seconds,
            "address_space_gib": args.memory_gib,
            "pairing_nodes": args.pairing_nodes,
            "order_seed": args.order_seed,
        },
        "status": status,
        "elapsed_seconds": round(elapsed, 3),
        "returncode": returncode,
        "stderr_tail": stderr,
        "native_result": native_result,
        "proof": proof,
        "proof_checked": checked_states is not None,
        "checked_states": checked_states,
        "tool_sha256": digest(Path(__file__)),
        "boundary": (
            "Every unknown status is inconclusive; a terminal result counts only "
            "after independent replay."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sha = write_record(args.output, report)
    print(json.dumps({"status": status, "sha256": sha, "elapsed": elapsed}))


if __name__ == "__main__":
    main()
