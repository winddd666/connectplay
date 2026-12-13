"""Count block shapes independently of the tilings and strategies using them."""

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from connectplay.block_search import BandTiling


def canonical_shape(points):
    variants = []
    for swap in (False, True):
        for sx in (-1, 1):
            for sy in (-1, 1):
                transformed = [(sx * (y if swap else x), sy * (x if swap else y))
                               for x, y in points]
                xmin = min(x for x, _ in transformed)
                ymin = min(y for _, y in transformed)
                variants.append(tuple(sorted((x - xmin, y - ymin) for x, y in transformed)))
    return min(variants)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontier", type=Path, required=True)
    parser.add_argument("--area", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.frontier.read_bytes()
    groups = defaultdict(list)
    profiles = set()
    dimensions = defaultdict(list)
    seen = set()
    for index, row in enumerate(json.loads(raw)["unknown_templates"]):
        if row["area"] != args.area:
            continue
        tiling = BandTiling.from_dict(row["tiling"])
        if tiling.size != args.area or (row["k"], tiling) in seen:
            raise ValueError("invalid or duplicate input configuration")
        seen.add((row["k"], tiling))
        shape = canonical_shape([tiling.unlocate((0, 0), i) for i in range(tiling.size)])
        groups[shape].append({"parent_index": index, "k": row["k"], "tiling": row["tiling"]})
        profiles.add((tiling.width, tiling.profile))
        dimensions[tiling.width, len(tiling.profile)].append(tiling.profile)
    result = {
        "schema": "connectplay-block-shape-classes-v1", "area": args.area,
        "parent": str(args.frontier), "parent_sha256": hashlib.sha256(raw).hexdigest(),
        "configurations": len(seen), "row_profiles": len(profiles),
        "shape_classes": len(groups),
        "equivalence": "Single-block translation, quarter-turn rotation, and reflection only.",
        "note": "Congruent blocks need not define equivalent infinite tilings or strategies.",
        "dimensions": [{"width": w, "height": h, "configurations": len(rows),
                        "row_profiles": len(set(rows))}
                       for (w, h), rows in sorted(dimensions.items())],
        "classes": [{"class_index": index, "cells": cells, "members": members}
                    for index, (cells, members) in enumerate(sorted(groups.items()))],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key != "classes"}, indent=2))


if __name__ == "__main__":
    main()
