"""Bounded, resumable-by-preset experiments on periodic local defense structures."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from dataclasses import asdict
from functools import partial
from itertools import product
from pathlib import Path
from time import monotonic

import z3

from connectplay.block_records import open_records
from connectplay.block_search import BandTiling, LocalGame, synthesize, verify_result


def cases(preset: str):
    if preset == "control":
        yield 8, BandTiling(4, (0, 1, 2), shared=True)
        yield 7, BandTiling(4, (0, 1, 2), shared=True)
        yield 7, BandTiling(4, (0, 1, 2))
        return
    if preset == "frontier12":
        for profile, phases in (((0, 0, 0), range(4)), ((0, 1, 0), range(2)), ((0, 0, 1), (3,))):
            for phase in phases:
                yield 7, BandTiling(4, profile, phases=(0, phase))
        return
    if preset == "periods":
        for columns in (1, 2, 3, 4):
            for signs in ((1, -1), (1, 1), (1, 1, -1, -1), (1, -1, 1, -1)):
                for phase in range(4):
                    phases = tuple(phase if i % 2 else 0 for i in range(len(signs)))
                    yield 7, BandTiling(4, (0, 1, 2), signs, phases, columns)
        return
    if preset == "shapes":
        for width in range(2, 7):
            for height in range(2, 7):
                if width * height > 24 or width * height % 2:
                    continue
                for steps in product((-1, 0, 1), repeat=height - 1):
                    nonzero = [s for s in steps if s]
                    if nonzero and nonzero[0] < 0:
                        continue
                    profile = [0]
                    for step in steps:
                        profile.append(profile[-1] + step)
                    for phase in range(width):
                        yield 7, BandTiling(width, tuple(profile), phases=(0, phase))
        return
    if preset == "larger":
        for width in range(2, 9):
            for height in range(2, 13):
                if not 14 <= width * height <= 32 or width * height % 2:
                    continue
                profiles = sorted(
                    {
                        tuple(0 for _ in range(height)),
                        tuple(range(height)),
                        tuple(i % 2 for i in range(height)),
                        tuple(i // 2 for i in range(height)),
                        tuple(min(i, height - 1 - i) for i in range(height)),
                    }
                )
                for profile in profiles:
                    for phase in sorted({0, width // 2}):
                        yield 7, BandTiling(width, profile, phases=(0, phase))
        return
    raise ValueError("unknown preset")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--preset", choices=("control", "periods", "shapes", "larger", "frontier12")
    )
    source.add_argument("--frontier", type=Path)
    parser.add_argument("--area", type=int, default=16)
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--shard-count", type=int, default=1)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--triple-forks", action="store_true")
    parser.add_argument("--centered-forks", action="store_true")
    parser.add_argument("--forcing-forks", action="store_true")
    parser.add_argument("--recursive-forks", action="store_true")
    parser.add_argument("--structural-only", action="store_true")
    parser.add_argument("--window", type=int, nargs=2, metavar=("COLUMNS", "BANDS"))
    parser.add_argument("--seed-directory", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=300)
    parser.add_argument("--template-seconds", type=float)
    parser.add_argument("--max-states", type=int, default=200_000)
    parser.add_argument("--minimize-states", type=int)
    parser.add_argument("--max-rounds", type=int, default=50)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if args.minimize_states is not None and args.minimize_states < 0:
        parser.error("minimization state budget must be nonnegative")
    if args.structural_only and not args.recursive_forks:
        parser.error("structural-only mode requires recursive rules")
    if args.window and min(args.window) < 1:
        parser.error("window dimensions must be positive")
    if args.shard_count < 1 or not 0 <= args.shard_index < args.shard_count:
        parser.error("shard index must lie in [0, shard count)")
    if args.template_seconds is not None and args.template_seconds < 0:
        parser.error("template seconds must be nonnegative")
    if not args.frontier and args.shard_count != 1:
        parser.error("sharding requires an explicit frontier")
    frontier = None
    if args.frontier:
        raw = args.frontier.read_bytes()
        frontier = {
            "parent_sha256": hashlib.sha256(raw).hexdigest(),
            "area": args.area,
            "cases": [r for r in json.loads(raw)["unknown_templates"] if r["area"] == args.area],
        }
        if args.shard_count != 1:
            frontier["partition"] = {"index": args.shard_index, "count": args.shard_count}
            frontier["cases"] = frontier["cases"][args.shard_index :: args.shard_count]
        planned = [(r["k"], BandTiling.from_dict(r["tiling"])) for r in frontier["cases"]]
        if not planned:
            raise ValueError("no unresolved templates at the requested area")
        args.preset = "frontier"
    else:
        planned = list(cases(args.preset))
    factory = LocalGame
    backend = {"name": "python"}
    seeds = None
    if args.seed_directory:
        seeds = json.loads((args.seed_directory / "index.json").read_text())
    seed_digest = None if seeds is None else hashlib.sha256(
        (args.seed_directory / "index.json").read_bytes()
    ).hexdigest()
    if args.native:
        from connectplay.block_native import NativeLocalGame

        binary = args.native.resolve(strict=True)
        factory = partial(NativeLocalGame, binary=binary)
        backend = {
            "name": "native",
            "sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
            "source_sha256": hashlib.sha256(
                (Path(__file__).parent / "local_game.cpp").read_bytes()
            ).hexdigest(),
            "per_query_timeout_seconds": 120,
        }
    args.output.mkdir(parents=True, exist_ok=True)
    start = monotonic()
    counts = Counter()
    processed = 0
    segments = []
    previous_seconds = 0.0
    if args.resume:
        previous = json.loads((args.output / "summary.json").read_text(encoding="ascii"))
        if (
            previous["preset"] != args.preset
            or previous["limits"]["max_local_states"] != args.max_states
            or previous["limits"]["max_rounds"] != args.max_rounds
            or previous["limits"].get("minimize_states") != args.minimize_states
            or previous["replayed"] != args.verify
            or previous.get("backend", {"name": "python"}) != backend
            or previous.get("frontier") != frontier
            or previous.get("triple_forks", False) != args.triple_forks
            or previous.get("centered_forks", False) != args.centered_forks
            or previous.get("forcing_forks", False) != args.forcing_forks
            or previous.get("recursive_forks", False) != args.recursive_forks
            or previous.get("structural_only", False) != args.structural_only
            or previous.get("window") != args.window
            or previous.get("seed_index_sha256") != seed_digest
            or previous["limits"].get("template_seconds") != args.template_seconds
        ):
            raise ValueError("resume requires the same family and per-template settings")
        with open_records(args.output) as stream:
            for index, line in enumerate(stream):
                row = json.loads(line)
                if row["case_index"] != index:
                    raise ValueError("cannot resume a discontinuous experiment log")
                counts[row["status"]] += 1
                processed += 1
        if processed != previous["processed"]:
            raise ValueError("log and summary disagree")
        previous_seconds = previous["seconds"]
        segments = previous.get(
            "segments",
            [
                {
                    "start_index": 0,
                    "processed": processed,
                    "seconds": previous_seconds,
                    "budget": previous["limits"]["batch_seconds"],
                }
            ],
        )
        if processed == len(planned):
            print(json.dumps(previous, indent=2))
            return
    initial_processed = processed
    with open_records(args.output, "a" if args.resume else "w") as stream:
        for index in range(processed, len(planned)):
            k, tiling = planned[index]
            if monotonic() - start >= args.seconds:
                break
            seed = None
            if seeds is not None:
                import gzip

                key = json.dumps([k, asdict(tiling)], sort_keys=True)
                item = seeds[key]
                raw = (args.seed_directory / item["file"]).read_bytes()
                if hashlib.sha256(raw).hexdigest() != item["sha256"]:
                    raise ValueError("seed archive digest mismatch")
                seed = json.loads(gzip.decompress(raw))
            result = synthesize(
                tiling,
                k,
                args.max_states,
                args.max_rounds,
                game_factory=factory,
                triple_forks=args.triple_forks,
                centered_forks=args.centered_forks,
                max_seconds=args.template_seconds,
                forcing_forks=args.forcing_forks,
                seed_result=seed,
                recursive_forks=args.recursive_forks,
                structural_only=args.structural_only,
                window=args.window,
                minimize_states=args.minimize_states,
            )
            if args.verify:
                verify_result(result)
            result["case_index"] = index
            stream.write(json.dumps(result, separators=(",", ":")) + "\n")
            stream.flush()
            processed += 1
            counts[result["status"]] += 1
            if processed % (5 if args.frontier else 25) == 0 or result["status"] == "candidate":
                print(
                    json.dumps(
                        {
                            "processed": processed,
                            "planned": len(planned),
                            "seconds": round(monotonic() - start, 2),
                            "counts": counts,
                        }
                    ),
                    flush=True,
                )
    summary = {
        "schema": "connectplay-block-search-v1",
        "rules": "rules-v1",
        "preset": args.preset,
        "frontier": frontier,
        "backend": backend,
        "triple_forks": args.triple_forks,
        "centered_forks": args.centered_forks,
        "forcing_forks": args.forcing_forks,
        "recursive_forks": args.recursive_forks,
        "structural_only": args.structural_only,
        "window": args.window,
        "seed_index_sha256": seed_digest,
        "z3_version": z3.get_version_string(),
        "planned": len(planned),
        "processed": processed,
        "completed": processed == len(planned),
        "counts": dict(counts),
        "seconds": round(previous_seconds + monotonic() - start, 3),
        "segments": [
            *segments,
            {
                "start_index": initial_processed,
                "processed": processed - initial_processed,
                "seconds": round(monotonic() - start, 3),
                "budget": args.seconds,
            },
        ],
        "limits": {
            "max_local_states": args.max_states,
            "minimize_states": args.minimize_states,
            "max_rounds": args.max_rounds,
            "smt_timeout_ms": 5000,
            "batch_seconds": args.seconds,
            "template_seconds": args.template_seconds,
        },
        "replayed": args.verify,
        "remaining": [{"k": k, "tiling": asdict(t)} for k, t in planned[processed:]],
    }
    (args.output / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="ascii"
    )
    print(
        json.dumps(
            {k: v for k, v in summary.items() if k not in ("remaining", "frontier")}, indent=2
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
