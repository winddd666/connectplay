"""Apply all known seven-target forcing types to paired and triple survivors."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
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
from tools.explore_triple_structural_forcing import reconstruct_case as triple_case
from tools.prove_paired_structural_forcing import digest_value, reconstruct_case
from tools.prove_paired_structural_forcing_depth6 import (
    DEFAULT_TYPE_MANIFESTS,
    MANIFEST_SCHEMAS,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PAIRED = (
    ROOT / "certificates/defense-paired-structural-forcing-depth6-v1/proofs-v2"
)
DEFAULT_PAIRED_AUDIT = (
    ROOT / "certificates/defense-paired-structural-forcing-depth6-v1/"
    "independent-audit-v1/audit.json"
)
DEFAULT_TRIPLE = (
    ROOT / "certificates/defense-triple-structural-forcing-depth6-v1/proofs-v1"
)
DEFAULT_TRIPLE_AUDIT = (
    ROOT / "certificates/defense-triple-structural-forcing-depth6-v1/"
    "independent-audit-v1/audit.json"
)


def load_depth7_types(manifest_paths):
    sources = []
    representatives = {}
    observed = Counter()
    for manifest_path in manifest_paths:
        manifest, manifest_sha = read_record(manifest_path)
        identity = MANIFEST_SCHEMAS.get(manifest.get("schema"))
        if identity is None:
            raise ValueError("unsupported seven-target source manifest")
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
                raise ValueError("seven-target source result identity differs")
            for core_index, core in enumerate(result["search"]["cores"]):
                targets = tuple(core["targets"])
                if len(targets) != 7:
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
    if len(representatives) != 12 or sum(observed.values()) != 29:
        raise ValueError("expected twenty-nine seven-target cores in twelve types")
    types = []
    for index, signature in enumerate(sorted(representatives), 1):
        _, core, source = representatives[signature]
        checked = replay_search_certificate(
            source["board_size"], core["targets"], core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("seven-target representative attack does not replay")
        abstract = targets_from_atoms(signature)
        tree = None
        maker_moves = None
        for depth in range(1, 8):
            tree = find_forcing_tree(24, abstract, depth)
            if tree is not None:
                maker_moves = depth
                break
        if tree is None or maker_moves is None:
            raise ValueError("seven-target type lacks a seven-move forcing tree")
        nodes = {
            board_size: verify_forcing_tree(board_size, abstract, maker_moves, tree)
            for board_size in (24, 36, 48)
        }
        if len(set(nodes.values())) != 1:
            raise ValueError("seven-target tree does not transport unchanged")
        types.append(
            {
                "type_id": f"forcing-7-{index:02d}",
                "target_count": 7,
                "union_cells": sum(signature),
                "atom_counts": list(signature),
                "abstract_targets": list(abstract),
                "maker_moves": maker_moves,
                "forcing_tree": tree,
                "forcing_tree_nodes": nodes[24],
                "verified_board_sizes": [24, 36, 48],
                "observed_source_cores": observed[signature],
                "representative_source": source,
            }
        )
    return sources, types


def read_catalog_bundle(source):
    _manifest, manifest_sha = read_record(
        ROOT / source["manifest"], source["manifest_sha256"]
    )
    audit, audit_sha = read_record(ROOT / source["audit"], source["audit_sha256"])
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
        raise ValueError("seven-target base type bundle differs")
    return catalog["types"]


def solve_paired(task):
    sequence, case, roots, types, output_text = task
    p6_root, p5_root, v2_root = map(Path, roots)
    output = Path(output_text)
    p6, p6_sha = read_record(p6_root / case["proof_file"], case["proof_file_sha256"])
    p5, p5_sha = read_record(
        p5_root / p6["parent_proof_file"], p6["parent_proof_file_sha256"]
    )
    v2, v2_sha = read_record(
        v2_root / p5["parent_proof_file"], p5["parent_proof_file_sha256"]
    )
    if (
        p6.get("schema")
        != "connectplay-paired-structural-forcing-depth6-proof-v1"
        or p6["status"] != "depth6_sat"
        or p6_sha != case["proof_file_sha256"]
        or p5_sha != p6["parent_proof_file_sha256"]
        or p5["status"] != "depth5_sat"
        or v2_sha != p5["parent_proof_file_sha256"]
        or v2["status"] != "forcing_sat"
    ):
        raise ValueError("seven-target paired parent chain differs")
    _, lines, pool = reconstruct_case(v2["source_row"], v2["screen_schema"])
    variables = {mask: z3.Bool(f"x_{mask}") for mask in pool}
    solver = z3.Solver()
    solver.set(random_seed=0, unsat_core=True)
    for index, line in enumerate(lines):
        solver.assert_and_track(
            z3.Or([variables[mask] for mask in line]), z3.Bool(f"L{index}")
        )
    for index, pair in enumerate(v2["pair_forks"]):
        solver.assert_and_track(
            z3.Or([z3.Not(variables[mask]) for mask in pair]), z3.Bool(f"P{index}")
        )
    for index, embedding in enumerate(v2["forcing_embeddings"]):
        solver.assert_and_track(
            z3.Or([z3.Not(variables[mask]) for mask in embedding["targets"]]),
            z3.Bool(f"Q{index}"),
        )
    for index, (_, edge_masks) in enumerate(p5["depth5_embeddings"]):
        solver.assert_and_track(
            z3.Or([z3.Not(variables[mask]) for mask in edge_masks]),
            z3.Bool(f"D{index}"),
        )
    for index, (_, target_masks) in enumerate(p6["depth6_clauses"]):
        solver.assert_and_track(
            z3.Or([z3.Not(variables[mask]) for mask in target_masks]),
            z3.Bool(f"S{index}"),
        )

    discovered = []
    seen = set()
    rounds = 0
    model_targets = None
    while True:
        verdict = solver.check()
        if verdict == z3.unsat:
            status = "depth7_unsat"
            core = sorted(str(label) for label in solver.unsat_core())
            break
        if verdict != z3.sat:
            raise ValueError(f"paired seven-target solver returned {verdict}")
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
                key = type_index, tuple(embedding["targets"])
                if key not in seen:
                    seen.add(key)
                    new_rows.append(key)
        if not new_rows:
            status = "depth7_sat"
            core = None
            model_targets = list(selected)
            break
        new_rows.sort()
        for type_index, family in new_rows:
            label = f"T{len(discovered)}"
            discovered.append([type_index, list(family)])
            solver.assert_and_track(
                z3.Or([z3.Not(variables[mask]) for mask in family]),
                z3.Bool(label),
            )
    return write_case(
        sequence,
        "paired",
        case,
        types,
        discovered,
        rounds,
        status,
        core,
        model_targets,
        output,
        p6_sha,
    )


def solve_triple(task):
    sequence, case, parent_root_text, source_row, base_types, types, output_text = task
    parent_root = Path(parent_root_text)
    output = Path(output_text)
    parent, parent_sha = read_record(
        parent_root / case["proof_file"], case["proof_file_sha256"]
    )
    if (
        parent.get("schema")
        != "connectplay-triple-structural-forcing-depth6-proof-v1"
        or parent["status"] != "depth6_sat"
        or parent_sha != case["proof_file_sha256"]
    ):
        raise ValueError("seven-target triple parent proof differs")
    lines, pool = triple_case(source_row)
    pairs = tuple(
        (left, right)
        for left, right in combinations(
            (mask for mask in pool if mask.bit_count() == 2), 2
        )
        if left & right
    )
    combined_types = base_types + types
    variables = {mask: z3.Bool(f"x_{mask}") for mask in pool}
    solver = z3.Solver()
    solver.set(random_seed=0, unsat_core=True)
    for index, line in enumerate(lines):
        solver.assert_and_track(
            z3.Or([variables[mask] for mask in line]), z3.Bool(f"L{index}")
        )
    for index, pair in enumerate(pairs):
        solver.assert_and_track(
            z3.Or([z3.Not(variables[mask]) for mask in pair]), z3.Bool(f"P{index}")
        )
    seen = set()
    for index, (type_index, target_masks) in enumerate(parent["forcing_clauses"]):
        seen.add((type_index, tuple(target_masks)))
        solver.assert_and_track(
            z3.Or([z3.Not(variables[mask]) for mask in target_masks]),
            z3.Bool(f"B{index}"),
        )

    discovered = []
    rounds = 0
    model_targets = None
    while True:
        verdict = solver.check()
        if verdict == z3.unsat:
            status = "depth7_unsat"
            core = sorted(str(label) for label in solver.unsat_core())
            break
        if verdict != z3.sat:
            raise ValueError(f"triple seven-target solver returned {verdict}")
        rounds += 1
        model = solver.model()
        selected = tuple(
            mask
            for mask in pool
            if z3.is_true(model.eval(variables[mask], model_completion=True))
        )
        new_rows = []
        for type_index, type_row in enumerate(combined_types):
            for embedding in enumerate_embeddings(
                selected, tuple(type_row["abstract_targets"])
            ):
                key = type_index, tuple(embedding["targets"])
                if key not in seen:
                    seen.add(key)
                    new_rows.append(key)
        if not new_rows:
            status = "depth7_sat"
            core = None
            model_targets = list(selected)
            break
        new_rows.sort()
        for type_index, family in new_rows:
            label = f"T{len(discovered)}"
            discovered.append([type_index, list(family)])
            solver.assert_and_track(
                z3.Or([z3.Not(variables[mask]) for mask in family]),
                z3.Bool(label),
            )
    return write_case(
        sequence,
        "triple",
        case,
        combined_types,
        discovered,
        rounds,
        status,
        core,
        model_targets,
        output,
        parent_sha,
    )


def write_case(
    sequence,
    domain,
    parent_case,
    clause_types,
    discovered,
    rounds,
    status,
    core,
    model_targets,
    output,
    parent_sha,
):
    by_type = Counter(clause_types[index]["type_id"] for index, _ in discovered)
    proof = {
        "schema": "connectplay-structural-forcing-depth7-proof-v1",
        "domain": domain,
        "parent_name": parent_case["name"],
        "parent_proof_file": parent_case["proof_file"],
        "parent_proof_file_sha256": parent_sha,
        "shape_class": parent_case["shape_class"],
        "source_lattice": parent_case["source_lattice"],
        "depth7_clauses": discovered,
        "depth7_clauses_by_type": dict(sorted(by_type.items())),
        "separation_rounds": rounds,
        "status": status,
        "unsat_core": core,
        "model_targets": model_targets,
        "compact_clause_semantics": "[domain type index, sorted target masks]",
    }
    if domain == "paired":
        proof["pairing"] = parent_case["pairing"]
    else:
        proof["parent_sequence"] = parent_case["parent_sequence"]
        proof["triple_subgroup"] = parent_case["triple_subgroup"]
        proof["triple_subgroup_mod3_kernel"] = parent_case[
            "triple_subgroup_mod3_kernel"
        ]
    name = f"depth7-{sequence:03d}-{domain}-{parent_case['name']}"
    path = output / f"{name}.json.gz"
    proof_sha = write_record(path, proof)
    result = {
        "name": name,
        "domain": domain,
        "parent_name": parent_case["name"],
        "shape_class": parent_case["shape_class"],
        "source_lattice": parent_case["source_lattice"],
        "status": status,
        "depth7_clauses": len(discovered),
        "depth7_clauses_by_type": dict(sorted(by_type.items())),
        "separation_rounds": rounds,
        "unsat_core_clauses": None if core is None else len(core),
        "proof_file": path.name,
        "proof_file_sha256": proof_sha,
    }
    if domain == "paired":
        result["screen_schema"] = parent_case["screen_schema"]
        result["pairing"] = parent_case["pairing"]
    else:
        result["parent_sequence"] = parent_case["parent_sequence"]
        result["triple_subgroup"] = parent_case["triple_subgroup"]
        result["triple_subgroup_mod3_kernel"] = parent_case[
            "triple_subgroup_mod3_kernel"
        ]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paired", type=Path, default=DEFAULT_PAIRED)
    parser.add_argument("--paired-audit", type=Path, default=DEFAULT_PAIRED_AUDIT)
    parser.add_argument("--triple", type=Path, default=DEFAULT_TRIPLE)
    parser.add_argument("--triple-audit", type=Path, default=DEFAULT_TRIPLE_AUDIT)
    parser.add_argument("--type-manifest", type=Path, action="append")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("a new output directory and 1..16 workers are required")

    paired_root = args.paired.resolve(strict=True)
    paired, paired_sha = read_record(paired_root / "manifest.json")
    paired_audit_path = args.paired_audit.resolve(strict=True)
    paired_audit, paired_audit_sha = read_record(paired_audit_path)
    triple_root = args.triple.resolve(strict=True)
    triple, triple_sha = read_record(triple_root / "manifest.json")
    triple_audit_path = args.triple_audit.resolve(strict=True)
    triple_audit, triple_audit_sha = read_record(triple_audit_path)
    if (
        paired.get("status_counts") != {"depth6_sat": 61, "depth6_unsat": 37}
        or paired_audit.get("verified") is not True
        or paired_audit.get("proof_manifest_sha256") != paired_sha
        or triple.get("status_counts") != {"depth6_sat": 174, "depth6_unsat": 11}
        or triple_audit.get("verified") is not True
        or triple_audit.get("proof_manifest_sha256") != triple_sha
    ):
        raise ValueError("seven-target parent proof/audit identities differ")

    type_paths = tuple(
        path.resolve(strict=True)
        for path in (args.type_manifest or DEFAULT_TYPE_MANIFESTS)
    )
    sources, types = load_depth7_types(type_paths)
    args.output.mkdir(parents=True)
    types_sha = write_record(
        args.output / "forcing-types-depth7.json",
        {
            "schema": "connectplay-short-forcing-depth7-types-v1",
            "board_sizes": [24, 36, 48],
            "source_manifests": sources,
            "types": types,
        },
    )

    p5_manifest = ROOT / paired["parent_manifest"]
    p5, _ = read_record(p5_manifest, paired["parent_manifest_sha256"])
    v2_manifest = ROOT / p5["parent_manifest"]
    _v2, _ = read_record(v2_manifest, p5["parent_manifest_sha256"])
    paired_survivors = [
        case for case in paired["cases"] if case["status"] == "depth6_sat"
    ]
    if len(paired_survivors) != 61:
        raise ValueError("seven-target paired survivor count differs")
    paired_tasks = [
        (
            index,
            case,
            (str(paired_root), str(p5_manifest.parent), str(v2_manifest.parent)),
            types,
            str(args.output),
        )
        for index, case in enumerate(paired_survivors, 1)
    ]

    triple_parent, _ = read_record(
        ROOT / triple["parent_screen"], triple["parent_screen_sha256"]
    )
    source_screen, _ = read_record(
        ROOT / triple_parent["screen"], triple_parent["screen_sha256"]
    )
    source_rows = [
        row
        for row in source_screen["rows"]
        if row["skeleton"]["status"] == "pair_skeleton_sat"
    ]
    base_types = []
    for bundle in triple_parent["type_bundles"]:
        base_types.extend(read_catalog_bundle(bundle))
    d6_catalog, _ = read_record(
        ROOT / triple["depth6_types_file"], triple["depth6_types_file_sha256"]
    )
    base_types.extend(d6_catalog["types"])
    if Counter(row["target_count"] for row in base_types) != {3: 2, 4: 3, 5: 10, 6: 17}:
        raise ValueError("seven-target triple base type scope differs")
    triple_survivors = [
        case for case in triple["cases"] if case["status"] == "depth6_sat"
    ]
    if len(triple_survivors) != 174:
        raise ValueError("seven-target triple survivor count differs")
    triple_tasks = [
        (
            len(paired_tasks) + index,
            case,
            str(triple_root),
            source_rows[case["parent_sequence"] - 1],
            base_types,
            types,
            str(args.output),
        )
        for index, case in enumerate(triple_survivors, 1)
    ]

    completed = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, row in enumerate(
            executor.map(solve_paired, paired_tasks, chunksize=1), 1
        ):
            completed.append(row)
            if index % 10 == 0:
                print(json.dumps({"completed_paired": index}), flush=True)
        for index, row in enumerate(
            executor.map(solve_triple, triple_tasks, chunksize=1), 1
        ):
            completed.append(row)
            if index % 10 == 0:
                print(json.dumps({"completed_triple": index}), flush=True)
    completed.sort(key=lambda row: row["name"])
    domain_counts = {
        domain: dict(
            sorted(
                Counter(
                    row["status"] for row in completed if row["domain"] == domain
                ).items()
            )
        )
        for domain in ("paired", "triple")
    }
    manifest = {
        "schema": "connectplay-structural-forcing-depth7-manifest-v1",
        "scope": "all 61 paired and 174 triple six-target survivors",
        "paired_parent_manifest": str(
            (paired_root / "manifest.json").relative_to(ROOT)
        ),
        "paired_parent_manifest_sha256": paired_sha,
        "paired_parent_audit": str(paired_audit_path.relative_to(ROOT)),
        "paired_parent_audit_sha256": paired_audit_sha,
        "triple_parent_manifest": str(
            (triple_root / "manifest.json").relative_to(ROOT)
        ),
        "triple_parent_manifest_sha256": triple_sha,
        "triple_parent_audit": str(triple_audit_path.relative_to(ROOT)),
        "triple_parent_audit_sha256": triple_audit_sha,
        "types_file": "forcing-types-depth7.json",
        "types_file_sha256": types_sha,
        "input_cases": len(completed),
        "domain_input_counts": {"paired": 61, "triple": 174},
        "domain_status_counts": domain_counts,
        "depth7_clauses": sum(row["depth7_clauses"] for row in completed),
        "cases": completed,
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "UNSAT is a strict exclusion. SAT is a structural survivor "
        "and is not a defense certificate or an UNKNOWN LocalGame result.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "domain_status_counts": domain_counts,
                "depth7_clauses": manifest["depth7_clauses"],
                "manifest_sha256": manifest_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
