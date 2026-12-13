"""Explore one historical large tiling using the independently checked residual oracle."""

import argparse
import gzip
import hashlib
import json
import random
from functools import partial
from pathlib import Path
from time import monotonic

from connectplay.block_coverage import line_report, search_coverage, verify_partial
from connectplay.block_grouped import verify_defense
from connectplay.block_residual import ResidualLocalGame
from connectplay.block_search import BandTiling


def read_record(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if raw.startswith(b"\x1f\x8b") else raw)


def archive(path, result):
    raw = gzip.compress(json.dumps(result, separators=(",", ":")).encode(), mtime=0)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(raw)
    temporary.replace(path)
    return hashlib.sha256(raw).hexdigest()


def pairing_initial(tiling, k, seed, random_count):
    """Choose a certified pairing lower bound before any expensive local game.

    Each pair has its own two-cell proof. Candidates use coordinate order,
    physical neighbors, and a fixed random seed; choosing among them changes
    performance only and does not enter the proof checker.
    """
    if random_count < 0:
        raise ValueError("pairing random count must be nonnegative")
    kinds = 1 if tiling.shared else len(tiling.signs) * tiling.column_period
    pools = []
    for kind in range(kinds):
        tile = kind % tiling.column_period, kind // tiling.column_period
        points = [tiling.unlocate(tile, i) for i in range(tiling.size)]
        rng = random.Random(seed + 1009 * kind)
        pairings = set()

        def remember(order, collection=pairings):
            collection.add(tuple(sorted(tuple(sorted(order[i:i + 2]))
                                        for i in range(0, tiling.size, 2))))

        remember(list(range(tiling.size)))
        remember(sorted(range(tiling.size), key=lambda i: points[i]))
        remember(sorted(range(tiling.size), key=lambda i: (points[i][1], points[i][0])))
        for reverse in (False, True):
            remaining = set(range(tiling.size))
            order = []
            while remaining:
                first = max(remaining) if reverse else min(remaining)
                remaining.remove(first)
                second = min(remaining, key=lambda j: (
                    abs(points[first][0] - points[j][0])
                    + abs(points[first][1] - points[j][1]), j))
                remaining.remove(second)
                order.extend([first, second])
            remember(order)
        for _ in range(random_count):
            order = list(range(tiling.size))
            rng.shuffle(order)
            remember(order)
        policies = []
        for pairs in sorted(pairings):
            certificate = {
                "kind": kind, "targets": sorted(sum(1 << i for i in pair) for pair in pairs),
                "components": [{"cells": list(pair), "certificate": {
                    "targets": [3], "defense": [[1, 0, 1], [2, 0, 0]], "checked_states": 3,
                }} for pair in pairs],
                "checked_states": 3 * len(pairs),
            }
            verify_defense(tiling.size, certificate)
            policies.append(certificate)
        pools.append(policies)
    selected = [pool[0] for pool in pools]
    best = line_report(tiling, k, selected)["covered"]
    for _ in range(2):
        improved = False
        for kind, pool in enumerate(pools):
            for policy in pool:
                candidate = [*selected[:kind], policy, *selected[kind + 1:]]
                coverage = line_report(tiling, k, candidate)["covered"]
                if coverage > best:
                    best, selected, improved = coverage, candidate, True
        if not improved:
            break
    return selected, {"method": "verified_two_cell_components", "seed": seed,
                      "random_pairings_per_kind": random_count,
                      "candidates_per_kind": list(map(len, pools)), "covered": best}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontier", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--case-index", type=int, required=True,
                        help="Zero-based index in the new frontier cases, not legacy case_index")
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=600)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--max-rounds", type=int, default=100_000)
    parser.add_argument("--minimize-states", type=int, default=100_000)
    parser.add_argument("--process-timeout", type=float, default=120)
    parser.add_argument("--local-seconds", type=float, default=60)
    parser.add_argument("--seed", type=int, default=20260905)
    parser.add_argument("--candidate-mode", choices=("preserve_model", "improve"),
                        default="improve")
    parser.add_argument("--initialization", choices=("pairing", "empty"), default="pairing")
    parser.add_argument("--pairing-random", type=int, default=24)
    parser.add_argument("--skip-unresolved", action="store_true")
    parser.add_argument("--revisit-unresolved", action="store_true")
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--attack-source", type=Path, action="append", default=[])
    parser.add_argument("--checkpoint-seconds", type=float, default=15)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be a new directory")
    if args.checkpoint_seconds <= 0:
        parser.error("checkpoint seconds must be positive")
    frontier_raw = args.frontier.read_bytes()
    frontier = json.loads(frontier_raw)
    if (frontier.get("schema") != "connectplay-large-area-frontier-v1"
            or not 0 <= args.case_index < len(frontier["cases"])):
        parser.error("invalid frontier or case index")
    case = frontier["cases"][args.case_index]
    tiling = BandTiling.from_dict(case["tiling"])
    if tiling.size != case["area"] or not 2 <= tiling.size <= 32:
        parser.error("invalid local board size")
    initial = case["initial_certificates"]
    initialization = {"method": "provided_initial_certificates"}
    if args.initialization == "pairing":
        generated, initialization = pairing_initial(tiling, case["k"], args.seed,
                                                    args.pairing_random)
        if line_report(tiling, case["k"], generated)["covered"] > line_report(
                tiling, case["k"], initial)["covered"]:
            initial = generated
        else:
            initialization = {"method": "provided_initial_certificates"}
    resume = read_record(args.resume) if args.resume else None
    witnesses, sources = [], []
    for path in args.attack_source:
        source = read_record(path)
        if (source.get("schema") != "connectplay-partial-defense-v1"
                or BandTiling.from_dict(source["tiling"]).size != tiling.size):
            parser.error("attack source must be a partial-defense result of the same cell count")
        verify_partial(source)
        witnesses.extend(source.get("attack_pool", source.get("attacks", [])))
        sources.append({"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    binary = args.native.resolve(strict=True)
    metadata = {
        "name": case["name"], "frontier_case_index": args.case_index,
        "parent_sha256": hashlib.sha256(frontier_raw).hexdigest(), "parent_mapping": case["parent"],
        "native_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
        "resume_sha256": (hashlib.sha256(args.resume.read_bytes()).hexdigest()
                          if args.resume else None),
        "attack_sources": sources, "oracle": "residual", "process_timeout": args.process_timeout,
        "initialization": initialization,
    }
    args.output.mkdir(parents=True)
    config = {**metadata, "tiling": case["tiling"], "k": case["k"],
              "baseline_certificates": initial,
              "baseline_coverage": line_report(tiling, case["k"], initial),
              "arguments": {key: str(value) if isinstance(value, Path) else value
                            for key, value in vars(args).items() if key != "attack_source"}}
    (args.output / "config.json").write_text(json.dumps(config, indent=2) + "\n")
    checkpoint_time = 0

    def checkpoint(result):
        nonlocal checkpoint_time
        if monotonic() - checkpoint_time >= args.checkpoint_seconds:
            archive(args.output / "checkpoint.json.gz", {**result, **metadata})
            checkpoint_time = monotonic()

    with (args.output / "events.jsonl").open("w", buffering=1) as events:
        events.write(json.dumps({"event": "configuration", **config}) + "\n")

        def event(record):
            events.write(json.dumps(record, separators=(",", ":")) + "\n")

        result = search_coverage(
            tiling, case["k"], initial=initial, resume=resume, reuse_attacks=witnesses,
            game_factory=partial(ResidualLocalGame, binary=binary,
                                 process_timeout=args.process_timeout),
            max_states=args.max_states, max_seconds=args.seconds, max_rounds=args.max_rounds,
            minimize_states=args.minimize_states, seed=args.seed,
            on_local_limit="skip" if args.skip_unresolved else "stop",
            local_seconds=args.local_seconds, revisit_unresolved=args.revisit_unresolved,
            share_attacks=True, candidate_mode=args.candidate_mode,
            on_checkpoint=checkpoint, on_event=event,
        )
    result.update(metadata)
    # Commit the result before its potentially longer independent final replay;
    # the separate verification report marks whether that replay has finished.
    digest = archive(args.output / "result.json.gz", result)
    archive(args.output / "checkpoint.json.gz", result)
    verification_started = monotonic()
    verify_partial(result)
    (args.output / "verification.json").write_text(json.dumps({
        "verified": True, "result_sha256": digest, "parent_sha256": metadata["parent_sha256"],
        "seconds": round(monotonic() - verification_started, 3),
    }, indent=2) + "\n")
    summary = {key: result[key] for key in (
        "name", "status", "rounds", "local_calls", "local_states", "seconds", "upper_bound",
        "limits", "parent_sha256", "native_sha256", "resume_sha256", "frontier_case_index",
        "minimize_calls", "minimize_limits", "heuristic_skips", "upper_bound_basis",
    )}
    summary.update(covered=result["coverage"]["covered"], total=result["coverage"]["total"],
                   sha256=digest, unique_attack_cores=len(result["attack_pool"]),
                   defense_pool=len(result["defense_pool"]),
                   unresolved_records=len(result["unresolved"]))
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
