"""Run one full local-game boundary experiment with independent proof replay."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from time import monotonic

from connectplay import boundary_extension
from connectplay.block_residual import ResidualLocalGame
from connectplay.boundary_extension import (
    covered_ids,
    physical_lines,
    read_record,
    search_joint_boundary,
    verify_case,
    verify_case_search,
    write_new_record,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontier", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--case-index", type=int, required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=900)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--local-seconds", type=float, default=45)
    parser.add_argument("--process-timeout", type=float, default=90)
    parser.add_argument("--max-rounds", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20260905)
    parser.add_argument("--preserve", choices=("gains", "all"), default="gains")
    parser.add_argument("--stop-at-utc", default="2026-09-06T00:59:00+00:00",
                        help="Refuse new work after this time; parent guardian also stops replay")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be a new directory")
    stop_at = datetime.fromisoformat(args.stop_at_utc)
    if stop_at.tzinfo is None:
        parser.error("stop time must include an explicit timezone")
    if datetime.now(UTC) >= stop_at:
        parser.error("authorized computation deadline has arrived")
    manifest = read_record(args.frontier)
    if (manifest.get("schema") != "connectplay-boundary-extension-frontier-v1"
            or not 0 <= args.case_index < len(manifest["cases"])):
        parser.error("invalid frontier or case index")
    row = manifest["cases"][args.case_index]
    case_path = args.frontier.parent / row["path"]
    if hashlib.sha256(case_path.read_bytes()).hexdigest() != row["sha256"]:
        parser.error("case hash disagrees with frozen frontier")
    case = read_record(case_path)
    args.output.mkdir(parents=True)
    config = {"arguments": {key: str(value) if isinstance(value, Path) else value
                            for key, value in vars(args).items()},
              "case_sha256": row["sha256"], "case_name": case["name"],
              "frontier_sha256": hashlib.sha256(args.frontier.read_bytes()).hexdigest(),
              "native_sha256": hashlib.sha256(args.native.read_bytes()).hexdigest()}
    source_files = [Path(__file__), Path(boundary_extension.__file__)]
    source_files.extend(Path(boundary_extension.__file__).parent / name for name in (
        "block_coverage.py", "block_grouped.py", "block_search.py", "block_native.py",
        "block_residual.py", "block_proof_cache.py", "game.py"))
    config["source_sha256"] = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                               for path in source_files}
    write_new_record(args.output / "config.json", config)
    tick = monotonic()
    tiling = verify_case(case)
    parent_replay_seconds = monotonic() - tick
    initial = case["core_independent"]
    required = case["comparison"]["core_gained_ids"] if args.preserve == "gains" else (
        case["comparison"]["core_independent_covered_ids"])
    remaining = (stop_at - datetime.now(UTC)).total_seconds()
    if remaining <= 60:
        write_new_record(args.output / "deadline-stop.json", {
            "status": "deadline_stop_before_search",
            "parent_replay_seconds": parent_replay_seconds})
        return
    versions = 0
    witnesses = 0
    with (args.output / "events.jsonl").open("x", buffering=1) as events:
        def event(record):
            events.write(json.dumps(record, separators=(",", ":")) + "\n")

        def checkpoint(best):
            nonlocal versions
            write_new_record(args.output / f"best-{versions:04d}.json.gz", best)
            versions += 1

        def witness(record):
            nonlocal witnesses
            filename = f"witness-{witnesses:05d}.json.gz"
            digest = write_new_record(args.output / filename, record)
            witnesses += 1
            event({"event": "verified_witness_saved", "path": filename, "sha256": digest,
                   "defender": record["defender"], "kind": record["kind"]})

        checkpoint(initial)
        result = search_joint_boundary(
            tiling, case["k"], initial, required,
            game_factory=partial(ResidualLocalGame, binary=args.native.resolve(),
                                 process_timeout=args.process_timeout),
            seconds=min(args.seconds, remaining - 60), max_states=args.max_states,
            local_seconds=args.local_seconds, max_rounds=args.max_rounds, seed=args.seed,
            on_event=event, on_best=checkpoint, on_witness=witness,
            reuse_defenses=(*case["pure_pairing"]["certificates"],
                           *case["inherited_same_boundary"]["certificates"]),
        )
    result.update(config)
    result["parent_replay_seconds"] = round(parent_replay_seconds, 6)
    result["preservation"] = args.preserve
    result["source_case"] = {key: case[key] for key in ("case_index", "name", "core_index", "area")}
    lines = physical_lines(tiling, case["k"])
    actual_ids = covered_ids(lines, result["best"]["certificates"])
    initial_ids = set(case["comparison"]["core_independent_covered_ids"])
    result["coverage_changes"] = {
        "gained_ids": sorted(actual_ids - initial_ids),
        "lost_ids": sorted(initial_ids - actual_ids),
        "gained_lines": [line for line in lines if line["id"] in actual_ids - initial_ids],
        "lost_lines": [line for line in lines if line["id"] in initial_ids - actual_ids],
        "required_gain_ids_retained": set(required) <= actual_ids,
    }
    digest = write_new_record(args.output / "result.json.gz", result)
    tick = monotonic()
    verify_case_search(case, result)
    verification_seconds = monotonic() - tick
    write_new_record(args.output / "verification.json", {
        "verified": True, "sha256": digest, "seconds": round(verification_seconds, 6)})
    coverage = result["best"]["coverage"]
    summary = {"case_index": args.case_index, "name": case["name"], "status": result["status"],
               "covered": coverage["covered"], "total": coverage["total"],
               "control_covered": initial["coverage"]["covered"],
               "improved_over_core_independent": (
                   coverage["covered"] > initial["coverage"]["covered"]),
               "above_eleven_twelfths": coverage["covered"] * 12 > coverage["total"] * 11,
               "gained_classes": len(actual_ids - initial_ids),
               "lost_classes": len(initial_ids - actual_ids),
               "required_gain_classes": len(required),
               "required_gains_retained": set(required) <= actual_ids,
               "attacks": len(result["attacks"]), "unknown": len(result["unknown"]),
               "stats": result["stats"], "setup_seconds": result["setup_seconds"],
               "search_seconds": result["search_seconds"],
               "parent_replay_seconds": result["parent_replay_seconds"],
               "final_verification_seconds": round(verification_seconds, 6), "sha256": digest}
    write_new_record(args.output / "summary.json", summary)
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
