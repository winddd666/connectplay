"""Audit and optionally solve the smallest unsplit-edge coupled strip cell."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from time import monotonic

from connectplay.block_search import centered_fork_cores, forcing_fork_cores
from connectplay.immutable_records import read_record
from connectplay.pairing_residual import FORMAT, replay_pairing_residual
from connectplay.strip_edge_coupled import (
    edge_coupled_pair_parts,
    edge_coupled_pair_targets,
    verify_edge_coupled_pair_coverage,
)
from tools.screen_strip_forcing_containment import find_containment

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FORCING_SCREEN = ROOT / (
    "certificates/defense-strip-forcing-containment-v1/screen-v1/screen.json"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_short_forcing_types(screen_path: Path) -> tuple[list[dict], str]:
    screen, screen_sha = read_record(screen_path)
    manifest_path = ROOT / screen["library_manifest"]
    manifest, _ = read_record(manifest_path, screen["library_manifest_sha256"])
    catalog, _ = read_record(
        manifest_path.parent / manifest["types_file"], manifest["types_file_sha256"]
    )
    types = []
    for bundle in catalog["existing_type_bundles"]:
        audit, _ = read_record(ROOT / bundle["audit"], bundle["audit_sha256"])
        source, _ = read_record(ROOT / bundle["catalog"], bundle["catalog_sha256"])
        if audit.get("verified") is not True:
            raise ValueError("short-forcing source lacks its cold audit")
        types.extend(source["types"])
    types.extend(catalog["types"])
    types = [
        {**row, "abstract_targets": sorted(set(row["abstract_targets"]))}
        for row in types
    ]
    types.sort(key=lambda row: (row["target_count"], row["union_cells"], row["type_id"]))
    if (
        screen.get("total_types") != len(types)
        or len(types) != 829
        or len({row["type_id"] for row in types}) != len(types)
    ):
        raise ValueError("short-forcing screen identity differs")
    return types, screen_sha


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=int, default=11)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--max-states", type=int, default=1_000_000)
    parser.add_argument("--seconds", type=float, default=30)
    parser.add_argument("--pairing-nodes", type=int, default=32)
    parser.add_argument("--order-seed", type=int, default=8)
    parser.add_argument(
        "--screen-short-forcing",
        action="store_true",
        help="screen the accepted 829-type library for direct containment",
    )
    parser.add_argument("--forcing-screen", type=Path, default=DEFAULT_FORCING_SCREEN)
    args = parser.parse_args()
    if args.output.exists() or args.max_states < 1 or args.seconds <= 0:
        parser.error("output must be new and budgets must be positive")

    targets = edge_coupled_pair_targets(args.width)
    target_bytes = json.dumps(list(targets), separators=(",", ":")).encode()
    coverage = verify_edge_coupled_pair_coverage(args.width)
    if not coverage["complete"]:
        raise ValueError("coupled response cell does not cover every physical G7")
    parts = edge_coupled_pair_parts(args.width)
    report = {
        "schema": "connectplay-strip-unsplit-edge-coupled-screen-v1",
        "width": args.width,
        "period": [2 * args.width, 4],
        "board_size": 8 * args.width,
        "targets": list(targets),
        "targets_sha256": hashlib.sha256(target_bytes).hexdigest(),
        "coverage": coverage,
        "coupling": (
            "one exact local-game responder controls both adjacent width-by-four halves"
        ),
        "boundary_assignment": {
            "left_half_outer_corner": "upper_left",
            "right_half_outer_corner": "upper_right",
            "internal_boundary": "two unsplit four-cell diagonal crossings",
            "half_corner_counts": coverage["half_corner_counts"],
            "internal_crossing_lengths": coverage["internal_crossing_lengths"],
        },
        "closure_escape": {
            "width11_block_independence": False,
            "internal_endpoint_exact_one": False,
            "reason": (
                "responses may cross the internal half boundary, and neither endpoint owns "
                "either internal 2+2 crossing"
            ),
        },
        "width11_two_corner_closure_premise_present": False,
        "known_attack_note": (
            "each half has one two-cell corner target, while every accepted width-11 "
            "closure source has a two-corner local family; the closure theorem cannot "
            "reuse those attacks directly, but this is not a safety result"
        ),
        "elementary_forcing_screen": {
            "centered_fork_cores": len(centered_fork_cores(targets)),
            "forced_reply_depth_2_cores": len(forcing_fork_cores(targets, 2)),
            "forced_reply_depth_3_cores": len(forcing_fork_cores(targets, 3)),
            "boundary": "zero excludes only these three elementary recognizers",
        },
        "search": {"status": "not_requested"},
        "certificate_meaning": {
            "safe": "a replayed 88-cell defense plus coverage proves a period-22x4 G7 defense",
            "unsafe": "a replayed attack excludes this one coupled target family",
            "unknown": "no mathematical conclusion",
        },
        "parts": {name: list(values) for name, values in parts.items()},
        "sources": {
            "src/connectplay/strip_edge_coupled.py": digest(
                ROOT / "src/connectplay/strip_edge_coupled.py"
            ),
            "tools/screen_strip_edge_coupled_pair.py": digest(Path(__file__)),
        },
    }

    if args.screen_short_forcing:
        types, forcing_screen_sha = load_short_forcing_types(
            args.forcing_screen.resolve(strict=True)
        )
        started = monotonic()
        hit = None
        for tested, row in enumerate(types, 1):
            witness = find_containment(targets, tuple(row["abstract_targets"]), 8 * args.width)
            if witness is not None:
                hit = {
                    "type_id": row["type_id"],
                    "target_count": row["target_count"],
                    "maker_moves": row["maker_moves"],
                    "tested_types": tested,
                    **witness,
                }
                break
        report["short_forcing_screen"] = {
            "source_screen_sha256": forcing_screen_sha,
            "library_types": len(types),
            "status": "forcing_containment" if hit else "no_library_containment",
            "tested_types": hit["tested_types"] if hit else len(types),
            "hit": hit,
            "seconds": round(monotonic() - started, 3),
            "boundary": (
                "a miss excludes only direct containment of these 829 forcing types"
            ),
        }

    if args.native is not None:
        native = args.native.resolve(strict=True)
        if 8 * args.width > 64:
            report["search"] = {
                "status": "not_run_native_size_limit",
                "native_limit": 64,
                "required_board_size": 8 * args.width,
                "next_backend": "separator-aware two-word residual DFPN with an independent replay",
            }
        else:
            request = " ".join(
                map(str, (8 * args.width, args.max_states, 2, len(targets), *targets))
            ) + "\n"
            try:
                completed = subprocess.run(
                    [str(native)],
                    input=request,
                    text=True,
                    capture_output=True,
                    timeout=args.seconds,
                    check=False,
                    env={
                        **os.environ,
                        "CONNECTPLAY_PAIRING_NODES": str(args.pairing_nodes),
                        "CONNECTPLAY_ORDER_SEED": str(args.order_seed),
                    },
                )
            except subprocess.TimeoutExpired:
                report["search"] = {"status": "unknown_time_limit"}
            else:
                if completed.returncode:
                    raise RuntimeError(
                        f"native exited {completed.returncode}: {completed.stderr[-1000:]}"
                    )
                result = json.loads(completed.stdout)
                status = result["status"]
                checked_states = None
                if status in ("safe", "unsafe"):
                    if result.get("certificate_format") != FORMAT:
                        raise ValueError("native certificate format differs")
                    defender = status == "safe"
                    certificate = {
                        "format": FORMAT,
                        "size": 8 * args.width,
                        "targets": list(targets),
                        "defender": defender,
                        "choices": result["residual_choices"],
                        "pairing_leaves": result["residual_pairing_leaves"],
                    }
                    checked_states = replay_pairing_residual(
                        8 * args.width, targets, certificate, defender
                    )
                report["search"] = {
                    "status": status if status != "unknown" else "unknown_state_limit",
                    "native_sha256": digest(native),
                    "max_states": args.max_states,
                    "pairing_nodes": args.pairing_nodes,
                    "order_seed": args.order_seed,
                    "visited": result.get("visited"),
                    "checked_states": checked_states,
                    "proof_checked": checked_states is not None,
                    "certificate": certificate if checked_states is not None else None,
                }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    compact_search = {
        key: value
        for key, value in report["search"].items()
        if key not in ("certificate",)
    }
    print(json.dumps({"output": str(args.output), "search": compact_search}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
