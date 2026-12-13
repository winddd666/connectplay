"""Refine paired structural survivors with canonical five-target forcing trees."""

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
from tools.prove_paired_structural_forcing import (
    DEFAULT_TYPE_MANIFESTS,
    digest_value,
    reconstruct_case,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PARENT = (
    ROOT / "certificates/defense-paired-structural-forcing-v2/proofs-v1"
)
DEFAULT_PARENT_AUDIT = (
    ROOT / "certificates/defense-paired-structural-forcing-v2/"
    "independent-audit-v1/audit.json"
)


def load_depth5_types(manifest_paths):
    sources = []
    representatives = {}
    observed = Counter()
    for manifest_path in manifest_paths:
        manifest, manifest_sha = read_record(manifest_path)
        if manifest.get("schema") != "connectplay-paired-tile-defense-probe-manifest-v1":
            raise ValueError("depth5 type source is not a paired probe manifest")
        sources.append({"path": str(manifest_path.relative_to(ROOT)),
                        "sha256": manifest_sha})
        for case in manifest["cases"]:
            result_path = manifest_path.parent / case["result_file"]
            result, result_sha = read_record(result_path, case["result_sha256"])
            for core_index, core in enumerate(result["search"]["cores"]):
                targets = tuple(core["targets"])
                if len(targets) != 5:
                    continue
                signature = canonical_incidence(targets)
                observed[signature] += 1
                key = (core["checked_states"], len(json.dumps(core["attack"])),
                       str(result_path), core_index)
                if signature not in representatives or key < representatives[signature][0]:
                    representatives[signature] = (key, core, {
                        "manifest_path": str(manifest_path.relative_to(ROOT)),
                        "manifest_sha256": manifest_sha,
                        "result_path": str(result_path.relative_to(ROOT)),
                        "result_sha256": result_sha,
                        "core_index": core_index,
                        "targets": list(targets),
                        "checked_states": core["checked_states"],
                        "attack_sha256": digest_value(core["attack"]),
                    })
    if len(representatives) != 10:
        raise ValueError("expected ten canonical five-target source types")
    types = []
    for index, signature in enumerate(sorted(representatives), 1):
        _, core, source = representatives[signature]
        checked = replay_search_certificate(
            24, core["targets"], core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("depth5 representative attack does not replay")
        abstract = targets_from_atoms(signature)
        tree = find_forcing_tree(24, abstract, 5)
        if tree is None:
            raise ValueError("depth5 type has no five-move forcing tree")
        nodes = verify_forcing_tree(24, abstract, 5, tree)
        types.append({
            "type_id": f"forcing-5-{index:02d}",
            "target_count": 5,
            "union_cells": sum(signature),
            "atom_counts": list(signature),
            "abstract_targets": list(abstract),
            "maker_moves": 5,
            "forcing_tree": tree,
            "forcing_tree_nodes": nodes,
            "observed_source_cores": observed[signature],
            "representative_source": source,
        })
    return sources, types


def solve_case(task):
    sequence, case, parent_root_text, type_rows, output_text = task
    parent_root = Path(parent_root_text)
    output = Path(output_text)
    parent, parent_sha = read_record(
        parent_root / case["proof_file"], case["proof_file_sha256"]
    )
    if (parent.get("schema") != "connectplay-paired-structural-forcing-proof-v2"
            or parent["status"] != "forcing_sat"
            or parent_sha != case["proof_file_sha256"]):
        raise ValueError("depth5 parent case is not a verified forcing survivor")
    _, lines, pool = reconstruct_case(parent["source_row"], parent["screen_schema"])
    variables = {mask: z3.Bool(f"x_{mask}") for mask in pool}

    compact = []
    by_type = Counter()
    for type_index, type_row in enumerate(type_rows):
        rows = enumerate_embeddings(pool, tuple(type_row["abstract_targets"]))
        for row in rows:
            compact.append([type_index, row["edge_masks"]])
        by_type[type_row["type_id"]] += len(rows)
    compact.sort(key=lambda row: (row[0], sorted(row[1]), row[1]))

    solver = z3.Solver()
    solver.set(random_seed=0, unsat_core=True)
    for index, line in enumerate(lines):
        solver.assert_and_track(
            z3.Or([variables[mask] for mask in line]), z3.Bool(f"L{index}")
        )
    for index, pair in enumerate(parent["pair_forks"]):
        solver.assert_and_track(
            z3.Or([z3.Not(variables[mask]) for mask in pair]), z3.Bool(f"P{index}")
        )
    for index, embedding in enumerate(parent["forcing_embeddings"]):
        solver.assert_and_track(
            z3.Or([z3.Not(variables[mask]) for mask in embedding["targets"]]),
            z3.Bool(f"Q{index}"),
        )

    activated = set()
    rounds = 0
    selected = None
    while True:
        verdict = solver.check()
        if verdict == z3.unsat:
            status = "depth5_unsat"
            core = sorted(str(label) for label in solver.unsat_core())
            break
        if verdict != z3.sat:
            raise ValueError(f"depth5 solver returned {verdict}")
        rounds += 1
        model = solver.model()
        selected_set = {
            mask for mask in pool
            if z3.is_true(model.eval(variables[mask], model_completion=True))
        }
        violated = []
        for index, (_, edge_masks) in enumerate(compact):
            if index not in activated and set(edge_masks) <= selected_set:
                violated.append(index)
        if not violated:
            status = "depth5_sat"
            core = None
            selected = sorted(selected_set)
            break
        for index in violated:
            solver.assert_and_track(
                z3.Or([z3.Not(variables[mask]) for mask in compact[index][1]]),
                z3.Bool(f"F{index}"),
            )
            activated.add(index)

    proof = {
        "schema": "connectplay-paired-structural-forcing-depth5-proof-v1",
        "parent_proof_file": case["proof_file"],
        "parent_proof_file_sha256": parent_sha,
        "shape_class": case["shape_class"],
        "source_lattice": case["source_lattice"],
        "pairing": case["pairing"],
        "target_variables": len(pool),
        "unique_line_classes": len(lines),
        "depth5_embeddings": compact,
        "depth5_embeddings_by_type": dict(sorted(by_type.items())),
        "activated_depth5_clauses": len(activated),
        "separation_rounds": rounds,
        "status": status,
        "unsat_core": core,
        "model_targets": selected,
        "compact_embedding_semantics": "[type index, masks in abstract edge order]; "
                                       "the cell permutation is reconstructed from atoms",
    }
    name = f"depth5-{sequence:03d}-{case['name']}"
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
        "depth5_embeddings": len(compact),
        "depth5_embeddings_by_type": dict(sorted(by_type.items())),
        "activated_depth5_clauses": len(activated),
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
    if (parent.get("schema")
            != "connectplay-paired-structural-forcing-manifest-v2"
            or parent.get("status_counts")
            != {"forcing_sat": 145, "forcing_unsat": 179}
            or parent_audit.get("verified") is not True
            or parent_audit.get("proof_manifest_sha256") != parent_sha):
        raise ValueError("depth5 parent proof/audit identity differs")
    type_paths = tuple(path.resolve(strict=True)
                       for path in (args.type_manifest or DEFAULT_TYPE_MANIFESTS))
    sources, types = load_depth5_types(type_paths)
    args.output.mkdir(parents=True)
    types_sha = write_record(args.output / "forcing-types-depth5.json", {
        "schema": "connectplay-short-forcing-depth5-types-v1",
        "board_size": 24,
        "source_manifests": sources,
        "types": types,
    })
    survivors = [case for case in parent["cases"] if case["status"] == "forcing_sat"]
    if len(survivors) != 145:
        raise ValueError("depth5 parent survivor count differs")
    tasks = [
        (index, case, str(parent_root), types, str(args.output))
        for index, case in enumerate(survivors, 1)
    ]
    completed = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, row in enumerate(executor.map(solve_case, tasks, chunksize=1), 1):
            completed.append(row)
            if index % 10 == 0:
                print(json.dumps({"completed": index, "status": dict(Counter(
                    item["status"] for item in completed
                ))}), flush=True)
    completed.sort(key=lambda row: row["name"])
    by_screen = {}
    for schema in sorted({row["screen_schema"] for row in completed}):
        by_screen[schema] = dict(sorted(Counter(
            row["status"] for row in completed if row["screen_schema"] == schema
        ).items()))
    manifest = {
        "schema": "connectplay-paired-structural-forcing-depth5-manifest-v1",
        "scope": "the 145 short-forcing-v2 survivors only",
        "parent_manifest": str((parent_root / "manifest.json").relative_to(ROOT)),
        "parent_manifest_sha256": parent_sha,
        "parent_audit": str(parent_audit_path.relative_to(ROOT)),
        "parent_audit_sha256": parent_audit_sha,
        "types_file": "forcing-types-depth5.json",
        "types_file_sha256": types_sha,
        "input_cases": len(completed),
        "status_counts": dict(sorted(Counter(
            row["status"] for row in completed
        ).items())),
        "screen_status_counts": by_screen,
        "depth5_embeddings": sum(row["depth5_embeddings"] for row in completed),
        "cases": completed,
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "UNSAT is a strict uniform paired-tile exclusion; SAT remains "
                    "a necessary-condition survivor.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({
        "status_counts": manifest["status_counts"],
        "screen_status_counts": by_screen,
        "depth5_embeddings": manifest["depth5_embeddings"],
        "manifest_sha256": manifest_sha,
    }), flush=True)


if __name__ == "__main__":
    main()
