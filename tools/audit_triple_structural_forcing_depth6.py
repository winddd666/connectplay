"""Cold-audit the six-target 36-cell structural refinement."""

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
from tools.audit_paired_structural_forcing import (
    canonical_incidence,
    independent_embeddings,
    verify_tree,
)
from tools.audit_triple_structural_forcing import (
    independent_triple_geometry,
    load_types,
)

ROOT = Path(__file__).resolve().parents[1]


def audit_case(task):
    case, parent_case, source_row, root_text, types = task
    root = Path(root_text)
    proof, proof_sha = read_record(root / case["proof_file"], case["proof_file_sha256"])
    if (
        proof.get("schema")
        != "connectplay-triple-structural-forcing-depth6-proof-v1"
        or proof_sha != case["proof_file_sha256"]
        or proof["parent_sequence"] != parent_case["sequence"]
        or proof["shape_class"] != parent_case["shape_class"]
        or proof["source_lattice"] != parent_case["source_lattice"]
        or proof["triple_subgroup"] != parent_case["triple_subgroup"]
        or proof["triple_subgroup_mod3_kernel"]
        != parent_case["triple_subgroup_mod3_kernel"]
    ):
        raise ValueError("cold triple depth6 proof identity differs")
    lines, pool = independent_triple_geometry(source_row)
    pairs = tuple(
        (left, right)
        for left, right in combinations(
            (mask for mask in pool if mask.bit_count() == 2), 2
        )
        if left & right
    )
    if (
        proof["unique_line_classes"] != len(lines)
        or proof["target_variables"] != len(pool)
        or proof["pair_forks"] != len(pairs)
    ):
        raise ValueError("cold triple depth6 geometry metadata differs")

    clauses = []
    seen = set()
    by_type = Counter()
    for row in proof["forcing_clauses"]:
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError("cold triple depth6 compact clause fields differ")
        type_index, target_list = row
        if type(type_index) is not int or type_index not in range(len(types)):
            raise ValueError("cold triple depth6 type index differs")
        targets = tuple(target_list)
        key = type_index, targets
        type_row = types[type_index]
        if (
            key in seen
            or tuple(sorted(targets)) != targets
            or len(targets) != type_row["target_count"]
            or len(set(targets)) != len(targets)
            or not set(targets) <= set(pool)
            or canonical_incidence(targets)
            != canonical_incidence(tuple(type_row["abstract_targets"]))
        ):
            raise ValueError("cold triple depth6 clause is not a valid embedding")
        seen.add(key)
        clauses.append(targets)
        by_type[type_row["type_id"]] += 1
    if (
        proof["forcing_clauses_by_type"] != dict(sorted(by_type.items()))
        or case["forcing_clauses"] != len(clauses)
        or case["forcing_clauses_by_type"] != dict(sorted(by_type.items()))
    ):
        raise ValueError("cold triple depth6 clause counts differ")
    variables = {mask: z3.Bool(f"cold_{mask}") for mask in pool}
    formulas = {}
    for index, line in enumerate(lines):
        formulas[f"L{index}"] = z3.Or([variables[mask] for mask in line])
    for index, pair in enumerate(pairs):
        formulas[f"P{index}"] = z3.Or(
            [z3.Not(variables[mask]) for mask in pair]
        )
    for index, targets in enumerate(clauses):
        formulas[f"F{index}"] = z3.Or(
            [z3.Not(variables[mask]) for mask in targets]
        )
    status = proof["status"]
    if status == "depth6_unsat":
        core = proof["unsat_core"]
        if (
            not core
            or len(core) != len(set(core))
            or any(label not in formulas for label in core)
        ):
            raise ValueError("cold triple depth6 core labels differ")
        solver = z3.Solver()
        solver.add([formulas[label] for label in core])
        if solver.check() != z3.unsat:
            raise ValueError("cold triple depth6 core is satisfiable")
    elif status == "depth6_sat":
        if proof["unsat_core"] is not None:
            raise ValueError("cold triple depth6 SAT proof contains a core")
        selected = tuple(proof["model_targets"])
        selected_set = set(selected)
        if (
            len(selected) != len(selected_set)
            or not selected_set <= set(pool)
            or any(not selected_set.intersection(line) for line in lines)
            or any({left, right} <= selected_set for left, right in pairs)
        ):
            raise ValueError("cold triple depth6 SAT model violates its skeleton")
        for type_row in types:
            if independent_embeddings(
                selected, tuple(type_row["abstract_targets"])
            ):
                raise ValueError("cold triple depth6 SAT model contains a forcing type")
    else:
        raise ValueError("unknown cold triple depth6 status")
    return {
        "name": case["name"],
        "status": status,
        "subgroup": case["triple_subgroup"],
        "forcing_clauses": len(clauses),
        "unsat_core_clauses": None
        if status == "depth6_sat"
        else len(proof["unsat_core"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("a new audit directory and 1..16 workers are required")
    root = args.proofs.resolve(strict=True)
    manifest, manifest_sha = read_record(root / "manifest.json")
    if (
        manifest.get("schema")
        != "connectplay-triple-structural-forcing-depth6-manifest-v1"
        or manifest.get("input_cases") != 185
        or len(manifest.get("cases", [])) != 185
    ):
        raise ValueError("cold triple depth6 manifest scope differs")
    parent_path = ROOT / manifest["parent_screen"]
    parent, parent_sha = read_record(parent_path, manifest["parent_screen_sha256"])
    parent_audit, parent_audit_sha = read_record(
        ROOT / manifest["parent_audit"], manifest["parent_audit_sha256"]
    )
    if (
        parent_sha != manifest["parent_screen_sha256"]
        or parent_audit_sha != manifest["parent_audit_sha256"]
        or parent_audit.get("verified") is not True
        or parent_audit.get("screen_sha256") != parent_sha
    ):
        raise ValueError("cold triple depth6 parent proof/audit binding differs")
    source, source_sha = read_record(
        ROOT / parent["screen"], parent["screen_sha256"]
    )
    source_rows = [
        row
        for row in source["rows"]
        if row["skeleton"]["status"] == "pair_skeleton_sat"
    ]
    if source_sha != parent["screen_sha256"] or len(source_rows) != 470:
        raise ValueError("cold triple depth6 source screen differs")
    old_types, old_tree_nodes = load_types(parent)

    depth6_manifest, depth6_manifest_sha = read_record(
        ROOT / manifest["depth6_catalog_manifest"],
        manifest["depth6_catalog_manifest_sha256"],
    )
    depth6_audit, depth6_audit_sha = read_record(
        ROOT / manifest["depth6_catalog_audit"],
        manifest["depth6_catalog_audit_sha256"],
    )
    depth6_catalog, depth6_catalog_sha = read_record(
        ROOT / manifest["depth6_types_file"],
        manifest["depth6_types_file_sha256"],
    )
    if (
        depth6_manifest_sha != manifest["depth6_catalog_manifest_sha256"]
        or depth6_audit_sha != manifest["depth6_catalog_audit_sha256"]
        or depth6_catalog_sha != manifest["depth6_types_file_sha256"]
        or depth6_audit.get("verified") is not True
        or depth6_audit.get("proof_manifest_sha256") != depth6_manifest_sha
        or depth6_manifest.get("types_file_sha256") != depth6_catalog_sha
    ):
        raise ValueError("cold triple depth6 type catalog binding differs")
    new_types = depth6_catalog["types"]
    if len(new_types) != 17 or any(row["target_count"] != 6 for row in new_types):
        raise ValueError("cold triple depth6 type count differs")
    new_tree_nodes = 0
    for row in new_types:
        checked = verify_tree(
            36,
            tuple(row["abstract_targets"]),
            row["maker_moves"],
            row["forcing_tree"],
        )
        if checked != row["forcing_tree_nodes"]:
            raise ValueError("cold triple six-target tree does not replay")
        new_tree_nodes += checked
    types = old_types + new_types
    survivors = [
        case for case in parent["cases"] if case["status"] == "structural_sat"
    ]
    expected_parents = {case["sequence"]: case for case in survivors}
    if (
        len(survivors) != 185
        or {case["parent_sequence"] for case in manifest["cases"]}
        != set(expected_parents)
    ):
        raise ValueError("cold triple depth6 parent survivor set differs")
    tasks = [
        (
            case,
            expected_parents[case["parent_sequence"]],
            source_rows[case["parent_sequence"] - 1],
            str(root),
            types,
        )
        for case in manifest["cases"]
    ]
    audited = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, row in enumerate(
            executor.map(audit_case, tasks, chunksize=1), 1
        ):
            audited.append(row)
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
        counts != manifest["status_counts"]
        or subgroup_counts != manifest["subgroup_status_counts"]
        or sum(row["forcing_clauses"] for row in audited)
        != manifest["forcing_clauses"]
    ):
        raise ValueError("cold triple depth6 audited totals differ")
    args.output.mkdir(parents=True)
    audit = {
        "schema": "connectplay-triple-structural-forcing-depth6-audit-v1",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        "parent_screen_sha256": parent_sha,
        "parent_audit_sha256": parent_audit_sha,
        "depth6_types_file_sha256": depth6_catalog_sha,
        "forcing_types": len(types),
        "old_forcing_tree_nodes_on_36_cells": old_tree_nodes,
        "new_forcing_tree_nodes_on_36_cells": new_tree_nodes,
        "status_counts": counts,
        "subgroup_status_counts": subgroup_counts,
        "forcing_clauses": manifest["forcing_clauses"],
        "cases": audited,
        "current_auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "The cold audit reconstructs every geometry, replays all "
        "32 trees on 36 cells, validates compact clauses, cores, and SAT models.",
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
