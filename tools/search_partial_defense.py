"""Search certified partial defenses and save explicit geometric repair obligations."""

import argparse
import gzip
import hashlib
import json
import platform
import subprocess
from collections import Counter
from functools import partial
from pathlib import Path

from connectplay.block_coverage import (
    diagnose_gaps,
    line_report,
    search_coverage,
    verify_partial,
    verify_repairs,
)
from connectplay.block_native import NativeLocalGame
from connectplay.block_search import BandTiling, LocalGame, replay_local
from connectplay.zetters import TARGETS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--k", type=int, default=7)
    parser.add_argument("--profile", nargs="+", type=int, default=[0, 1, 2])
    parser.add_argument("--signs", nargs="+", type=int, default=[1, -1])
    parser.add_argument("--phases", nargs="+", type=int, default=[0, 0])
    parser.add_argument("--column-period", type=int, default=1)
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("--diagnose-seconds", type=float, default=30)
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--max-rounds", type=int, default=2000)
    parser.add_argument("--source-head", help="Source checkout HEAD when running a copied bundle")
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify:
        with gzip.open(args.verify, "rt") as stream:
            result = json.load(stream)
        verify_partial(result)
        verify_repairs(result)
        args.output.write_text(json.dumps({"verified": True,
                                          "covered": result["coverage"]["covered"],
                                          "total": result["coverage"]["total"]}) + "\n")
        return
    if args.output.exists():
        parser.error("output must be a new directory")
    args.output.mkdir(parents=True)
    tiling = BandTiling(4, tuple(args.profile), signs=tuple(args.signs),
                       phases=tuple(args.phases), column_period=args.column_period)
    factory = LocalGame if args.native is None else partial(
        NativeLocalGame, binary=args.native.resolve(strict=True))
    initial = []
    if tiling.size == 12:
        game = factory(12, TARGETS, args.max_states)
        rows = game.certificate(True)
        count = replay_local(12, list(TARGETS), rows, True)
        initial = [{"kind": kind, "targets": list(TARGETS), "defense": rows,
                    "checked_states": count}
                   for kind in range(len(tiling.signs) * tiling.column_period)]
    result = search_coverage(tiling, args.k, game_factory=factory, initial=initial,
                             max_states=args.max_states, max_seconds=args.seconds,
                             max_rounds=args.max_rounds)
    result["initial_coverage"] = line_report(tiling, args.k, initial)["covered"]
    result["repairs"] = diagnose_gaps(result, game_factory=factory, max_states=args.max_states,
                                      max_seconds=args.diagnose_seconds)
    root = Path(__file__).resolve().parents[1]
    result["provenance"] = {
        "host": platform.node(), "python": platform.python_version(),
        "git_head": args.source_head or subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
        "source_sha256": {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in sorted([*root.glob("src/connectplay/*.py"),
                                           Path(__file__).resolve(),
                                           root / "tools/local_game.cpp"])},
        "binary_sha256": None if args.native is None else hashlib.sha256(
            args.native.read_bytes()).hexdigest(),
    }
    raw = json.dumps(result, separators=(",", ":")).encode()
    (args.output / "result.json.gz").write_bytes(gzip.compress(raw, mtime=0))
    summary = {k: result[k] for k in ("tiling", "k", "initial_coverage", "upper_bound",
                                     "status", "rounds", "local_calls", "local_states", "seconds")}
    summary.update(covered=result["coverage"]["covered"], total=result["coverage"]["total"],
                   gaps=len(result["coverage"]["gaps"]),
                   repair_counts=dict(Counter(r["status"] for r in result["repairs"])),
                   sha256=hashlib.sha256((args.output / "result.json.gz").read_bytes()).hexdigest())
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (args.output / "gaps.json").write_text(json.dumps(result["coverage"], indent=2) + "\n")
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
