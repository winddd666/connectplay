"""Mine bounded obstruction rules and prepare independently replayable restart seeds."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from itertools import permutations
from pathlib import Path

from connectplay.block_records import open_records
from connectplay.block_search import centered_fork_cores, forcing_fork_cores


def small_canonical(targets):
    """Exact incidence canonical form for small edge sets, ignoring unused cells."""
    support = 0
    for target in targets:
        support |= target
    return min(
        tuple(sorted(sum(1 << j for j, t in enumerate(order) if t >> i & 1)
                     for i in range(support.bit_length()) if support >> i & 1))
        for order in permutations(targets)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    seeds = args.output / "seeds"
    seeds.mkdir(exist_ok=True)
    counts = Counter()
    sizes = Counter()
    motifs = {}
    index = {}
    sources = {}
    for directory in sorted(args.source.glob("deep-*")):
        with open_records(directory) as stream:
            for row in map(json.loads, stream):
                counts["templates"] += 1
                for core in row["cores"]:
                    targets = core["targets"]
                    counts["cores"] += 1
                    sizes[len(targets)] += 1
                    old = bool(centered_fork_cores(targets))
                    new = bool(forcing_fork_cores(targets))
                    counts["centered_matches"] += old
                    counts["forcing_matches"] += new
                    counts["forcing_without_centered"] += new and not old
                    if len(targets) <= 5:
                        key = str((len(targets), small_canonical(targets)))
                        motif = motifs.setdefault(key, {
                            "count": 0, "edges": [[i for i in range(24) if t >> i & 1]
                                                   for t in targets],
                            "forcing": new, "centered": old,
                        })
                        motif["count"] += 1
                if row["status"].startswith("unknown_"):
                    key = json.dumps([row["k"], row["tiling"]], sort_keys=True)
                    name = f"{len(index):03d}.json.gz"
                    raw = gzip.compress(json.dumps(row, separators=(",", ":")).encode(), mtime=0)
                    (seeds / name).write_bytes(raw)
                    index[key] = {"file": name, "sha256": hashlib.sha256(raw).hexdigest(),
                                  "cores": len(row["cores"])}
        source = directory / "results.jsonl.gz"
        sources[str(source)] = hashlib.sha256(source.read_bytes()).hexdigest()
        print(json.dumps({"batch": directory.name, **counts}), flush=True)
    (seeds / "index.json").write_text(json.dumps(index, indent=2) + "\n")
    report = {"counts": counts, "edge_counts": sizes, "sources": sources,
              "small_isomorphism_classes": sorted(motifs.values(), key=lambda m: -m["count"]),
              "seed_templates": len(index), "seed_cores": sum(v["cores"] for v in index.values())}
    (args.output / "core-analysis.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k not in
                      ("sources", "small_isomorphism_classes")}), flush=True)


if __name__ == "__main__":
    main()
