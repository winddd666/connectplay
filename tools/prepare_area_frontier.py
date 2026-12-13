"""Select a reproducible, shape-stratified discovery batch after a complete screen."""

import argparse
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from connectplay.block_records import open_records


def identity(row):
    return json.dumps([row["k"], row["tiling"]], sort_keys=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", type=Path, required=True)
    parser.add_argument("--screen", type=Path, required=True)
    parser.add_argument("--area", type=int, required=True)
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("samples must be positive")
    raw = args.parent.read_bytes()
    original = {identity(r): r for r in json.loads(raw)["unknown_templates"]
                if r["area"] == args.area}
    seen = set()
    remaining = {}
    source_records = {}
    for directory in sorted(args.screen.glob("deep-*")):
        with open_records(directory) as stream:
            for row in map(json.loads, stream):
                key = identity(row)
                if key not in original or key in seen or row.get("window") is not None:
                    raise ValueError("unexpected, duplicate, or window-only screen record")
                seen.add(key)
                if not row["status"].startswith("excluded"):
                    remaining[key] = {**original[key], "status": row["status"]}
                    source_records[key] = (directory, row)
    if seen != original.keys():
        raise ValueError("screen does not cover the full parent area")
    groups = defaultdict(list)
    for key, row in sorted(remaining.items()):
        groups[row["tiling"]["width"], len(row["tiling"]["profile"])].append(key)
    counts = dict.fromkeys(sorted(groups), 0)
    budget = min(args.samples, len(remaining))
    while sum(counts.values()) < budget:
        for group in counts:
            if counts[group] < len(groups[group]):
                counts[group] += 1
                if sum(counts.values()) == budget:
                    break
    selected = []
    for group, count in counts.items():
        pool = groups[group]
        indices = [len(pool) // 2] if count == 1 else [
            i * (len(pool) - 1) // (count - 1) for i in range(count)
        ]
        selected.extend(pool[i] for i in indices)
    if len(set(selected)) != budget:
        raise ValueError("sample allocation mismatch")
    args.output.mkdir(parents=True, exist_ok=True)
    seeds = args.output / "seeds"
    seeds.mkdir(exist_ok=True)
    index = {}
    for number, key in enumerate(selected):
        directory, row = source_records[key]
        name = f"{number:03d}.json.gz"
        seed = gzip.compress(json.dumps(row, separators=(",", ":")).encode(), mtime=0)
        (seeds / name).write_bytes(seed)
        index[key] = {"file": name, "sha256": hashlib.sha256(seed).hexdigest(),
                      "cores": len(row["cores"]), "source": str(directory),
                      "case_index": row["case_index"]}
    (seeds / "index.json").write_text(json.dumps(index, indent=2) + "\n")
    common = {"schema": "connectplay-area-discovery-v1", "area": args.area,
              "parent_sha256": hashlib.sha256(raw).hexdigest(),
              "screen": str(args.screen), "screened": len(seen),
              "screen_remaining": len(remaining),
              "selection": "Balanced width/height groups, evenly spaced sorted parameters.",
              "strata": [{"width": g[0], "height": g[1], "available": len(groups[g]),
                          "selected": count} for g, count in counts.items()]}
    (args.output / "frontier.json").write_text(json.dumps(
        {**common, "unknown_templates": [remaining[key] for key in selected]}, indent=2) + "\n")
    (args.output / "remaining.json").write_text(json.dumps(
        {**common, "unknown_templates": list(remaining.values())}, indent=2) + "\n")
    print(json.dumps({**common, "selected": budget,
                      "seed_cores": sum(item["cores"] for item in index.values())}, indent=2))


if __name__ == "__main__":
    main()
