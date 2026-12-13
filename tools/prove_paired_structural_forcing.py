"""Prove paired-tile coverage obstructions using short abstract forcing trees."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path

import z3

from connectplay.block_search import replay_search_certificate
from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import (
    canonical_incidence,
    enumerate_embeddings,
    find_forcing_tree,
    targets_from_atoms,
    verify_forcing_tree,
)
from tools.screen_paired_tile_defenses import paired_tiling
from tools.screen_paired_tile_diagonal_coset import diagonal_paired_tiling

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCREENS = (
    ROOT / "certificates/defense-paired-tile-defense-v1/"
    "exploratory-screen-v1/screen.json",
    ROOT / "certificates/defense-paired-tile-diagonal-v1/"
    "exploratory-screen-v1/screen.json",
)
DEFAULT_TYPE_MANIFESTS = (
    ROOT / "certificates/defense-paired-tile-defense-v1/"
    "exact-probes-v2/manifest.json",
    ROOT / "certificates/defense-paired-tile-defense-v1/"
    "exact-probes-ranks13-40-v1/manifest.json",
)


def digest_value(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def load_forcing_types(manifest_paths):
    """Mine canonical 3/4-target types; prove each by a fresh forcing tree."""
    sources = []
    representatives = {}
    observed = Counter()
    for manifest_path in manifest_paths:
        manifest, manifest_sha = read_record(manifest_path)
        if manifest.get("schema") != "connectplay-paired-tile-defense-probe-manifest-v1":
            raise ValueError("forcing-type source is not an axis paired probe manifest")
        sources.append({
            "path": str(manifest_path.relative_to(ROOT)), "sha256": manifest_sha,
        })
        for case in manifest["cases"]:
            result_path = manifest_path.parent / case["result_file"]
            result, result_sha = read_record(result_path, case["result_sha256"])
            if (result.get("schema") != "connectplay-paired-tile-defense-probe-v1"
                    or result["shape_class"] != case["shape_class"]):
                raise ValueError("forcing-type probe source identity differs")
            for core_index, core in enumerate(result["search"]["cores"]):
                targets = tuple(core["targets"])
                if len(targets) not in (3, 4):
                    continue
                signature = canonical_incidence(targets)
                observed[signature] += 1
                key = (
                    core["checked_states"],
                    len(json.dumps(core["attack"], sort_keys=True)),
                    str(result_path),
                    core_index,
                )
                if signature not in representatives or key < representatives[signature][0]:
                    representatives[signature] = (key, {
                        "manifest_path": str(manifest_path.relative_to(ROOT)),
                        "manifest_sha256": manifest_sha,
                        "result_path": str(result_path.relative_to(ROOT)),
                        "result_sha256": result_sha,
                        "core_index": core_index,
                        "targets": list(targets),
                        "checked_states": core["checked_states"],
                        "attack_sha256": digest_value(core["attack"]),
                    }, core)
    if Counter(len(signature) for signature in representatives) != {7: 2, 15: 3}:
        raise ValueError("expected two 3-target and three 4-target forcing types")
    types = []
    ordered_signatures = sorted(
        representatives, key=lambda signature: (len(signature), signature)
    )
    for type_index, signature in enumerate(ordered_signatures, 1):
        _, source, core = representatives[signature]
        checked = replay_search_certificate(
            24, core["targets"], core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("source attack certificate does not replay")
        abstract = targets_from_atoms(signature)
        maker_moves = len(abstract)
        tree = find_forcing_tree(24, abstract, maker_moves)
        if tree is None:
            raise ValueError("mined type lacks the claimed short forcing tree")
        tree_nodes = verify_forcing_tree(24, abstract, maker_moves, tree)
        types.append({
            "type_id": f"forcing-{len(abstract)}-{type_index:02d}",
            "target_count": len(abstract),
            "union_cells": sum(signature),
            "atom_counts": list(signature),
            "abstract_targets": list(abstract),
            "maker_moves": maker_moves,
            "forcing_tree": tree,
            "forcing_tree_nodes": tree_nodes,
            "observed_source_cores": observed[signature],
            "representative_source": source,
        })
    return sources, types


def reconstruct_case(row, screen_schema):
    cells = tuple(map(tuple, row["source_cells"]))
    lattice = tuple(row["source_lattice"])
    if screen_schema == "connectplay-paired-tile-defense-screen-v1":
        tiling, shift = paired_tiling(cells, lattice, row["pair_axis"])
        case_id = f"axis-{row['pair_axis']}"
        expected_shift = row["pair_shift"]
    elif screen_schema == "connectplay-paired-tile-diagonal-screen-v1":
        if row.get("pair_subgroup") != "m+n-even":
            raise ValueError("unexpected diagonal paired subgroup")
        tiling, shift = diagonal_paired_tiling(cells, lattice)
        case_id = "m+n-even"
        expected_shift = row["pair_shift_physical"]
    else:
        raise ValueError("unsupported paired screen schema")
    if (
        list(shift) != expected_shift
        or [list(point) for point in tiling.cells] != row["paired_cells"]
        or list(tiling.lattice) != row["paired_lattice"]
    ):
        raise ValueError("paired row geometry differs on reconstruction")
    raw_lines = tiling.intersection_classes(7)
    lines = tuple(sorted(set(
        tuple(mask for kind, mask in line if kind == 0)
        for line in raw_lines
    )))
    if (not lines or any(not line for line in lines)
            or any(kind != 0 for line in raw_lines for kind, _ in line)):
        raise ValueError("paired forcing screen requires one kind and no singleton line")
    pool = tuple(sorted({mask for line in lines for mask in line}))
    return case_id, lines, pool


def solve_case(task):
    sequence, row, screen_schema, screen_sha, type_rows, output_text = task
    output = Path(output_text)
    case_id, lines, pool = reconstruct_case(row, screen_schema)
    variables = {mask: z3.Bool(f"x_{mask}") for mask in pool}
    pair_forks = [
        [left, right]
        for left, right in combinations(
            (mask for mask in pool if mask.bit_count() == 2), 2
        )
        if left & right
    ]
    embeddings = []
    by_type = Counter()
    for type_row in type_rows:
        for embedding in enumerate_embeddings(
            pool, tuple(type_row["abstract_targets"])
        ):
            embeddings.append({"type_id": type_row["type_id"], **embedding})
            by_type[type_row["type_id"]] += 1
    embeddings.sort(key=lambda item: (item["type_id"], item["targets"],
                                      item["edge_masks"]))

    solver = z3.Solver()
    solver.set(random_seed=0, unsat_core=True)
    formulas = {}
    for index, line in enumerate(lines):
        formulas[f"L{index}"] = z3.Or([variables[mask] for mask in line])
    for index, pair in enumerate(pair_forks):
        formulas[f"P{index}"] = z3.Or([z3.Not(variables[mask]) for mask in pair])
    for label, formula in formulas.items():
        solver.assert_and_track(formula, z3.Bool(label))

    activated = set()
    rounds = 0
    selected = None
    while True:
        verdict = solver.check()
        if verdict == z3.unsat:
            status = "forcing_unsat"
            core = sorted(str(label) for label in solver.unsat_core())
            selected = None
            break
        if verdict != z3.sat:
            raise ValueError(f"forcing screen solver returned {verdict}")
        rounds += 1
        model = solver.model()
        selected_set = {
            mask for mask in pool
            if z3.is_true(model.eval(variables[mask], model_completion=True))
        }
        violated = [
            index for index, embedding in enumerate(embeddings)
            if index not in activated and set(embedding["targets"]) <= selected_set
        ]
        if not violated:
            status = "forcing_sat"
            core = None
            selected = sorted(selected_set)
            break
        for index in violated:
            label = f"F{index}"
            formula = z3.Or([
                z3.Not(variables[mask]) for mask in embeddings[index]["targets"]
            ])
            solver.assert_and_track(formula, z3.Bool(label))
            activated.add(index)

    proof = {
        "schema": "connectplay-paired-structural-forcing-proof-v2",
        "screen_schema": screen_schema,
        "screen_sha256": screen_sha,
        "shape_class": row["shape_class"],
        "source_cells": row["source_cells"],
        "source_lattice": row["source_lattice"],
        "pairing": case_id,
        "source_row": row,
        "unique_line_classes": len(lines),
        "target_variables": len(pool),
        "pair_forks": pair_forks,
        "forcing_embeddings": embeddings,
        "forcing_embeddings_by_type": dict(sorted(by_type.items())),
        "activated_forcing_clauses": len(activated),
        "separation_rounds": rounds,
        "status": status,
        "unsat_core": core,
        "model_targets": selected,
        "boundary": "Every forcing clause is a relabelled bounded Maker win. "
                    "SAT remains only a structural-screen survivor.",
    }
    name = (
        f"case-{sequence:03d}-shape-{row['shape_class']:04d}-"
        f"hnf-{'-'.join(map(str, row['source_lattice']))}-"
        f"{case_id.replace('+', 'p')}"
    )
    proof_path = output / f"{name}.json.gz"
    proof_sha = write_record(proof_path, proof)
    return {
        "name": name,
        "screen_schema": screen_schema,
        "shape_class": row["shape_class"],
        "source_lattice": row["source_lattice"],
        "pairing": case_id,
        "status": status,
        "unique_line_classes": len(lines),
        "target_variables": len(pool),
        "pair_forks": len(pair_forks),
        "forcing_embeddings": len(embeddings),
        "forcing_embeddings_by_type": dict(sorted(by_type.items())),
        "activated_forcing_clauses": len(activated),
        "separation_rounds": rounds,
        "unsat_core_clauses": None if core is None else len(core),
        "proof_file": proof_path.name,
        "proof_file_sha256": proof_sha,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screen", type=Path, action="append")
    parser.add_argument("--type-manifest", type=Path, action="append")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("a new output directory and 1..16 workers are required")
    screen_paths = tuple(
        path.resolve(strict=True) for path in (args.screen or DEFAULT_SCREENS)
    )
    type_paths = tuple(
        path.resolve(strict=True)
        for path in (args.type_manifest or DEFAULT_TYPE_MANIFESTS)
    )
    type_sources, type_rows = load_forcing_types(type_paths)
    args.output.mkdir(parents=True)
    type_sha = write_record(args.output / "forcing-types.json", {
        "schema": "connectplay-short-forcing-types-v1",
        "board_size": 24,
        "source_manifests": type_sources,
        "types": type_rows,
    })

    tasks = []
    screens = []
    sequence = 0
    for screen_path in screen_paths:
        screen, screen_sha = read_record(screen_path)
        schema = screen.get("schema")
        expected = {
            "connectplay-paired-tile-defense-screen-v1": 233,
            "connectplay-paired-tile-diagonal-screen-v1": 91,
        }.get(schema)
        if (expected is None or not screen.get("all_transversals_verified")
                or not screen.get("all_rooted_line_counts_verified")):
            raise ValueError("unsupported or unverified paired screen")
        rows = [row for row in screen["rows"]
                if row["skeleton"]["status"] == "pair_skeleton_sat"]
        if len(rows) != expected:
            raise ValueError("paired SAT-screen count differs")
        screens.append({
            "path": str(screen_path.relative_to(ROOT)),
            "sha256": screen_sha,
            "schema": schema,
            "input_sat_rows": len(rows),
        })
        for row in rows:
            sequence += 1
            tasks.append((sequence, row, schema, screen_sha, type_rows,
                          str(args.output)))

    completed = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, row in enumerate(executor.map(solve_case, tasks, chunksize=1), 1):
            completed.append(row)
            if index % 20 == 0:
                print(json.dumps({"completed": index, "status": dict(Counter(
                    item["status"] for item in completed
                ))}), flush=True)
    completed.sort(key=lambda row: row["name"])
    by_screen = defaultdict(Counter)
    for row in completed:
        by_screen[row["screen_schema"]][row["status"]] += 1
    manifest = {
        "schema": "connectplay-paired-structural-forcing-manifest-v2",
        "scope": "all skeleton-SAT axis and m+n-even index-two paired tiles",
        "forcing_types_file": "forcing-types.json",
        "forcing_types_sha256": type_sha,
        "screens": screens,
        "input_cases": len(completed),
        "status_counts": dict(sorted(Counter(
            row["status"] for row in completed
        ).items())),
        "screen_status_counts": {
            schema: dict(sorted(counts.items()))
            for schema, counts in sorted(by_screen.items())
        },
        "forcing_embeddings": sum(row["forcing_embeddings"] for row in completed),
        "cases": completed,
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "UNSAT excludes a uniform 24-cell target family for this paired "
                    "translation tile. SAT is inconclusive.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({
        "status_counts": manifest["status_counts"],
        "screen_status_counts": manifest["screen_status_counts"],
        "forcing_embeddings": manifest["forcing_embeddings"],
        "manifest_sha256": manifest_sha,
    }), flush=True)


if __name__ == "__main__":
    main()
