"""Freeze small-period lattice-cover questions around the capacity-50 shape."""

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.constrained_capacity import verify_constrained_result
from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_cover import LatticeTiling, make_lattice_cover_problem

ROOT = Path(__file__).resolve().parents[1]
CAPACITY_ROOT = (ROOT / "certificates/defense-lattice-twelve-capacity-v1/deployment-v1/"
                 "positive-2302-early-v1")
FRONTIER_ROOT = (ROOT / "certificates/defense-lattice-positive2302-frontier-v1/"
                 "deployment-v1/remote-run-v1")
PERIODS = ((1, 1), (2, 1), (1, 2), (3, 1), (1, 3), (2, 2), (4, 1), (1, 4))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--max-area", type=int)
    parser.add_argument("--max-side", type=int)
    parser.add_argument("--min-area", type=int, default=1)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    if (args.max_area is None) != (args.max_side is None):
        parser.error("max-area and max-side must be supplied together")
    if args.max_area is None:
        if args.min_area != 1:
            parser.error("min-area requires an explicit grid scope")
        periods = PERIODS
        period_scope = {"kind": "curated-small", "periods": [list(p) for p in periods]}
    else:
        if not 1 <= args.min_area <= args.max_area or not 1 <= args.max_side <= 64:
            parser.error("invalid rectangular period scope")
        periods = tuple(
            (p, q)
            for p in range(1, args.max_side + 1)
            for q in range(1, args.max_side + 1)
            if args.min_area <= p * q <= args.max_area
        )
        if not periods:
            parser.error("rectangular period scope is empty")
        period_scope = {
            "kind": "bounded-rectangles",
            "min_area": args.min_area,
            "max_area": args.max_area,
            "max_side": args.max_side,
            "periods": [list(p) for p in periods],
        }
    result_paths = [CAPACITY_ROOT / "result.json.gz",
                    *sorted(FRONTIER_ROOT.glob("*/result.json.gz"))]
    sources = {}
    attacks = {}
    cells = None
    for path in result_paths:
        result, file_sha = read_record(path)
        review = verify_constrained_result(result, solver_seconds=90)
        problem = result["problem"]
        if (review["verified"] is not True
                or problem["source"].get("lattice_shape_class", 2302) != 2302
                or (cells is not None and problem["cells"] != cells)):
            raise ValueError("capacity source belongs to another physical shape")
        cells = problem["cells"]
        sources[str(path.relative_to(ROOT))] = file_sha
        for witness in result["attack_pool"]:
            key = frozenset(witness["targets"])
            attacks.setdefault(key, (witness, file_sha))
    minimal = []
    for key in sorted(attacks, key=lambda item: (len(item), tuple(sorted(item)))):
        if not any(old <= key for old in minimal):
            minimal.append(key)
    if len(minimal) != 1_207:
        raise ValueError("capacity-source minimal attack antichain changed")
    args.output.mkdir(parents=True)
    cases = []
    for period in periods:
        tiling = LatticeTiling(tuple(map(tuple, cells)), (6, 3, 2), period)
        kinds = list(range(period[0] * period[1]))
        cores = [{"kind": 0, "kinds": kinds, **attacks[key][0],
                  "source_result_sha256": attacks[key][1]} for key in minimal]
        problem = make_lattice_cover_problem(
            tiling, 7, cores,
            source={"purpose": "capacity-50 shape small-period full-cover search",
                    "capacity_results": sources},
        )
        name = f"period-{period[0]}x{period[1]}"
        path = args.output / f"{name}.json.gz"
        file_sha = write_record(path, problem)
        cases.append({"name": name, "problem": path.name, "file_sha256": file_sha,
                      "problem_sha256": problem["problem_sha256"],
                      "period": list(period), "line_classes": problem["line_classes"],
                      "target_variables": problem["target_variables"],
                      "seed_cores": len(cores)})
    manifest = {"schema": "connectplay-lattice-cover-manifest-v1",
                "shape_class": 2302, "cells": cells, "lattice": [6, 3, 2],
                "period_scope": period_scope,
                "source_results": sources, "minimal_seed_cores": len(minimal),
                "cases": cases}
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({"cases": len(cases), "minimal_seed_cores": len(minimal),
                      "manifest_sha256": manifest_sha}), flush=True)


if __name__ == "__main__":
    main()
