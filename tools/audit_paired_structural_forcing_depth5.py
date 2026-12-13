"""Cold-audit the five-target paired structural forcing refinement."""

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


def audit_types(catalog):
    if (catalog.get("schema") != "connectplay-short-forcing-depth5-types-v1"
            or catalog.get("board_size") != 24):
        raise ValueError("cold depth5 type catalog identity differs")
    source_manifests = {row["path"]: row for row in catalog["source_manifests"]}
    observed = Counter()
    results = {}
    for path_text, source in source_manifests.items():
        path = ROOT / path_text
        manifest, manifest_sha = read_record(path, source["sha256"])
        if (manifest_sha != source["sha256"]
                or manifest.get("schema")
                != "connectplay-paired-tile-defense-probe-manifest-v1"):
            raise ValueError("cold depth5 source manifest differs")
        for case in manifest["cases"]:
            result_path = path.parent / case["result_file"]
            result, result_sha = read_record(result_path, case["result_sha256"])
            if result.get("schema") != "connectplay-paired-tile-defense-probe-v1":
                raise ValueError("cold depth5 source result identity differs")
            results[str(result_path.relative_to(ROOT))] = result, result_sha
            for core in result["search"]["cores"]:
                if len(core["targets"]) == 5:
                    observed[canonical_incidence(tuple(core["targets"]))] += 1
    types = catalog["types"]
    if (len(types) != 10 or len({row["type_id"] for row in types}) != 10
            or set(observed) != {tuple(row["atom_counts"]) for row in types}):
        raise ValueError("cold depth5 source types differ")
    attack_states = tree_nodes = 0
    for index, row in enumerate(types, 1):
        signature = tuple(row["atom_counts"])
        abstract = targets_from_atoms(signature)
        if (row["type_id"] != f"forcing-5-{index:02d}"
                or row["target_count"] != 5
                or row["maker_moves"] != 5
                or row["union_cells"] != sum(signature)
                or tuple(row["abstract_targets"]) != abstract
                or canonical_incidence(abstract) != signature
                or row["observed_source_cores"] != observed[signature]):
            raise ValueError("cold depth5 abstract type differs")
        nodes = verify_tree(24, abstract, 5, row["forcing_tree"])
        if nodes != row["forcing_tree_nodes"]:
            raise ValueError("cold depth5 forcing-tree node count differs")
        tree_nodes += nodes
        source = row["representative_source"]
        if (source["manifest_path"] not in source_manifests
                or source["manifest_sha256"]
                != source_manifests[source["manifest_path"]]["sha256"]):
            raise ValueError("cold depth5 representative source differs")
        result, result_sha = results[source["result_path"]]
        core = result["search"]["cores"][source["core_index"]]
        if (result_sha != source["result_sha256"]
                or core["targets"] != source["targets"]
                or core["checked_states"] != source["checked_states"]
                or digest_value(core["attack"]) != source["attack_sha256"]
                or canonical_incidence(tuple(core["targets"])) != signature):
            raise ValueError("cold depth5 representative attack differs")
        checked = replay_search_certificate(
            24, core["targets"], core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("cold depth5 representative attack does not replay")
        attack_states += checked
    return types, attack_states, tree_nodes


def audit_case(task):
    case, proof_root_text, parent_root_text, types = task
    proof_root = Path(proof_root_text)
    parent_root = Path(parent_root_text)
    proof, proof_sha = read_record(
        proof_root / case["proof_file"], case["proof_file_sha256"]
    )
    parent, parent_sha = read_record(
        parent_root / proof["parent_proof_file"],
        proof["parent_proof_file_sha256"],
    )
    if (proof.get("schema")
            != "connectplay-paired-structural-forcing-depth5-proof-v1"
            or proof_sha != case["proof_file_sha256"]
            or proof["parent_proof_file"] != case["_expected_parent_file"]
            or parent_sha != case["_expected_parent_sha"]
            or parent.get("schema")
            != "connectplay-paired-structural-forcing-proof-v2"
            or parent["status"] != "forcing_sat"
            or proof["shape_class"] != parent["shape_class"]
            or proof["source_lattice"] != parent["source_lattice"]
            or proof["pairing"] != parent["pairing"]):
        raise ValueError("cold depth5 proof or parent identity differs")
    pairing, lines, pool = independent_paired_geometry(
        parent["source_row"], parent["screen_schema"]
    )
    if (pairing != proof["pairing"] or len(lines) != proof["unique_line_classes"]
            or len(pool) != proof["target_variables"]):
        raise ValueError("cold depth5 paired geometry differs")

    expected = []
    by_type = Counter()
    for type_index, type_row in enumerate(types):
        embeddings = independent_embeddings(
            pool, tuple(type_row["abstract_targets"])
        )
        expected.extend([type_index, row["edge_masks"]] for row in embeddings)
        by_type[type_row["type_id"]] += len(embeddings)
    expected.sort(key=lambda row: (row[0], sorted(row[1]), row[1]))
    if (expected != proof["depth5_embeddings"]
            or case["depth5_embeddings"] != len(expected)
            or proof["depth5_embeddings_by_type"] != dict(sorted(by_type.items()))):
        raise ValueError("cold depth5 embedding enumeration differs")

    variables = {mask: z3.Bool(f"cold_{mask}") for mask in pool}
    formulas = {}
    for index, line in enumerate(lines):
        formulas[f"L{index}"] = z3.Or([variables[mask] for mask in line])
    for index, pair in enumerate(parent["pair_forks"]):
        formulas[f"P{index}"] = z3.Or([
            z3.Not(variables[mask]) for mask in pair
        ])
    for index, embedding in enumerate(parent["forcing_embeddings"]):
        formulas[f"Q{index}"] = z3.Or([
            z3.Not(variables[mask]) for mask in embedding["targets"]
        ])
    for index, (_, edge_masks) in enumerate(expected):
        formulas[f"F{index}"] = z3.Or([
            z3.Not(variables[mask]) for mask in edge_masks
        ])

    status = proof["status"]
    if status == "depth5_unsat":
        core = proof["unsat_core"]
        if (not core or len(core) != len(set(core))
                or any(label not in formulas for label in core)):
            raise ValueError("cold depth5 core labels differ")
        solver = z3.Solver()
        solver.add([formulas[label] for label in core])
        if solver.check() != z3.unsat:
            raise ValueError("cold depth5 core is satisfiable")
    elif status == "depth5_sat":
        if proof["unsat_core"] is not None:
            raise ValueError("cold depth5 SAT proof contains a core")
        selected = set(proof["model_targets"])
        if (not selected <= set(pool)
                or any(not selected.intersection(line) for line in lines)
                or any(set(pair) <= selected for pair in parent["pair_forks"])
                or any(set(row["targets"]) <= selected
                       for row in parent["forcing_embeddings"])
                or any(set(edge_masks) <= selected for _, edge_masks in expected)):
            raise ValueError("cold depth5 SAT model violates a clause")
    else:
        raise ValueError("unknown cold depth5 status")
    return {
        "name": case["name"], "status": status,
        "depth5_embeddings": len(expected),
        "unsat_core_clauses": None if status == "depth5_sat"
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
    if (manifest.get("schema")
            != "connectplay-paired-structural-forcing-depth5-manifest-v1"
            or manifest.get("input_cases") != 145
            or len(manifest.get("cases", [])) != 145):
        raise ValueError("cold depth5 manifest scope differs")
    parent_path = ROOT / manifest["parent_manifest"]
    parent, parent_sha = read_record(parent_path, manifest["parent_manifest_sha256"])
    parent_audit, parent_audit_sha = read_record(
        ROOT / manifest["parent_audit"], manifest["parent_audit_sha256"]
    )
    if (parent_sha != manifest["parent_manifest_sha256"]
            or parent_audit_sha != manifest["parent_audit_sha256"]
            or parent_audit.get("verified") is not True
            or parent_audit.get("proof_manifest_sha256") != parent_sha):
        raise ValueError("cold depth5 parent proof/audit binding differs")
    expected_parents = {
        case["name"]: case for case in parent["cases"]
        if case["status"] == "forcing_sat"
    }
    if (len(expected_parents) != 145
            or {case["parent_name"] for case in manifest["cases"]}
            != set(expected_parents)):
        raise ValueError("cold depth5 parent survivor set differs")
    for case in manifest["cases"]:
        parent_case = expected_parents[case["parent_name"]]
        if (case["shape_class"] != parent_case["shape_class"]
                or case["source_lattice"] != parent_case["source_lattice"]
                or case["pairing"] != parent_case["pairing"]
                or case["screen_schema"] != parent_case["screen_schema"]):
            raise ValueError("cold depth5 case parent summary differs")
        case["_expected_parent_file"] = parent_case["proof_file"]
        case["_expected_parent_sha"] = parent_case["proof_file_sha256"]

    catalog, catalog_sha = read_record(
        root / manifest["types_file"], manifest["types_file_sha256"]
    )
    types, attack_states, tree_nodes = audit_types(catalog)
    tasks = [(case, str(root), str(parent_path.parent), types)
             for case in manifest["cases"]]
    audited = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, row in enumerate(executor.map(audit_case, tasks, chunksize=1), 1):
            audited.append(row)
            if index % 10 == 0:
                print(json.dumps({"audited": index}), flush=True)
    counts = dict(sorted(Counter(row["status"] for row in audited).items()))
    if (counts != manifest["status_counts"]
            or sum(row["depth5_embeddings"] for row in audited)
            != manifest["depth5_embeddings"]):
        raise ValueError("cold depth5 audited totals differ")
    args.output.mkdir(parents=True)
    report = {
        "schema": "connectplay-paired-structural-forcing-depth5-audit-v1",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        "parent_manifest_sha256": parent_sha,
        "parent_audit_sha256": parent_audit_sha,
        "types_file_sha256": catalog_sha,
        "forcing_types": len(types),
        "forcing_tree_nodes": tree_nodes,
        "representative_attack_states": attack_states,
        "status_counts": counts,
        "depth5_embeddings": manifest["depth5_embeddings"],
        "cases": audited,
        "current_auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "The cold audit reconstructs ten types, all compact embeddings, "
                    "their cell relabellings, geometry, clauses, cores, and SAT models.",
    }
    report_sha = write_record(args.output / "audit.json", report)
    print(json.dumps({"verified": True, "status_counts": counts,
                      "audit_sha256": report_sha}), flush=True)


if __name__ == "__main__":
    main()
