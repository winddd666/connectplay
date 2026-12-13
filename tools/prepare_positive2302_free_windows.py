"""Freeze finite free-window obstructions for the capacity-50 lattice shape."""

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.constrained_capacity import verify_constrained_result
from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_cover import LatticeTiling, make_lattice_cover_problem

ROOT = Path(__file__).resolve().parents[1]
CAPACITY_ROOT = (
    ROOT / "certificates/defense-lattice-twelve-capacity-v1/deployment-v1/"
    "positive-2302-early-v1"
)
FRONTIER_ROOT = (
    ROOT / "certificates/defense-lattice-positive2302-frontier-v1/"
    "deployment-v1/remote-run-v1"
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verified_attack_antichain():
    result_paths = [
        CAPACITY_ROOT / "result.json.gz",
        *sorted(FRONTIER_ROOT.glob("*/result.json.gz")),
    ]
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
    return cells, sources, attacks, minimal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--max-first", type=int, default=4)
    parser.add_argument("--max-second", type=int, default=4)
    args = parser.parse_args()
    if (args.output.exists() or not 1 <= args.max_first <= 12
            or not 1 <= args.max_second <= 12):
        parser.error("new output and window sides in 1..12 required")
    cells, sources, attacks, minimal = verified_attack_antichain()
    args.output.mkdir(parents=True)
    cases = []
    scopes = [
        (f"window-{p}x{q}", (p, q),
         tuple((m, n) for m in range(p) for n in range(q)))
        for p, q in product_periods(args.max_first, args.max_second)
    ]
    patch = ((0, 2), (0, 3), (1, 0), (1, 1), (1, 2))
    if args.max_first >= 2 and args.max_second >= 4:
        scopes.append(("patch-five", (2, 4), patch))
    for name, period, window in scopes:
        tiling = LatticeTiling(tuple(map(tuple, cells)), (6, 3, 2), period)
        lines = tiling.window_intersections(7, window)
        pool = {item for line in lines for item in line}
        kind_count = period[0] * period[1]
        cores = []
        for key in minimal:
            kinds = [kind for kind in range(kind_count)
                     if all((kind, target) in pool for target in key)]
            if kinds:
                witness, source_sha = attacks[key]
                cores.append({"kind": kinds[0], "kinds": kinds, **witness,
                              "source_result_sha256": source_sha})
        problem = make_lattice_cover_problem(
            tiling, 7, cores, window=window,
            source={"purpose": "finite free-window obstruction",
                    "capacity_results": sources},
        )
        path = args.output / f"{name}.json.gz"
        file_sha = write_record(path, problem)
        cases.append({
            "name": name,
            "problem": path.name,
            "file_sha256": file_sha,
            "problem_sha256": problem["problem_sha256"],
            "period": list(period),
            "line_classes": problem["line_classes"],
            "target_variables": problem["target_variables"],
            "seed_cores": len(cores),
        })
    manifest = {
        "schema": "connectplay-lattice-cover-manifest-v1",
        "scope": "finite-free-window",
        "shape_class": 2302,
        "cells": cells,
        "lattice": [6, 3, 2],
        "source_results": sources,
        "minimal_attack_antichain": len(minimal),
        "window_bounds": [args.max_first, args.max_second],
        "distinguished_patch": [list(point) for point in patch],
        "cases": cases,
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({"cases": len(cases),
                      "manifest_sha256": manifest_sha}), flush=True)


def product_periods(max_first, max_second):
    return tuple((p, q) for p in range(1, max_first + 1)
                 for q in range(1, max_second + 1))


if __name__ == "__main__":
    main()
