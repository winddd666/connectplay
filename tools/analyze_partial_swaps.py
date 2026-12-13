"""Certify one-target replacements and measure the resulting global coverage tradeoff."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from functools import partial
from pathlib import Path
from time import monotonic

from connectplay.block_coverage import line_report, verify_partial
from connectplay.block_native import NativeLocalGame
from connectplay.block_search import BandTiling, LocalGame, SearchLimit, replay_local


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--seconds", type=float, default=60)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    args.output.mkdir(parents=True)
    raw = args.input.read_bytes()
    base = json.loads(gzip.decompress(raw))
    verify_partial(base)
    tiling = BandTiling.from_dict(base["tiling"])
    factory = LocalGame if args.native is None else partial(
        NativeLocalGame, binary=args.native.resolve(strict=True))
    selected = {c["kind"]: c for c in base["certificates"]}
    options = sorted({(p["kind"], p["mask"]) for g in base["coverage"]["gaps"]
                      for p in g["parts"] if p["mask"].bit_count() >= 2})
    planned = sum(len(selected[kind]["targets"]) for kind, _ in options)
    deadline = monotonic() + args.seconds
    trials = []
    for kind, added in options:
        for removed in selected[kind]["targets"]:
            if monotonic() >= deadline:
                break
            targets = sorted(set([added, *[t for t in selected[kind]["targets"] if t != removed]]))
            row = {"kind": kind, "added": added, "removed": removed, "targets": targets}
            try:
                game = factory(tiling.size, targets, 2_000_000, deadline=deadline)
                safe = game.safe()
                choices = game.certificate(safe)
                count = replay_local(tiling.size, targets, choices, safe)
                row.update(status="safe" if safe else "unsafe", choices=choices,
                           checked_states=count)
                if safe:
                    certificates = [c for c in base["certificates"] if c["kind"] != kind]
                    certificates.append({"kind": kind, "targets": targets, "defense": choices,
                                         "checked_states": count})
                    coverage = line_report(tiling, base["k"], certificates)
                    old = {(tuple(g["start"]), tuple(g["direction"]))
                           for g in base["coverage"]["gaps"]}
                    new = {(tuple(g["start"]), tuple(g["direction"])) for g in coverage["gaps"]}
                    row.update(covered=coverage["covered"], repaired=sorted(old - new),
                               introduced=sorted(new - old))
            except SearchLimit:
                row["status"] = "unknown"
            trials.append(row)
    report = {"parent_sha256": hashlib.sha256(raw).hexdigest(), "planned": planned,
              "processed": len(trials), "complete": len(trials) == planned,
              "scope": "one old target removed, one nonsingleton gap intersection added",
              "counts": dict(Counter(r["status"] for r in trials)),
              "safe_coverage_counts": dict(Counter(r["covered"] for r in trials
                                                   if r["status"] == "safe")),
              "trials": trials}
    (args.output / "swaps.json.gz").write_bytes(
        gzip.compress(json.dumps(report, separators=(",", ":")).encode(), mtime=0))
    summary = {k: v for k, v in report.items() if k != "trials"}
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
