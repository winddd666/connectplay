"""Cold-audit the six-target paired structural refinement."""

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
from tools.audit_paired_structural_forcing import (
    canonical_incidence,
    digest_value,
    independent_embeddings,
    independent_paired_geometry,
    targets_from_atoms,
    verify_tree,
)

ROOT = Path(__file__).resolve().parents[1]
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


def audit_types(catalog):
    if (
        catalog.get("schema") != "connectplay-short-forcing-depth6-types-v1"
        or catalog.get("board_sizes") != [24, 36]
    ):
        raise ValueError("cold six-target catalog identity differs")
    source_manifests = {row["path"]: row for row in catalog["source_manifests"]}
    if len(source_manifests) != 6:
        raise ValueError("cold six-target source manifest count differs")
    observed = Counter()
    results = {}
    for path_text, source in source_manifests.items():
        path = ROOT / path_text
        manifest, manifest_sha = read_record(path, source["sha256"])
        expected = MANIFEST_SCHEMAS.get(manifest.get("schema"))
        if (
            expected is None
            or manifest_sha != source["sha256"]
            or source["schema"] != manifest["schema"]
            or source["result_schema"] != expected[0]
            or source["board_size"] != expected[1]
        ):
            raise ValueError("cold six-target source manifest differs")
        for case in manifest["cases"]:
            result_path = path.parent / case["result_file"]
            result, result_sha = read_record(result_path, case["result_sha256"])
            if result.get("schema") != expected[0]:
                raise ValueError("cold six-target source result differs")
            results[str(result_path.relative_to(ROOT))] = result, result_sha
            for core in result["search"]["cores"]:
                if len(core["targets"]) == 6:
                    observed[canonical_incidence(tuple(core["targets"]))] += 1
    types = catalog["types"]
    if (
        len(types) != 17
        or sum(observed.values()) != 60
        or len({row["type_id"] for row in types}) != 17
        or set(observed) != {tuple(row["atom_counts"]) for row in types}
    ):
        raise ValueError("cold six-target source types differ")
    attack_states = tree_nodes = 0
    for index, row in enumerate(types, 1):
        signature = tuple(row["atom_counts"])
        abstract = targets_from_atoms(signature)
        if (
            row["type_id"] != f"forcing-6-{index:02d}"
            or row["target_count"] != 6
            or row["maker_moves"] not in (4, 5)
            or row["union_cells"] != sum(signature)
            or tuple(row["abstract_targets"]) != abstract
            or canonical_incidence(abstract) != signature
            or row["verified_board_sizes"] != [24, 36]
            or row["observed_source_cores"] != observed[signature]
        ):
            raise ValueError("cold six-target abstract type differs")
        nodes24 = verify_tree(24, abstract, row["maker_moves"], row["forcing_tree"])
        nodes36 = verify_tree(36, abstract, row["maker_moves"], row["forcing_tree"])
        if nodes24 != nodes36 or nodes24 != row["forcing_tree_nodes"]:
            raise ValueError("cold six-target forcing tree differs")
        tree_nodes += nodes24
        source = row["representative_source"]
        source_manifest = source_manifests.get(source["manifest_path"])
        if (
            source_manifest is None
            or source["manifest_sha256"] != source_manifest["sha256"]
            or source["board_size"] != source_manifest["board_size"]
            or source["result_schema"] != source_manifest["result_schema"]
        ):
            raise ValueError("cold six-target representative source differs")
        result, result_sha = results[source["result_path"]]
        core = result["search"]["cores"][source["core_index"]]
        if (
            result_sha != source["result_sha256"]
            or core["targets"] != source["targets"]
            or core["checked_states"] != source["checked_states"]
            or digest_value(core["attack"]) != source["attack_sha256"]
            or canonical_incidence(tuple(core["targets"])) != signature
        ):
            raise ValueError("cold six-target representative attack differs")
        checked = replay_search_certificate(
            source["board_size"], core["targets"], core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("cold six-target representative attack does not replay")
        attack_states += checked
    return types, attack_states, tree_nodes


def audit_case(task):
    case, root_text, parent_root_text, grandparent_root_text, types = task
    root = Path(root_text)
    parent_root = Path(parent_root_text)
    grandparent_root = Path(grandparent_root_text)
    proof, proof_sha = read_record(root / case["proof_file"], case["proof_file_sha256"])
    parent, parent_sha = read_record(
        parent_root / proof["parent_proof_file"], proof["parent_proof_file_sha256"]
    )
    grandparent, grandparent_sha = read_record(
        grandparent_root / parent["parent_proof_file"],
        parent["parent_proof_file_sha256"],
    )
    if (
        proof.get("schema")
        != "connectplay-paired-structural-forcing-depth6-proof-v1"
        or proof_sha != case["proof_file_sha256"]
        or proof["parent_proof_file"] != case["_expected_parent_file"]
        or parent_sha != case["_expected_parent_sha"]
        or parent.get("schema")
        != "connectplay-paired-structural-forcing-depth5-proof-v1"
        or parent["status"] != "depth5_sat"
        or grandparent_sha != parent["parent_proof_file_sha256"]
        or grandparent.get("schema")
        != "connectplay-paired-structural-forcing-proof-v2"
        or grandparent["status"] != "forcing_sat"
        or proof["shape_class"] != parent["shape_class"]
        or proof["source_lattice"] != parent["source_lattice"]
        or proof["pairing"] != parent["pairing"]
    ):
        raise ValueError("cold six-target proof chain differs")
    pairing, lines, pool = independent_paired_geometry(
        grandparent["source_row"], grandparent["screen_schema"]
    )
    if (
        pairing != proof["pairing"]
        or len(lines) != proof["unique_line_classes"]
        or len(pool) != proof["target_variables"]
    ):
        raise ValueError("cold six-target geometry differs")

    clauses = []
    seen = set()
    by_type = Counter()
    for row in proof["depth6_clauses"]:
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError("cold six-target compact clause fields differ")
        type_index, target_list = row
        if type(type_index) is not int or type_index not in range(len(types)):
            raise ValueError("cold six-target type index differs")
        targets = tuple(target_list)
        key = type_index, targets
        type_row = types[type_index]
        if (
            key in seen
            or tuple(sorted(targets)) != targets
            or len(targets) != 6
            or len(set(targets)) != 6
            or not set(targets) <= set(pool)
            or canonical_incidence(targets)
            != tuple(type_row["atom_counts"])
        ):
            raise ValueError("cold six-target compact clause is not an embedding")
        seen.add(key)
        clauses.append(targets)
        by_type[type_row["type_id"]] += 1
    if (
        proof["depth6_clauses_by_type"] != dict(sorted(by_type.items()))
        or case["depth6_clauses"] != len(clauses)
        or case["depth6_clauses_by_type"] != dict(sorted(by_type.items()))
    ):
        raise ValueError("cold six-target clause counts differ")

    variables = {mask: z3.Bool(f"cold_{mask}") for mask in pool}
    formulas = {}
    for index, line in enumerate(lines):
        formulas[f"L{index}"] = z3.Or([variables[mask] for mask in line])
    for index, pair in enumerate(grandparent["pair_forks"]):
        formulas[f"P{index}"] = z3.Or(
            [z3.Not(variables[mask]) for mask in pair]
        )
    for index, embedding in enumerate(grandparent["forcing_embeddings"]):
        formulas[f"Q{index}"] = z3.Or(
            [z3.Not(variables[mask]) for mask in embedding["targets"]]
        )
    for index, (_, edge_masks) in enumerate(parent["depth5_embeddings"]):
        formulas[f"D{index}"] = z3.Or(
            [z3.Not(variables[mask]) for mask in edge_masks]
        )
    for index, targets in enumerate(clauses):
        formulas[f"S{index}"] = z3.Or(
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
            raise ValueError("cold six-target core labels differ")
        solver = z3.Solver()
        solver.add([formulas[label] for label in core])
        if solver.check() != z3.unsat:
            raise ValueError("cold six-target core is satisfiable")
    elif status == "depth6_sat":
        if proof["unsat_core"] is not None:
            raise ValueError("cold six-target SAT proof contains a core")
        selected = tuple(proof["model_targets"])
        selected_set = set(selected)
        if (
            len(selected) != len(selected_set)
            or not selected_set <= set(pool)
            or any(not selected_set.intersection(line) for line in lines)
            or any(set(pair) <= selected_set for pair in grandparent["pair_forks"])
            or any(
                set(row["targets"]) <= selected_set
                for row in grandparent["forcing_embeddings"]
            )
            or any(
                set(edge_masks) <= selected_set
                for _, edge_masks in parent["depth5_embeddings"]
            )
        ):
            raise ValueError("cold six-target SAT model violates its parent clauses")
        for type_row in types:
            if independent_embeddings(
                selected, tuple(type_row["abstract_targets"])
            ):
                raise ValueError("cold six-target SAT model contains a forbidden type")
    else:
        raise ValueError("unknown cold six-target status")
    return {
        "name": case["name"],
        "status": status,
        "depth6_clauses": len(clauses),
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
        != "connectplay-paired-structural-forcing-depth6-manifest-v1"
        or manifest.get("input_cases") != 98
        or len(manifest.get("cases", [])) != 98
    ):
        raise ValueError("cold six-target manifest scope differs")
    parent_path = ROOT / manifest["parent_manifest"]
    parent, parent_sha = read_record(parent_path, manifest["parent_manifest_sha256"])
    parent_audit, parent_audit_sha = read_record(
        ROOT / manifest["parent_audit"], manifest["parent_audit_sha256"]
    )
    if (
        parent_sha != manifest["parent_manifest_sha256"]
        or parent_audit_sha != manifest["parent_audit_sha256"]
        or parent_audit.get("verified") is not True
        or parent_audit.get("proof_manifest_sha256") != parent_sha
    ):
        raise ValueError("cold six-target parent proof/audit binding differs")
    grandparent_path = ROOT / parent["parent_manifest"]
    _grandparent, grandparent_sha = read_record(
        grandparent_path, parent["parent_manifest_sha256"]
    )
    if grandparent_sha != parent["parent_manifest_sha256"]:
        raise ValueError("cold six-target grandparent binding differs")
    expected_parents = {
        case["name"]: case for case in parent["cases"] if case["status"] == "depth5_sat"
    }
    if (
        len(expected_parents) != 98
        or {case["parent_name"] for case in manifest["cases"]}
        != set(expected_parents)
    ):
        raise ValueError("cold six-target parent survivor set differs")
    for case in manifest["cases"]:
        parent_case = expected_parents[case["parent_name"]]
        if (
            case["shape_class"] != parent_case["shape_class"]
            or case["source_lattice"] != parent_case["source_lattice"]
            or case["pairing"] != parent_case["pairing"]
            or case["screen_schema"] != parent_case["screen_schema"]
        ):
            raise ValueError("cold six-target case parent summary differs")
        case["_expected_parent_file"] = parent_case["proof_file"]
        case["_expected_parent_sha"] = parent_case["proof_file_sha256"]
    catalog, catalog_sha = read_record(
        root / manifest["types_file"], manifest["types_file_sha256"]
    )
    types, attack_states, tree_nodes = audit_types(catalog)
    tasks = [
        (
            case,
            str(root),
            str(parent_path.parent),
            str(grandparent_path.parent),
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
    if (
        counts != manifest["status_counts"]
        or sum(row["depth6_clauses"] for row in audited)
        != manifest["depth6_clauses"]
    ):
        raise ValueError("cold six-target audited totals differ")
    args.output.mkdir(parents=True)
    report = {
        "schema": "connectplay-paired-structural-forcing-depth6-audit-v1",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        "parent_manifest_sha256": parent_sha,
        "parent_audit_sha256": parent_audit_sha,
        "types_file_sha256": catalog_sha,
        "forcing_types": len(types),
        "forcing_tree_nodes_on_each_board_size": tree_nodes,
        "representative_attack_states": attack_states,
        "status_counts": counts,
        "depth6_clauses": manifest["depth6_clauses"],
        "cases": audited,
        "current_auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "The cold audit re-mines all six-target types and sources, "
        "replays every tree on 24 and 36 cells, and checks all cores and models.",
    }
    report_sha = write_record(args.output / "audit.json", report)
    print(
        json.dumps(
            {"verified": True, "status_counts": counts, "audit_sha256": report_sha}
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
