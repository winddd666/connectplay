"""Independently rebuild and audit the complete paired-tile SAT screen."""

import argparse
import hashlib
from collections import Counter
from itertools import combinations, product
from pathlib import Path

import z3

from connectplay.game import DIRECTIONS
from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def residue(point, lattice):
    x, y = point
    a, b, c = lattice
    quotient = y // c
    return (x - b * quotient) % a, y % c


def rebuild(row):
    cells = tuple(map(tuple, row["source_cells"]))
    a, b, c = row["source_lattice"]
    axis = row["pair_axis"]
    shift = (a, 0) if axis == 0 else (b, c)
    paired_lattice = (2 * a, b, c) if axis == 0 else (a, (2 * b) % a, 2 * c)
    paired = tuple(
        sorted({*cells, *((x + shift[0], y + shift[1]) for x, y in cells)})
    )
    representatives = {
        residue(cell, paired_lattice): (index, cell)
        for index, cell in enumerate(paired)
    }
    if len(paired) != 24 or len(representatives) != 24:
        raise ValueError("independent paired tile is not an index-24 transversal")

    def locate(point):
        index, cell = representatives[residue(point, paired_lattice)]
        aa, bb, cc = paired_lattice
        dy = point[1] - cell[1]
        if dy % cc:
            raise ValueError("independent owner second coordinate is nonintegral")
        n = dy // cc
        dx = point[0] - cell[0] - bb * n
        if dx % aa:
            raise ValueError("independent owner first coordinate is nonintegral")
        m = dx // aa
        if (cell[0] + aa * m + bb * n, cell[1] + cc * n) != point:
            raise ValueError("independent owner reconstruction failed")
        return (m, n), index

    lines = []
    for start, direction in product(paired, DIRECTIONS):
        parts = {}
        for offset in range(7):
            point = (
                start[0] + offset * direction[0],
                start[1] + offset * direction[1],
            )
            tile, index = locate(point)
            parts[tile] = parts.get(tile, 0) | 1 << index
        lines.append(
            tuple(
                sorted(
                    {
                        (0, mask)
                        for mask in parts.values()
                        if mask.bit_count() >= 2
                    }
                )
            )
        )
    if (
        list(shift) != row["pair_shift"]
        or [list(point) for point in paired] != row["paired_cells"]
        or list(paired_lattice) != row["paired_lattice"]
        or row["transversal_residues"] != 24
        or len(lines) != 96
    ):
        raise ValueError("stored paired geometry differs from independent rebuild")
    return lines


def audit_skeleton(row, lines):
    unique_lines = tuple(sorted(set(lines)))
    pool = tuple(sorted({item for line in unique_lines for item in line}))
    variables = {item: z3.Bool(f"x_{item[0]}_{item[1]}") for item in pool}
    formulas = {}
    for index, line in enumerate(unique_lines):
        formulas[f"L{index}"] = z3.Or([variables[item] for item in line])
    pair_index = 0
    pairs = [item for item in pool if item[1].bit_count() == 2]
    for left, right in combinations(pairs, 2):
        if left[0] == right[0] and left[1] & right[1]:
            formulas[f"P{pair_index}"] = z3.Or(
                z3.Not(variables[left]), z3.Not(variables[right])
            )
            pair_index += 1
    stored = row["skeleton"]
    geometry = row["geometry"]
    if (
        geometry["raw_rooted_line_orbits"] != 96
        or geometry["unique_protectable_line_classes"] != len(unique_lines)
        or geometry["singleton_only_rooted_lines"] != sum(not line for line in lines)
        or geometry["local_masks"] != len({mask for _, mask in pool})
        or stored["unique_line_classes"] != len(unique_lines)
        or stored["target_variables"] != len(pool)
        or stored["pair_attack_clauses"] != pair_index
    ):
        raise ValueError("paired screen counts differ from independent clauses")
    solver = z3.Solver()
    solver.add(list(formulas.values()))
    verdict = solver.check()
    if stored["status"] == "pair_skeleton_unsat":
        if verdict != z3.unsat or not stored["unsat_core"]:
            raise ValueError("stored paired UNSAT status differs")
        if any(label not in formulas for label in stored["unsat_core"]):
            raise ValueError("stored paired UNSAT core names an unknown clause")
        core_solver = z3.Solver()
        core_solver.add([formulas[label] for label in stored["unsat_core"]])
        if core_solver.check() != z3.unsat:
            raise ValueError("stored paired UNSAT core is satisfiable")
    elif stored["status"] == "pair_skeleton_sat":
        if verdict != z3.sat or stored["unsat_core"] is not None:
            raise ValueError("stored paired SAT status differs")
        selected = {(0, target) for target in stored["model_targets"]}
        if (
            not selected <= set(pool)
            or not all(any(item in selected for item in line) for line in unique_lines)
            or any(
                left in selected and right in selected
                for left, right in combinations(pairs, 2)
                if left[1] & right[1]
            )
        ):
            raise ValueError("stored paired SAT model violates a skeleton clause")
    else:
        raise ValueError("unexpected paired screen status")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("screen", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output is required")
    screen, screen_sha = read_record(args.screen)
    if (
        screen.get("schema") != "connectplay-paired-tile-defense-screen-v1"
        or screen.get("source_witnesses") != 226
        or screen.get("paired_witnesses") != 452
        or screen.get("source_shape_classes") != 143
    ):
        raise ValueError("paired screen scope differs")
    manifest_path = ROOT / screen["marginal_manifest"]
    manifest, manifest_sha = read_record(
        manifest_path, screen["marginal_manifest_sha256"]
    )
    survivors = {
        (row["shape_class"], tuple(row["lattice"]))
        for row in manifest["cases"]
        if row["status"] == "marginal_feasible"
    }
    keys = {
        (row["shape_class"], tuple(row["source_lattice"]))
        for row in screen["rows"]
    }
    if len(survivors) != 226 or keys != survivors:
        raise ValueError("paired rows do not cover the marginal survivors")
    statuses = Counter()
    core_clauses = 0
    for row in screen["rows"]:
        lines = rebuild(row)
        audit_skeleton(row, lines)
        statuses[row["skeleton"]["status"]] += 1
        core_clauses += len(row["skeleton"].get("unsat_core") or [])
    if dict(sorted(statuses.items())) != screen["status_counts"]:
        raise ValueError("independent paired status counts differ")
    audit = {
        "schema": "connectplay-paired-tile-defense-screen-audit-v1",
        "verified": True,
        "screen_sha256": screen_sha,
        "marginal_manifest_sha256": manifest_sha,
        "source_witnesses": len(survivors),
        "paired_witnesses": len(screen["rows"]),
        "status_counts": dict(sorted(statuses.items())),
        "replayed_unsat_core_clauses": core_clauses,
        "all_transversals_rebuilt": True,
        "all_96_rooted_orbits_rebuilt": True,
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "SAT means only that coverage and elementary pair attacks are "
        "consistent; it is not a local defense.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    audit_sha = write_record(args.output, audit)
    print({"status_counts": dict(statuses), "audit_sha256": audit_sha})


if __name__ == "__main__":
    main()
