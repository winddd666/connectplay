"""Screen marginal-surviving lattice witnesses with finite free tile patches.

This is an exploratory screen.  Every coverage clause comes from a global G7
whose complete set of protectable (at least two-cell) tile intersections lies
inside the finite patch.  One-cell intersections are deliberately discarded:
an independently safe local strategy cannot protect a singleton target.
"""

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, product
from pathlib import Path

import z3

from connectplay.game import DIRECTIONS
from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_cover import LatticeTiling

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROOFS = (
    ROOT / "certificates/defense-lattice-one-site-marginal-v1/proofs-v1"
)


def normalize_patch(points):
    points = set(points)
    first = min(x for x, _ in points)
    second = min(y for _, y in points)
    return tuple(sorted((x - first, y - second) for x, y in points))


def owner_factory(cells, lattice):
    a, b, c = lattice

    def residue(point):
        n = point[1] // c
        return (point[0] - b * n) % a, point[1] % c

    representatives = {residue(cell): (index, cell)
                       for index, cell in enumerate(cells)}
    if len(representatives) != 12:
        raise ValueError("shape is not a transversal of the claimed lattice")

    def owner(point):
        index, cell = representatives[residue(point)]
        dy = point[1] - cell[1]
        if dy % c:
            raise ValueError("vertical lattice owner reconstruction failed")
        n = dy // c
        dx = point[0] - cell[0] - b * n
        if dx % a:
            raise ValueError("horizontal lattice owner reconstruction failed")
        m = dx // a
        if (cell[0] + a * m + b * n, cell[1] + c * n) != point:
            raise ValueError("lattice owner reconstruction failed")
        return (m, n), index

    return owner


def independent_templates(cells, lattice):
    owner = owner_factory(cells, lattice)
    templates = []
    for start, direction in product(cells, DIRECTIONS):
        parts = {}
        for offset in range(7):
            point = (start[0] + offset * direction[0],
                     start[1] + offset * direction[1])
            tile, index = owner(point)
            parts[tile] = parts.get(tile, 0) | 1 << index
        templates.append(tuple(sorted(
            (tile, mask) for tile, mask in parts.items()
            if mask.bit_count() >= 2
        )))
    if len(templates) != 48 or any(not row for row in templates):
        raise ValueError("marginal survivor unexpectedly has singleton-only geometry")
    return tuple(templates)


def independent_window_lines(templates, patch):
    patch = tuple(sorted(patch))
    patch_set = set(patch)
    q = max(y for _, y in patch) + 1
    kind_of = {(x, y): x * q + y for x, y in patch}
    result = set()
    for template in templates:
        for source, _ in template:
            for destination in patch:
                delta = (destination[0] - source[0],
                         destination[1] - source[1])
                translated = tuple(
                    ((tile[0] + delta[0], tile[1] + delta[1]), mask)
                    for tile, mask in template
                )
                if all(tile in patch_set for tile, _ in translated):
                    result.add(tuple(sorted(
                        (kind_of[tile], mask) for tile, mask in translated
                    )))
    return tuple(sorted(result))


def generic_patches(radius):
    patches = {((0, 0),)}
    for dx in range(-radius, radius + 1):
        for dy in range(-radius, radius + 1):
            if dx or dy:
                patches.add(normalize_patch(((0, 0), (dx, dy))))
    neighbors = tuple(
        (dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy
    )
    level = {((0, 0),)}
    for _ in range(2):
        following = set()
        for patch in level:
            occupied = set(patch)
            for x, y in patch:
                for dx, dy in neighbors:
                    point = x + dx, y + dy
                    if point not in occupied:
                        following.add(normalize_patch((*patch, point)))
        patches.update(following)
        level = following
    patches.update({
        normalize_patch(((0, 0), (1, 0), (0, 1), (1, 1))),
        normalize_patch(((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))),
        normalize_patch(((0, 0), (1, 1), (-1, -1), (1, -1), (-1, 1))),
        normalize_patch(((0, 0), (1, 0), (2, 0), (0, 1), (0, 2))),
        normalize_patch(((0, 0), (0, 1), (0, 2), (1, 0), (2, 0))),
    })
    return patches


def candidate_patches(templates, radius, max_derived):
    patches = generic_patches(radius)
    supports = {normalize_patch(tile for tile, _ in template)
                for template in templates}
    patches.update(support for support in supports if len(support) <= 5)
    # Every relative displacement occurring on a real G7 is a useful two-tile
    # question, including displacements outside the generic radius.
    for support in supports:
        for left, right in combinations(support, 2):
            patches.add(normalize_patch((left, right)))

    # Glue two actual line supports at one shared tile.  These are the smallest
    # geometry-led patches in which two coverage clauses can interact.
    derived = set()
    support_rows = [row for row in supports if len(row) <= 5]
    for first in support_rows:
        for second in support_rows:
            for left in first:
                for right in second:
                    delta = left[0] - right[0], left[1] - right[1]
                    shifted = {(x + delta[0], y + delta[1]) for x, y in second}
                    union = set(first) | shifted
                    if len(union) <= 5:
                        derived.add(normalize_patch(union))
    ordered_derived = sorted(
        derived - patches,
        key=lambda row: (len(row),
                         (max(x for x, _ in row) + 1)
                         * (max(y for _, y in row) + 1), row),
    )
    patches.update(ordered_derived[:max_derived])
    return tuple(sorted(
        patches,
        key=lambda row: (len(row),
                         (max(x for x, _ in row) + 1)
                         * (max(y for _, y in row) + 1), row),
    ))


def universe_masks(templates):
    return tuple(sorted({mask for row in templates for _, mask in row}))


def mask_weights(templates):
    weights = Counter()
    for row in templates:
        for _, mask in row:
            weights[mask] += 1
    return weights


def solve_patch(lines, patch, attacks, templates, mode, *, core=False):
    q = max(y for _, y in patch) + 1
    kinds = tuple(x * q + y for x, y in patch)
    if mode == "exact_sft":
        masks = universe_masks(templates)
        pool = tuple((kind, mask) for kind in kinds for mask in masks)
    else:
        pool = tuple(sorted({item for line in lines for item in line}))
    variables = {item: z3.Bool(f"x_{item[0]}_{item[1]}") for item in pool}
    solver = z3.Solver()
    solver.set(random_seed=0, unsat_core=core)
    labels = {}

    def add(label, formula):
        if core:
            marker = z3.Bool(label)
            solver.assert_and_track(formula, marker)
            labels[label] = True
        else:
            solver.add(formula)

    for index, line in enumerate(lines):
        add(f"L{index}", z3.Or([variables[item] for item in line]))
        if mode == "exact_sft" and len(line) > 1:
            add(f"E{index}", z3.PbLe([(variables[item], 1) for item in line], 1))

    attack_instances = 0
    for kind in kinds:
        for index, targets in enumerate(attacks):
            items = tuple((kind, target) for target in targets)
            if all(item in variables for item in items):
                add(f"A{kind}_{index}", z3.Or([
                    z3.Not(variables[item]) for item in items
                ]))
                attack_instances += 1

    pair_clauses = 0
    pairs_by_kind = defaultdict(list)
    for kind, mask in pool:
        if mask.bit_count() == 2:
            pairs_by_kind[kind].append(mask)
    for kind, masks in pairs_by_kind.items():
        for left, right in combinations(masks, 2):
            if left & right:
                add(f"P{kind}_{left}_{right}", z3.Or(
                    z3.Not(variables[kind, left]),
                    z3.Not(variables[kind, right]),
                ))
                pair_clauses += 1

    upward_clauses = 0
    if mode in {"monotone_cover", "exact_sft"}:
        masks_by_kind = defaultdict(list)
        for kind, mask in pool:
            masks_by_kind[kind].append(mask)
        for kind, masks in masks_by_kind.items():
            for smaller in masks:
                for larger in masks:
                    if smaller != larger and smaller & larger == smaller:
                        add(f"U{kind}_{smaller}_{larger}", z3.Or(
                            z3.Not(variables[kind, smaller]),
                            variables[kind, larger],
                        ))
                        upward_clauses += 1

    if mode == "exact_sft":
        weights = mask_weights(templates)
        for kind in kinds:
            add(f"T{kind}", z3.PbEq([
                (variables[kind, mask], weight)
                for mask, weight in sorted(weights.items())
            ], 48))

    verdict = solver.check()
    if verdict != z3.sat and verdict != z3.unsat:
        raise ValueError(f"patch solver returned {verdict}: {solver.reason_unknown()}")
    result = {
        "status": "unsat" if verdict == z3.unsat else "sat",
        "variables": len(pool),
        "coverage_clauses": len(lines),
        "attack_clause_instances": attack_instances,
        "pair_clauses": pair_clauses,
        "upward_clauses": upward_clauses,
        "exact_capacity_clauses": len(kinds) if mode == "exact_sft" else 0,
        "exact_line_clauses": sum(len(line) > 1 for line in lines)
        if mode == "exact_sft" else 0,
    }
    if core and verdict == z3.unsat:
        result["unsat_core"] = sorted(str(label) for label in solver.unsat_core())
    return result


def minimal_attacks(rows):
    rows = {frozenset(row) for row in rows}
    minimal = []
    for row in sorted(rows, key=lambda item: (len(item), tuple(sorted(item)))):
        if row and not any(old <= row for old in minimal):
            minimal.append(row)
    return tuple(tuple(sorted(row)) for row in minimal)


def screen_case(task):
    case, proof_root_text, radius, max_derived, attack_source = task
    proof_root = Path(proof_root_text)
    proof, proof_sha = read_record(
        proof_root / case["proof_file"], case["proof_file_sha256"]
    )
    if (proof.get("status") != "marginal_feasible"
            or proof.get("shape_class") != case["shape_class"]
            or proof.get("lattice") != case["lattice"]
            or proof.get("cells") != case["cells"]
            or proof.get("attack_targets") is None):
        raise ValueError("marginal survivor proof binding differs")
    cells = tuple(map(tuple, case["cells"]))
    lattice = tuple(case["lattice"])
    marginal_attacks = tuple(tuple(row) for row in proof["attack_targets"])
    source_attack_records = len(marginal_attacks)
    if attack_source == "marginal-core":
        attacks = minimal_attacks(marginal_attacks)
    elif attack_source == "capacity-full":
        capacity, capacity_sha = read_record(
            ROOT / case["capacity_result"], case["capacity_result_sha256"]
        )
        if (capacity_sha != case["capacity_result_sha256"]
                or capacity.get("problem", {}).get("cells") != case["cells"]
                or not isinstance(capacity.get("attack_pool"), list)):
            raise ValueError("full capacity attack source differs")
        source_attack_records = len(capacity["attack_pool"])
        attacks = minimal_attacks(
            record["targets"] for record in capacity["attack_pool"]
        )
    else:
        raise ValueError("unknown attack source")
    templates = independent_templates(cells, lattice)
    patches = candidate_patches(templates, radius, max_derived)
    mode_order = ("seed_cover", "monotone_cover", "exact_sft")
    winner = None
    attempted = Counter()
    geometry_counts = Counter()
    for mode in mode_order:
        for patch in patches:
            lines = independent_window_lines(templates, patch)
            period = (max(x for x, _ in patch) + 1,
                      max(y for _, y in patch) + 1)
            library_lines = tuple(LatticeTiling(
                cells, lattice, period
            ).window_intersections(7, patch))
            if lines != library_lines:
                raise ValueError("independent and library window geometry differ")
            attempted[mode] += 1
            geometry_counts[(len(patch), len(lines))] += 1
            solved = solve_patch(lines, patch, attacks, templates, mode)
            if solved["status"] == "unsat":
                detailed = solve_patch(
                    lines, patch, attacks, templates, mode, core=True
                )
                winner = {
                    "mode": mode,
                    "patch": [list(point) for point in patch],
                    "period": list(period),
                    "patch_tiles": len(patch),
                    **detailed,
                }
                break
        if winner is not None:
            break
    return {
        "shape_class": case["shape_class"],
        "cells": case["cells"],
        "lattice": case["lattice"],
        "capacity_result": case["capacity_result"],
        "capacity_result_sha256": case["capacity_result_sha256"],
        "marginal_proof_file": case["proof_file"],
        "marginal_proof_file_sha256": proof_sha,
        "attack_source": attack_source,
        "source_attack_records": source_attack_records,
        "minimal_attack_antichain": len(attacks),
        "attack_targets": [list(row) for row in attacks],
        "raw_templates": len(templates),
        "unique_templates": len(set(templates)),
        "local_masks": len(universe_masks(templates)),
        "candidate_patches": len(patches),
        "attempted_by_mode": dict(attempted),
        "geometry_profile": [
            {"patch_tiles": size, "coverage_clauses": lines, "attempts": count}
            for (size, lines), count in sorted(geometry_counts.items())
        ],
        "winner": winner,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proofs", type=Path, default=DEFAULT_PROOFS)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--pair-radius", type=int, default=4)
    parser.add_argument("--max-derived", type=int, default=400)
    parser.add_argument(
        "--attack-source", choices=("marginal-core", "capacity-full"),
        default="marginal-core",
    )
    parser.add_argument(
        "--survivors-from", type=Path,
        help="screen only rows with no winner in an earlier immutable screen",
    )
    args = parser.parse_args()
    if (args.output.exists() or not 1 <= args.workers <= 16
            or not 1 <= args.pair_radius <= 8 or not 0 <= args.max_derived <= 5000):
        parser.error("new output and valid worker/search bounds required")
    proof_root = args.proofs.resolve(strict=True)
    manifest, manifest_sha = read_record(proof_root / "manifest.json")
    if (manifest.get("schema")
            != "connectplay-lattice-one-site-marginal-manifest-v1"
            or manifest.get("witness_counts", {}).get("marginal_feasible") != 226
            or manifest.get("shape_counts", {}).get("marginal_survivor") != 143):
        raise ValueError("marginal survivor scope differs")
    cases = [case for case in manifest["cases"]
             if case["status"] == "marginal_feasible"]
    if len(cases) != 226 or len({case["shape_class"] for case in cases}) != 143:
        raise ValueError("marginal survivor rows differ")
    earlier_sha = None
    if args.survivors_from is not None:
        earlier, earlier_sha = read_record(args.survivors_from)
        if (earlier.get("schema") != "connectplay-lattice-free-patch-screen-v1"
                or len(earlier.get("rows", [])) != 226):
            raise ValueError("earlier screen scope differs")
        survivor_keys = {
            (row["shape_class"], tuple(row["lattice"]))
            for row in earlier["rows"] if row["winner"] is None
        }
        cases = [case for case in cases
                 if (case["shape_class"], tuple(case["lattice"])) in survivor_keys]
        if len(cases) != len(survivor_keys):
            raise ValueError("earlier survivor rows differ from marginal manifest")
    tasks = [(case, str(proof_root), args.pair_radius, args.max_derived,
              args.attack_source)
             for case in cases]
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for completed, row in enumerate(executor.map(screen_case, tasks, chunksize=1), 1):
            rows.append(row)
            if completed % 25 == 0:
                print(json.dumps({"completed_witnesses": completed}), flush=True)
    rows.sort(key=lambda row: (row["shape_class"], row["lattice"]))
    witness_counts = Counter(
        "survivor" if row["winner"] is None else row["winner"]["mode"]
        for row in rows
    )
    by_shape = defaultdict(list)
    for row in rows:
        by_shape[row["shape_class"]].append(row["winner"] is not None)
    shape_counts = Counter(
        "excluded_all_witnesses" if all(values) else "survivor"
        for values in by_shape.values()
    )
    args.output.mkdir(parents=True)
    report = {
        "schema": "connectplay-lattice-free-patch-screen-v1",
        "scope": "226 one-site marginal-surviving index-12 lattice witnesses",
        "marginal_manifest_sha256": manifest_sha,
        "attack_source": args.attack_source,
        "survivors_from_sha256": earlier_sha,
        "screened_witnesses": len(rows),
        "screened_shape_classes": len(by_shape),
        "pair_radius": args.pair_radius,
        "max_derived_patches_per_witness": args.max_derived,
        "witness_counts": dict(sorted(witness_counts.items())),
        "shape_counts": dict(sorted(shape_counts.items())),
        "rows": rows,
        "semantics": {
            "seed_cover": "finite coverage plus audited local attack cores and pair forks",
            "monotone_cover": "seed_cover plus target-set upward closure",
            "exact_sft": "monotone_cover plus exactly-one contained-line coverage and "
                         "weighted local capacity T=48",
            "boundary": "SAT is only a screen survivor. exact_sft UNSAT uses the "
                        "capacity-48 equality/compactness reduction; the two cover modes "
                        "are direct finite-patch obstructions.",
        },
    }
    report_sha = write_record(args.output / "screen.json", report)
    print(json.dumps({
        "witness_counts": dict(witness_counts),
        "shape_counts": dict(shape_counts),
        "screen_sha256": report_sha,
    }), flush=True)


if __name__ == "__main__":
    main()
