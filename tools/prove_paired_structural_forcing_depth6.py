"""Refine paired structural survivors with all known six-target types."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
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
from tools.prove_paired_structural_forcing import digest_value, reconstruct_case

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PARENT = (
    ROOT / "certificates/defense-paired-structural-forcing-depth5-v1/proofs-v1"
)
DEFAULT_PARENT_AUDIT = (
    ROOT / "certificates/defense-paired-structural-forcing-depth5-v1/"
    "independent-audit-v1/audit.json"
)
DEFAULT_TYPE_MANIFESTS = (
    ROOT / "certificates/defense-paired-tile-defense-v1/"
    "exact-probes-v2/manifest.json",
    ROOT / "certificates/defense-paired-tile-defense-v1/"
    "exact-probes-ranks13-40-v1/manifest.json",
    ROOT / "certificates/defense-paired-tile-diagonal-v1/"
    "exact-probes-top12-v1/manifest.json",
    ROOT / "certificates/defense-paired-tile-diagonal-v1/"
    "exact-probe-novel-rank25-v1/manifest.json",
    ROOT / "certificates/defense-triple-tile-defense-v1/"
    "exploratory-probes-v3/manifest.json",
    ROOT / "certificates/defense-triple-tile-defense-v1/"
    "exploratory-probes-ranks13-40-v1/manifest.json",
)
MANIFEST_SCHEMAS = {
    "connectplay-paired-tile-defense-probe-manifest-v1": (
        "connectplay-paired-tile-defense-probe-v1",
        24,
    ),
    "connectplay-paired-tile-diagonal-probe-manifest-v1": (
        "connectplay-paired-tile-diagonal-probe-v1",
        24,
    ),
    "connectplay-triple-tile-defense-probe-manifest-v1": (
        "connectplay-triple-tile-defense-probe-v1",
        36,
    ),
}


def load_depth6_types(manifest_paths):
    sources = []
    representatives = {}
    observed = Counter()
    for manifest_path in manifest_paths:
        manifest, manifest_sha = read_record(manifest_path)
        identity = MANIFEST_SCHEMAS.get(manifest.get("schema"))
        if identity is None:
            raise ValueError("unsupported six-target source manifest")
        result_schema, board_size = identity
        sources.append(
            {
                "path": str(manifest_path.relative_to(ROOT)),
                "sha256": manifest_sha,
                "schema": manifest["schema"],
                "result_schema": result_schema,
                "board_size": board_size,
            }
        )
        for case in manifest["cases"]:
            result_path = manifest_path.parent / case["result_file"]
            result, result_sha = read_record(result_path, case["result_sha256"])
            if result.get("schema") != result_schema:
                raise ValueError("six-target source result identity differs")
            for core_index, core in enumerate(result["search"]["cores"]):
                targets = tuple(core["targets"])
                if len(targets) != 6:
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
                    representatives[signature] = (
                        key,
                        core,
                        {
                            "manifest_path": str(manifest_path.relative_to(ROOT)),
                            "manifest_sha256": manifest_sha,
                            "result_path": str(result_path.relative_to(ROOT)),
                            "result_sha256": result_sha,
                            "result_schema": result_schema,
                            "board_size": board_size,
                            "core_index": core_index,
                            "targets": list(targets),
                            "checked_states": core["checked_states"],
                            "attack_sha256": digest_value(core["attack"]),
                        },
                    )
    if len(representatives) != 17 or sum(observed.values()) != 60:
        raise ValueError("expected sixty six-target cores in seventeen types")
    types = []
    for index, signature in enumerate(sorted(representatives), 1):
        _, core, source = representatives[signature]
        checked = replay_search_certificate(
            source["board_size"], core["targets"], core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("six-target representative attack does not replay")
        abstract = targets_from_atoms(signature)
        tree = None
        maker_moves = None
        for depth in range(1, 7):
            tree = find_forcing_tree(24, abstract, depth)
            if tree is not None:
                maker_moves = depth
                break
        if tree is None or maker_moves is None:
            raise ValueError("six-target type lacks a six-move forcing tree")
        nodes24 = verify_forcing_tree(24, abstract, maker_moves, tree)
        nodes36 = verify_forcing_tree(36, abstract, maker_moves, tree)
        if nodes24 != nodes36:
            raise ValueError("six-target tree does not transport unchanged")
        types.append(
            {
                "type_id": f"forcing-6-{index:02d}",
                "target_count": 6,
                "union_cells": sum(signature),
                "atom_counts": list(signature),
                "abstract_targets": list(abstract),
                "maker_moves": maker_moves,
                "forcing_tree": tree,
                "forcing_tree_nodes": nodes24,
                "verified_board_sizes": [24, 36],
                "observed_source_cores": observed[signature],
                "representative_source": source,
            }
        )
    return sources, types


def solve_case(task):
    sequence, case, parent_root_text, grandparent_root_text, types, output_text = task
    parent_root = Path(parent_root_text)
    grandparent_root = Path(grandparent_root_text)
    output = Path(output_text)
    parent, parent_sha = read_record(
        parent_root / case["proof_file"], case["proof_file_sha256"]
    )
    grandparent, grandparent_sha = read_record(
        grandparent_root / parent["parent_proof_file"],
        parent["parent_proof_file_sha256"],
    )
    if (
        parent.get("schema")
        != "connectplay-paired-structural-forcing-depth5-proof-v1"
        or parent["status"] != "depth5_sat"
        or parent_sha != case["proof_file_sha256"]
        or grandparent.get("schema")
        != "connectplay-paired-structural-forcing-proof-v2"
        or grandparent_sha != parent["parent_proof_file_sha256"]
        or grandparent["status"] != "forcing_sat"
    ):
        raise ValueError("six-target parent chain differs")
    _, lines, pool = reconstruct_case(
        grandparent["source_row"], grandparent["screen_schema"]
    )
    variables = {mask: z3.Bool(f"x_{mask}") for mask in pool}
    solver = z3.Solver()
    solver.set(random_seed=0, unsat_core=True)
    for index, line in enumerate(lines):
        solver.assert_and_track(
            z3.Or([variables[mask] for mask in line]), z3.Bool(f"L{index}")
        )
    for index, pair in enumerate(grandparent["pair_forks"]):
        solver.assert_and_track(
            z3.Or([z3.Not(variables[mask]) for mask in pair]), z3.Bool(f"P{index}")
        )
    for index, embedding in enumerate(grandparent["forcing_embeddings"]):
        solver.assert_and_track(
            z3.Or(
                [z3.Not(variables[mask]) for mask in embedding["targets"]]
            ),
            z3.Bool(f"Q{index}"),
        )
    for index, (_, edge_masks) in enumerate(parent["depth5_embeddings"]):
        solver.assert_and_track(
            z3.Or([z3.Not(variables[mask]) for mask in edge_masks]),
            z3.Bool(f"D{index}"),
        )

    discovered = []
    discovered_keys = set()
    rounds = 0
    model_targets = None
    while True:
        verdict = solver.check()
        if verdict == z3.unsat:
            status = "depth6_unsat"
            core = sorted(str(label) for label in solver.unsat_core())
            break
        if verdict != z3.sat:
            raise ValueError(f"six-target solver returned {verdict}")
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
            status = "depth6_sat"
            core = None
            model_targets = list(selected)
            break
        new_rows.sort()
        for type_index, family in new_rows:
            label = f"S{len(discovered)}"
            discovered.append([type_index, list(family)])
            solver.assert_and_track(
                z3.Or([z3.Not(variables[mask]) for mask in family]),
                z3.Bool(label),
            )

    by_type = Counter(types[type_index]["type_id"] for type_index, _ in discovered)
    proof = {
        "schema": "connectplay-paired-structural-forcing-depth6-proof-v1",
        "parent_proof_file": case["proof_file"],
        "parent_proof_file_sha256": parent_sha,
        "shape_class": case["shape_class"],
        "source_lattice": case["source_lattice"],
        "pairing": case["pairing"],
        "target_variables": len(pool),
        "unique_line_classes": len(lines),
        "depth6_clauses": discovered,
        "depth6_clauses_by_type": dict(sorted(by_type.items())),
        "separation_rounds": rounds,
        "status": status,
        "unsat_core": core,
        "model_targets": model_targets,
        "compact_clause_semantics": "[type index, sorted target masks]",
    }
    name = f"depth6-{sequence:03d}-{case['name']}"
    path = output / f"{name}.json.gz"
    proof_sha = write_record(path, proof)
    return {
        "name": name,
        "parent_name": case["name"],
        "screen_schema": case["screen_schema"],
        "shape_class": case["shape_class"],
        "source_lattice": case["source_lattice"],
        "pairing": case["pairing"],
        "status": status,
        "depth6_clauses": len(discovered),
        "depth6_clauses_by_type": dict(sorted(by_type.items())),
        "separation_rounds": rounds,
        "unsat_core_clauses": None if core is None else len(core),
        "proof_file": path.name,
        "proof_file_sha256": proof_sha,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", type=Path, default=DEFAULT_PARENT)
    parser.add_argument("--parent-audit", type=Path, default=DEFAULT_PARENT_AUDIT)
    parser.add_argument("--type-manifest", type=Path, action="append")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("a new output directory and 1..16 workers are required")
    parent_root = args.parent.resolve(strict=True)
    parent, parent_sha = read_record(parent_root / "manifest.json")
    parent_audit_path = args.parent_audit.resolve(strict=True)
    parent_audit, parent_audit_sha = read_record(parent_audit_path)
    if (
        parent.get("schema")
        != "connectplay-paired-structural-forcing-depth5-manifest-v1"
        or parent.get("status_counts")
        != {"depth5_sat": 98, "depth5_unsat": 47}
        or parent_audit.get("verified") is not True
        or parent_audit.get("proof_manifest_sha256") != parent_sha
    ):
        raise ValueError("six-target parent proof/audit identity differs")
    grandparent_path = ROOT / parent["parent_manifest"]
    _grandparent, grandparent_sha = read_record(
        grandparent_path, parent["parent_manifest_sha256"]
    )
    if grandparent_sha != parent["parent_manifest_sha256"]:
        raise ValueError("six-target grandparent manifest binding differs")
    type_paths = tuple(
        path.resolve(strict=True)
        for path in (args.type_manifest or DEFAULT_TYPE_MANIFESTS)
    )
    sources, types = load_depth6_types(type_paths)
    args.output.mkdir(parents=True)
    types_sha = write_record(
        args.output / "forcing-types-depth6.json",
        {
            "schema": "connectplay-short-forcing-depth6-types-v1",
            "board_sizes": [24, 36],
            "source_manifests": sources,
            "types": types,
        },
    )
    survivors = [case for case in parent["cases"] if case["status"] == "depth5_sat"]
    if len(survivors) != 98:
        raise ValueError("six-target parent survivor count differs")
    tasks = [
        (
            index,
            case,
            str(parent_root),
            str(grandparent_path.parent),
            types,
            str(args.output),
        )
        for index, case in enumerate(survivors, 1)
    ]
    completed = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, row in enumerate(
            executor.map(solve_case, tasks, chunksize=1), 1
        ):
            completed.append(row)
            if index % 10 == 0:
                print(
                    json.dumps(
                        {
                            "completed": index,
                            "status": dict(
                                Counter(item["status"] for item in completed)
                            ),
                        }
                    ),
                    flush=True,
                )
    completed.sort(key=lambda row: row["name"])
    by_screen = {
        schema: dict(
            sorted(
                Counter(
                    row["status"]
                    for row in completed
                    if row["screen_schema"] == schema
                ).items()
            )
        )
        for schema in sorted({row["screen_schema"] for row in completed})
    }
    manifest = {
        "schema": "connectplay-paired-structural-forcing-depth6-manifest-v1",
        "scope": "the 98 five-target structural survivors only",
        "parent_manifest": str((parent_root / "manifest.json").relative_to(ROOT)),
        "parent_manifest_sha256": parent_sha,
        "parent_audit": str(parent_audit_path.relative_to(ROOT)),
        "parent_audit_sha256": parent_audit_sha,
        "types_file": "forcing-types-depth6.json",
        "types_file_sha256": types_sha,
        "input_cases": len(completed),
        "status_counts": dict(
            sorted(Counter(row["status"] for row in completed).items())
        ),
        "screen_status_counts": by_screen,
        "depth6_clauses": sum(row["depth6_clauses"] for row in completed),
        "cases": completed,
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "UNSAT is a strict uniform paired-tile exclusion; SAT remains "
        "a necessary-condition survivor.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "status_counts": manifest["status_counts"],
                "screen_status_counts": by_screen,
                "depth6_clauses": manifest["depth6_clauses"],
                "manifest_sha256": manifest_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
