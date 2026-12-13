"""Cold-audit the 36-cell short-forcing structural screen."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, product
from pathlib import Path

import z3

from connectplay.game import DIRECTIONS
from connectplay.immutable_records import read_record, write_record
from tools.audit_paired_structural_forcing import (
    canonical_incidence,
    independent_embeddings,
    verify_tree,
)

ROOT = Path(__file__).resolve().parents[1]


def residue(point, lattice):
    x, y = point
    a, b, c = lattice
    n = y // c
    return (x - b * n) % a, y % c


def independent_triple_geometry(row):
    cells = tuple(map(tuple, row["source_cells"]))
    lattice = tuple(row["source_lattice"])
    kernel = tuple(row["triple_subgroup_mod3_kernel"])
    a, b, c = lattice
    if (
        len(cells) != 12
        or a * c != 12
        or len({residue(cell, lattice) for cell in cells}) != 12
    ):
        raise ValueError("cold triple source is not an index-12 transversal")
    if kernel == (0, 1):
        shift = (b, c)
        super_lattice = (a, (3 * b) % a, 3 * c)
    elif kernel in {(1, 0), (1, 1), (1, 2)}:
        shift = (a, 0)
        second = {(1, 0): b, (1, 1): 2 * a + b, (1, 2): a + b}[kernel]
        super_lattice = (3 * a, second, c)
    else:
        raise ValueError("cold triple subgroup kernel differs")
    merged = tuple(
        sorted(
            {
                (x + multiple * shift[0], y + multiple * shift[1])
                for x, y in cells
                for multiple in range(3)
            }
        )
    )
    if (
        len(merged) != 36
        or list(shift) != row["coset_shift_physical"]
        or [list(point) for point in merged] != row["triple_cells"]
        or list(super_lattice) != row["triple_lattice"]
        or len({residue(cell, super_lattice) for cell in merged}) != 36
    ):
        raise ValueError("cold triple geometry differs from source row")
    representatives = {
        residue(cell, super_lattice): (index, cell)
        for index, cell in enumerate(merged)
    }

    def locate(point):
        index, cell = representatives[residue(point, super_lattice)]
        aa, bb, cc = super_lattice
        dy = point[1] - cell[1]
        if dy % cc:
            raise ValueError("cold triple owner has nonintegral vertical coordinate")
        n = dy // cc
        dx = point[0] - cell[0] - bb * n
        if dx % aa:
            raise ValueError("cold triple owner has nonintegral horizontal coordinate")
        m = dx // aa
        return (m, n), index

    raw_lines = []
    for start, direction in product(merged, DIRECTIONS):
        parts = {}
        for offset in range(7):
            point = (
                start[0] + offset * direction[0],
                start[1] + offset * direction[1],
            )
            tile, index = locate(point)
            parts[tile] = parts.get(tile, 0) | 1 << index
        raw_lines.append(
            tuple(
                sorted(
                    {
                        mask
                        for mask in parts.values()
                        if mask.bit_count() >= 2
                    }
                )
            )
        )
    if len(raw_lines) != 144 or any(not line for line in raw_lines):
        raise ValueError("cold triple geometry has invalid rooted lines")
    lines = tuple(sorted(set(raw_lines)))
    pool = tuple(sorted({mask for line in lines for mask in line}))
    return lines, pool


def load_types(report):
    types = []
    for source in report["type_bundles"]:
        _manifest, manifest_sha = read_record(
            ROOT / source["manifest"], source["manifest_sha256"]
        )
        audit, audit_sha = read_record(
            ROOT / source["audit"], source["audit_sha256"]
        )
        catalog, catalog_sha = read_record(
            ROOT / source["catalog"], source["catalog_sha256"]
        )
        if (
            manifest_sha != source["manifest_sha256"]
            or audit_sha != source["audit_sha256"]
            or catalog_sha != source["catalog_sha256"]
            or audit.get("verified") is not True
            or audit.get("proof_manifest_sha256") != manifest_sha
        ):
            raise ValueError("cold triple type bundle binding differs")
        types.extend(catalog["types"])
    if Counter(row["target_count"] for row in types) != {3: 2, 4: 3, 5: 10}:
        raise ValueError("cold triple type counts differ")
    signatures = set()
    nodes = 0
    for row in types:
        abstract = tuple(row["abstract_targets"])
        signature = canonical_incidence(abstract)
        if signature in signatures:
            raise ValueError("cold triple type signatures are not unique")
        signatures.add(signature)
        checked = verify_tree(
            36, abstract, row["maker_moves"], row["forcing_tree"]
        )
        if checked != row["forcing_tree_nodes"]:
            raise ValueError("cold forcing tree does not transport to 36 cells")
        nodes += checked
    return types, nodes


def audit_case(task):
    case, row, types = task
    if (
        case["shape_class"] != row["shape_class"]
        or case["source_lattice"] != row["source_lattice"]
        or case["triple_subgroup"] != row["triple_subgroup"]
        or case["triple_subgroup_mod3_kernel"]
        != row["triple_subgroup_mod3_kernel"]
    ):
        raise ValueError("cold triple case identity differs")
    lines, pool = independent_triple_geometry(row)
    pairs = tuple(
        (left, right)
        for left, right in combinations(
            (mask for mask in pool if mask.bit_count() == 2), 2
        )
        if left & right
    )
    if (
        case["unique_line_classes"] != len(lines)
        or case["target_variables"] != len(pool)
        or case["pair_forks"] != len(pairs)
        or type(case["separation_rounds"]) is not int
        or case["separation_rounds"] < 1
        or type(case["discovered_forcing_clauses"]) is not int
        or case["discovered_forcing_clauses"] < 0
    ):
        raise ValueError("cold triple case metadata differs")
    variables = {mask: z3.Bool(f"cold_{mask}") for mask in pool}
    status = case["status"]
    if status == "structural_unsat":
        if case["model_targets"] is not None or not isinstance(case["unsat_core"], dict):
            raise ValueError("cold triple UNSAT fields differ")
        core = case["unsat_core"]
        if set(core) != {"lines", "pairs", "forcing"}:
            raise ValueError("cold triple UNSAT core fields differ")
        if (
            len(core["lines"]) != len(set(core["lines"]))
            or any(index not in range(len(lines)) for index in core["lines"])
        ):
            raise ValueError("cold triple line core differs")
        expected_pairs = set(pairs)
        core_pairs = [tuple(pair) for pair in core["pairs"]]
        if len(core_pairs) != len(set(core_pairs)) or any(
            pair not in expected_pairs for pair in core_pairs
        ):
            raise ValueError("cold triple pair core differs")
        types_by_id = {row["type_id"]: row for row in types}
        core_forcing = []
        seen_forcing = set()
        for forcing in core["forcing"]:
            if set(forcing) != {"type_id", "targets"}:
                raise ValueError("cold triple forcing core fields differ")
            type_row = types_by_id.get(forcing["type_id"])
            targets = tuple(forcing["targets"])
            key = forcing["type_id"], targets
            if (
                type_row is None
                or key in seen_forcing
                or len(targets) != type_row["target_count"]
                or len(set(targets)) != len(targets)
                or not set(targets) <= set(pool)
                or canonical_incidence(targets)
                != canonical_incidence(tuple(type_row["abstract_targets"]))
            ):
                raise ValueError("cold triple forcing core is not a valid embedding")
            seen_forcing.add(key)
            core_forcing.append(targets)
        solver = z3.Solver()
        solver.add(
            [z3.Or([variables[mask] for mask in lines[index]]) for index in core["lines"]]
        )
        solver.add(
            [
                z3.Or(z3.Not(variables[left]), z3.Not(variables[right]))
                for left, right in core_pairs
            ]
        )
        solver.add(
            [
                z3.Or([z3.Not(variables[mask]) for mask in family])
                for family in core_forcing
            ]
        )
        if solver.check() != z3.unsat:
            raise ValueError("cold triple stored core is satisfiable")
        core_clauses = len(core["lines"]) + len(core_pairs) + len(core_forcing)
    elif status == "structural_sat":
        if case["unsat_core"] is not None:
            raise ValueError("cold triple SAT case contains a core")
        selected = tuple(case["model_targets"])
        selected_set = set(selected)
        if (
            len(selected) != len(selected_set)
            or not selected_set <= set(pool)
            or any(not selected_set.intersection(line) for line in lines)
            or any({left, right} <= selected_set for left, right in pairs)
        ):
            raise ValueError("cold triple SAT model violates its skeleton")
        for type_row in types:
            if independent_embeddings(
                selected, tuple(type_row["abstract_targets"])
            ):
                raise ValueError("cold triple SAT model contains a forcing type")
        sizes = dict(sorted(Counter(mask.bit_count() for mask in selected).items()))
        if {int(key): value for key, value in case["model_target_sizes"].items()} != sizes:
            raise ValueError("cold triple SAT model size summary differs")
        core_clauses = None
    else:
        raise ValueError("unknown cold triple structural status")
    return {
        "sequence": case["sequence"],
        "status": status,
        "subgroup": case["triple_subgroup"],
        "core_clauses": core_clauses,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("screen", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("a new audit directory and 1..16 workers are required")
    report, report_sha = read_record(args.screen.resolve(strict=True))
    if (
        report.get("schema")
        != "connectplay-triple-structural-forcing-exploration-v1"
        or report.get("scope") != "all triple-tile pair-skeleton survivors"
        or report.get("board_size") != 36
        or report.get("all_trees_reverified_on_board_size") != 36
        or report.get("input_cases") != 470
        or len(report.get("cases", [])) != 470
    ):
        raise ValueError("cold triple structural report scope differs")
    source, source_sha = read_record(
        ROOT / report["screen"], report["screen_sha256"]
    )
    if (
        source_sha != report["screen_sha256"]
        or source.get("schema") != "connectplay-triple-tile-defense-screen-v1"
    ):
        raise ValueError("cold triple source screen binding differs")
    rows = [
        row
        for row in source["rows"]
        if row["skeleton"]["status"] == "pair_skeleton_sat"
    ]
    if len(rows) != 470:
        raise ValueError("cold triple source survivor count differs")
    types, tree_nodes = load_types(report)
    tasks = list(zip(report["cases"], rows, [types] * len(rows), strict=True))
    audited = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, result in enumerate(
            executor.map(audit_case, tasks, chunksize=1), 1
        ):
            audited.append(result)
            if index % 10 == 0:
                print(json.dumps({"audited": index}), flush=True)
    counts = dict(sorted(Counter(row["status"] for row in audited).items()))
    subgroup_counts = {
        subgroup: dict(
            sorted(
                Counter(
                    row["status"]
                    for row in audited
                    if row["subgroup"] == subgroup
                ).items()
            )
        )
        for subgroup in sorted({row["subgroup"] for row in audited})
    }
    if (
        counts != report["status_counts"]
        or subgroup_counts != report["subgroup_status_counts"]
        or sum(case["discovered_forcing_clauses"] for case in report["cases"])
        != report["discovered_forcing_clauses"]
    ):
        raise ValueError("cold triple structural totals differ")
    args.output.mkdir(parents=True)
    audit = {
        "schema": "connectplay-triple-structural-forcing-audit-v1",
        "verified": True,
        "screen_sha256": report_sha,
        "source_screen_sha256": source_sha,
        "forcing_types": len(types),
        "forcing_tree_nodes_reverified_on_36_cells": tree_nodes,
        "status_counts": counts,
        "subgroup_status_counts": subgroup_counts,
        "cases": audited,
        "current_auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "The cold audit independently reconstructs every 36-cell "
        "geometry, replays all transported trees, checks each UNSAT core, and "
        "searches every SAT model for all fifteen forbidden types.",
    }
    audit_sha = write_record(args.output / "audit.json", audit)
    print(
        json.dumps(
            {"verified": True, "status_counts": counts, "audit_sha256": audit_sha}
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
