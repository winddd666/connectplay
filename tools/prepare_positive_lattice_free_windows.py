"""Prepare rectangular free-window cover questions from positive capacity results."""

import argparse
import json
from pathlib import Path

from connectplay.constrained_capacity import verify_constrained_result
from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_cover import LatticeTiling, make_lattice_cover_problem

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--shape-class", type=int, required=True)
    parser.add_argument("--lattice", type=int, nargs=3, required=True)
    parser.add_argument("--source-result", type=Path, action="append", required=True)
    parser.add_argument("--max-first", type=int, default=4)
    parser.add_argument("--max-second", type=int, default=4)
    parser.add_argument("--patch-tile", type=int, nargs=2, action="append")
    args = parser.parse_args()
    if (args.output.exists() or args.shape_class < 0
            or not 1 <= args.max_first <= 12 or not 1 <= args.max_second <= 12):
        parser.error("new output, nonnegative class, and window sides in 1..12 required")
    cells = None
    sources = {}
    attacks = {}
    for path in args.source_result:
        path = path.resolve(strict=True)
        result, file_sha = read_record(path)
        review = verify_constrained_result(result, solver_seconds=90)
        problem = result["problem"]
        witness = problem.get("source", {}).get("lattice_witness", {})
        if (review["verified"] is not True
                or problem.get("source", {}).get("lattice_shape_class")
                != args.shape_class
                or [witness.get(key) for key in ("a", "b", "c")] != args.lattice
                or (cells is not None and problem["cells"] != cells)):
            raise ValueError("capacity result belongs to another lattice shape")
        cells = problem["cells"]
        sources[str(path.relative_to(ROOT))] = file_sha
        for attack in result["attack_pool"]:
            key = frozenset(attack["targets"])
            attacks.setdefault(key, (attack, file_sha))
    minimal = []
    for key in sorted(attacks, key=lambda item: (len(item), tuple(sorted(item)))):
        if not any(old <= key for old in minimal):
            minimal.append(key)
    if cells is None or not minimal:
        raise ValueError("no reusable capacity attack cores")
    args.output.mkdir(parents=True)
    cases = []
    scopes = [
        (f"shape-{args.shape_class:04d}-window-{p}x{q}", (p, q),
         tuple((m, n) for m in range(p) for n in range(q)))
        for p in range(1, args.max_first + 1)
        for q in range(1, args.max_second + 1)
    ]
    if args.patch_tile:
        patch = tuple(sorted(tuple(tile) for tile in args.patch_tile))
        if (len(set(patch)) != len(patch)
                or any(m < 0 or n < 0 for m, n in patch)):
            parser.error("patch tiles must be distinct and nonnegative")
        patch_period = max(m for m, _ in patch) + 1, max(n for _, n in patch) + 1
        if any(value > 12 for value in patch_period):
            parser.error("patch bounding sides must be at most twelve")
        scopes.append((f"shape-{args.shape_class:04d}-patch-custom",
                       patch_period, patch))
    for name, period, window in scopes:
        p, q = period
        tiling = LatticeTiling(
            tuple(map(tuple, cells)), tuple(args.lattice), period
        )
        lines = tiling.window_intersections(7, window)
        pool = {item for line in lines for item in line}
        cores = []
        for key in minimal:
            kinds = [kind for kind in range(p * q)
                     if all((kind, target) in pool for target in key)]
            if kinds:
                attack, source_sha = attacks[key]
                cores.append({"kind": kinds[0], "kinds": kinds, **attack,
                              "source_result_sha256": source_sha})
        problem = make_lattice_cover_problem(
            tiling, 7, cores, window=window,
            source={"purpose": "finite free-window obstruction",
                    "shape_class": args.shape_class,
                    "capacity_results": sources},
        )
        problem_path = args.output / f"{name}.json.gz"
        file_sha = write_record(problem_path, problem)
        cases.append({
            "name": name,
            "problem": problem_path.name,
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
        "shape_class": args.shape_class,
        "cells": cells,
        "lattice": args.lattice,
        "source_results": sources,
        "source_attack_records": len(attacks),
        "minimal_attack_antichain": len(minimal),
        "window_bounds": [args.max_first, args.max_second],
        "custom_patch": args.patch_tile,
        "cases": cases,
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({"shape_class": args.shape_class, "cases": len(cases),
                      "source_attacks": len(attacks), "minimal_attacks": len(minimal),
                      "manifest_sha256": manifest_sha}), flush=True)


if __name__ == "__main__":
    main()
