"""Explore short-forcing obstructions on the 36-cell triple-tile survivors.

The 3/4/5-target hypergraph types were proved on a 24-cell board.  Their
stored strategies only play inside at most nine relevant cells and merge all
outside Breaker replies into one neutral branch.  This tool first replays the
same trees on 36 cells, then uses their relabelled embeddings as necessary
clauses for every triple-tile skeleton survivor.

This is a compact exploratory screen.  It stores enough of each UNSAT core to
check that result directly, and a complete final model for every SAT result.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path

import z3

from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import (
    canonical_incidence,
    enumerate_embeddings,
    verify_forcing_tree,
)
from tools.screen_triple_tile_defenses import triple_tiling

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCREEN = (
    ROOT / "certificates/defense-triple-tile-defense-v1/"
    "exploratory-screen-v1/screen.json"
)
DEFAULT_V2 = (
    ROOT / "certificates/defense-paired-structural-forcing-v2/proofs-v1"
)
DEFAULT_V2_AUDIT = (
    ROOT / "certificates/defense-paired-structural-forcing-v2/"
    "independent-audit-v1/audit.json"
)
DEFAULT_DEPTH5 = (
    ROOT / "certificates/defense-paired-structural-forcing-depth5-v1/proofs-v1"
)
DEFAULT_DEPTH5_AUDIT = (
    ROOT / "certificates/defense-paired-structural-forcing-depth5-v1/"
    "independent-audit-v1/audit.json"
)


def load_type_bundle(root: Path, audit_path: Path, catalog_key: str):
    manifest, manifest_sha = read_record(root / "manifest.json")
    audit, audit_sha = read_record(audit_path)
    if (
        audit.get("verified") is not True
        or audit.get("proof_manifest_sha256") != manifest_sha
    ):
        raise ValueError("forcing type bundle lacks its matching cold audit")
    catalog_name = manifest[catalog_key]
    catalog_sha = manifest[
        "forcing_types_sha256" if catalog_key == "forcing_types_file"
        else "types_file_sha256"
    ]
    catalog, checked_sha = read_record(root / catalog_name, catalog_sha)
    if checked_sha != catalog_sha:
        raise ValueError("forcing type catalog digest differs")
    return {
        "manifest": str((root / "manifest.json").relative_to(ROOT)),
        "manifest_sha256": manifest_sha,
        "audit": str(audit_path.relative_to(ROOT)),
        "audit_sha256": audit_sha,
        "catalog": str((root / catalog_name).relative_to(ROOT)),
        "catalog_sha256": catalog_sha,
    }, catalog["types"]


def reconstruct_case(row):
    tiling, shift = triple_tiling(
        tuple(map(tuple, row["source_cells"])),
        tuple(row["source_lattice"]),
        tuple(row["triple_subgroup_mod3_kernel"]),
    )
    if (
        list(shift) != row["coset_shift_physical"]
        or [list(point) for point in tiling.cells] != row["triple_cells"]
        or list(tiling.lattice) != row["triple_lattice"]
    ):
        raise ValueError("triple-tile geometry differs on reconstruction")
    raw_lines = tiling.intersection_classes(7)
    lines = tuple(
        sorted(
            {
                tuple(sorted({mask for kind, mask in line if kind == 0}))
                for line in raw_lines
            }
        )
    )
    if (
        len(raw_lines) != 144
        or any(not line for line in lines)
        or any(kind != 0 for line in raw_lines for kind, _ in line)
    ):
        raise ValueError("triple structural screen requires one target kind")
    pool = tuple(sorted({mask for line in lines for mask in line}))
    if (
        len(lines) != row["skeleton"]["unique_line_classes"]
        or len(pool) != row["skeleton"]["target_variables"]
    ):
        raise ValueError("triple skeleton metadata differs")
    return lines, pool


def solve_case(task):
    sequence, row, types = task
    lines, pool = reconstruct_case(row)
    pairs = tuple(
        (left, right)
        for left, right in combinations(
            (mask for mask in pool if mask.bit_count() == 2), 2
        )
        if left & right
    )
    variables = {mask: z3.Bool(f"x_{mask}") for mask in pool}
    solver = z3.Solver()
    solver.set(random_seed=0, unsat_core=True)
    for index, line in enumerate(lines):
        solver.assert_and_track(
            z3.Or([variables[mask] for mask in line]), z3.Bool(f"L{index}")
        )
    for index, pair in enumerate(pairs):
        solver.assert_and_track(
            z3.Or([z3.Not(variables[mask]) for mask in pair]),
            z3.Bool(f"P{index}"),
        )

    discovered = []
    discovered_keys = set()
    rounds = 0
    model_targets = None
    while True:
        verdict = solver.check()
        if verdict == z3.unsat:
            status = "structural_unsat"
            core_labels = sorted(str(label) for label in solver.unsat_core())
            break
        if verdict != z3.sat:
            raise ValueError(f"triple structural solver returned {verdict}")
        rounds += 1
        model = solver.model()
        selected = tuple(
            mask
            for mask in pool
            if z3.is_true(model.eval(variables[mask], model_completion=True))
        )
        new_rows = []
        for type_index, type_row in enumerate(types):
            for embedding in enumerate_embeddings(
                selected, tuple(type_row["abstract_targets"])
            ):
                family = tuple(embedding["targets"])
                key = type_index, family
                if key not in discovered_keys:
                    discovered_keys.add(key)
                    new_rows.append((type_index, family))
        if not new_rows:
            status = "structural_sat"
            core_labels = None
            model_targets = list(selected)
            break
        new_rows.sort()
        for type_index, family in new_rows:
            label = f"F{len(discovered)}"
            discovered.append((type_index, family))
            solver.assert_and_track(
                z3.Or([z3.Not(variables[mask]) for mask in family]),
                z3.Bool(label),
            )

    if status == "structural_unsat":
        core = {"lines": [], "pairs": [], "forcing": []}
        for label in core_labels:
            index = int(label[1:])
            if label[0] == "L":
                core["lines"].append(index)
            elif label[0] == "P":
                core["pairs"].append(list(pairs[index]))
            elif label[0] == "F":
                type_index, family = discovered[index]
                core["forcing"].append(
                    {
                        "type_id": types[type_index]["type_id"],
                        "targets": list(family),
                    }
                )
            else:
                raise ValueError("unknown triple structural core label")
    else:
        core = None

    return {
        "sequence": sequence,
        "shape_class": row["shape_class"],
        "source_lattice": row["source_lattice"],
        "triple_subgroup": row["triple_subgroup"],
        "triple_subgroup_mod3_kernel": row["triple_subgroup_mod3_kernel"],
        "unique_line_classes": len(lines),
        "target_variables": len(pool),
        "pair_forks": len(pairs),
        "separation_rounds": rounds,
        "discovered_forcing_clauses": len(discovered),
        "status": status,
        "unsat_core": core,
        "model_targets": model_targets,
        "model_target_sizes": None
        if model_targets is None
        else dict(sorted(Counter(mask.bit_count() for mask in model_targets).items())),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--screen", type=Path, default=DEFAULT_SCREEN)
    parser.add_argument("--v2", type=Path, default=DEFAULT_V2)
    parser.add_argument("--v2-audit", type=Path, default=DEFAULT_V2_AUDIT)
    parser.add_argument("--depth5", type=Path, default=DEFAULT_DEPTH5)
    parser.add_argument("--depth5-audit", type=Path, default=DEFAULT_DEPTH5_AUDIT)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    if (
        args.output.exists()
        or not 1 <= args.workers <= 16
        or (args.limit is not None and args.limit < 1)
    ):
        parser.error("a new output, 1..16 workers, and a positive limit are required")

    screen_path = args.screen.resolve(strict=True)
    screen, screen_sha = read_record(screen_path)
    if (
        screen.get("schema") != "connectplay-triple-tile-defense-screen-v1"
        or screen.get("status_counts", {}).get("pair_skeleton_sat") != 470
        or not screen.get("all_transversals_verified")
        or not screen.get("all_rooted_line_counts_verified")
    ):
        raise ValueError("triple-tile screen scope differs")
    bundles = []
    source, v2_types = load_type_bundle(
        args.v2.resolve(strict=True),
        args.v2_audit.resolve(strict=True),
        "forcing_types_file",
    )
    bundles.append(source)
    source, depth5_types = load_type_bundle(
        args.depth5.resolve(strict=True),
        args.depth5_audit.resolve(strict=True),
        "types_file",
    )
    bundles.append(source)
    types = v2_types + depth5_types
    if (
        Counter(row["target_count"] for row in types) != {3: 2, 4: 3, 5: 10}
        or len({canonical_incidence(tuple(row["abstract_targets"])) for row in types})
        != 15
    ):
        raise ValueError("combined short-forcing type scope differs")
    for row in types:
        nodes = verify_forcing_tree(
            36,
            tuple(row["abstract_targets"]),
            row["maker_moves"],
            row["forcing_tree"],
        )
        if nodes != row["forcing_tree_nodes"]:
            raise ValueError("forcing tree does not transport unchanged to 36 cells")
    compact_types = [
        {
            "type_id": row["type_id"],
            "target_count": row["target_count"],
            "abstract_targets": row["abstract_targets"],
        }
        for row in types
    ]
    rows = [
        row
        for row in screen["rows"]
        if row["skeleton"]["status"] == "pair_skeleton_sat"
    ]
    if len(rows) != 470:
        raise ValueError("triple structural survivor count differs")
    if args.limit is not None:
        rows = rows[: args.limit]
    tasks = [
        (index, row, compact_types) for index, row in enumerate(rows, 1)
    ]
    completed = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, result in enumerate(
            executor.map(solve_case, tasks, chunksize=1), 1
        ):
            completed.append(result)
            if index % 10 == 0:
                print(
                    json.dumps(
                        {
                            "completed": index,
                            "status": dict(
                                Counter(row["status"] for row in completed)
                            ),
                        }
                    ),
                    flush=True,
                )
    completed.sort(key=lambda row: row["sequence"])
    report = {
        "schema": "connectplay-triple-structural-forcing-exploration-v1",
        "scope": "all triple-tile pair-skeleton survivors"
        if args.limit is None
        else f"first {args.limit} triple-tile pair-skeleton survivors",
        "screen": str(screen_path.relative_to(ROOT)),
        "screen_sha256": screen_sha,
        "type_bundles": bundles,
        "forcing_type_counts": dict(
            sorted(Counter(row["target_count"] for row in types).items())
        ),
        "board_size": 36,
        "all_trees_reverified_on_board_size": 36,
        "input_cases": len(completed),
        "status_counts": dict(
            sorted(Counter(row["status"] for row in completed).items())
        ),
        "subgroup_status_counts": {
            subgroup: dict(
                sorted(
                    Counter(
                        row["status"]
                        for row in completed
                        if row["triple_subgroup"] == subgroup
                    ).items()
                )
            )
            for subgroup in sorted({row["triple_subgroup"] for row in completed})
        },
        "discovered_forcing_clauses": sum(
            row["discovered_forcing_clauses"] for row in completed
        ),
        "cases": completed,
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "UNSAT is rigorous from a stored finite core. SAT means only "
        "that the 15 transported short-forcing types do not refute the model.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report_sha = write_record(args.output, report)
    print(
        json.dumps(
            {
                "status_counts": report["status_counts"],
                "subgroup_status_counts": report["subgroup_status_counts"],
                "report_sha256": report_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
