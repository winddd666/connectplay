"""Cold-audit the seven-target paired and triple structural proofs."""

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
from tools.audit_paired_structural_forcing import (
    canonical_incidence,
    digest_value,
    independent_embeddings,
    independent_paired_geometry,
    targets_from_atoms,
    verify_tree,
)
from tools.audit_paired_structural_forcing_depth6 import MANIFEST_SCHEMAS
from tools.audit_triple_structural_forcing import (
    independent_triple_geometry,
    load_types,
)

ROOT = Path(__file__).resolve().parents[1]


def audit_depth7_types(catalog):
    if (
        catalog.get("schema") != "connectplay-short-forcing-depth7-types-v1"
        or catalog.get("board_sizes") != [24, 36, 48]
    ):
        raise ValueError("cold seven-target catalog identity differs")
    sources = {row["path"]: row for row in catalog["source_manifests"]}
    if len(sources) != 6:
        raise ValueError("cold seven-target source manifest count differs")
    observed = Counter()
    results = {}
    for path_text, source in sources.items():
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
            raise ValueError("cold seven-target source manifest differs")
        for case in manifest["cases"]:
            result_path = path.parent / case["result_file"]
            result, result_sha = read_record(result_path, case["result_sha256"])
            if result.get("schema") != expected[0]:
                raise ValueError("cold seven-target source result differs")
            results[str(result_path.relative_to(ROOT))] = result, result_sha
            for core in result["search"]["cores"]:
                if len(core["targets"]) == 7:
                    observed[canonical_incidence(tuple(core["targets"]))] += 1
    types = catalog["types"]
    if (
        len(types) != 12
        or sum(observed.values()) != 29
        or len({row["type_id"] for row in types}) != 12
        or set(observed) != {tuple(row["atom_counts"]) for row in types}
    ):
        raise ValueError("cold seven-target source types differ")
    attack_states = tree_nodes = 0
    for index, row in enumerate(types, 1):
        signature = tuple(row["atom_counts"])
        abstract = targets_from_atoms(signature)
        if (
            row["type_id"] != f"forcing-7-{index:02d}"
            or row["target_count"] != 7
            or row["maker_moves"] not in (4, 5, 6)
            or row["union_cells"] != sum(signature)
            or tuple(row["abstract_targets"]) != abstract
            or canonical_incidence(abstract) != signature
            or row["verified_board_sizes"] != [24, 36, 48]
            or row["observed_source_cores"] != observed[signature]
        ):
            raise ValueError("cold seven-target abstract type differs")
        nodes = [
            verify_tree(
                board_size,
                abstract,
                row["maker_moves"],
                row["forcing_tree"],
            )
            for board_size in (24, 36, 48)
        ]
        if len(set(nodes)) != 1 or nodes[0] != row["forcing_tree_nodes"]:
            raise ValueError("cold seven-target forcing tree differs")
        tree_nodes += nodes[0]
        source = row["representative_source"]
        source_manifest = sources.get(source["manifest_path"])
        if (
            source_manifest is None
            or source["manifest_sha256"] != source_manifest["sha256"]
            or source["board_size"] != source_manifest["board_size"]
            or source["result_schema"] != source_manifest["result_schema"]
        ):
            raise ValueError("cold seven-target representative source differs")
        result, result_sha = results[source["result_path"]]
        core = result["search"]["cores"][source["core_index"]]
        if (
            result_sha != source["result_sha256"]
            or core["targets"] != source["targets"]
            or core["checked_states"] != source["checked_states"]
            or digest_value(core["attack"]) != source["attack_sha256"]
            or canonical_incidence(tuple(core["targets"])) != signature
        ):
            raise ValueError("cold seven-target representative attack differs")
        checked = replay_search_certificate(
            source["board_size"], core["targets"], core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("cold seven-target representative attack does not replay")
        attack_states += checked
    return types, attack_states, tree_nodes


def validate_clauses(rows, types, pool):
    clauses = []
    seen = set()
    by_type = Counter()
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError("cold seven-target compact clause fields differ")
        type_index, target_list = row
        if type(type_index) is not int or type_index not in range(len(types)):
            raise ValueError("cold seven-target type index differs")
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
            raise ValueError("cold seven-target clause is not a valid embedding")
        seen.add(key)
        clauses.append(targets)
        by_type[type_row["type_id"]] += 1
    return clauses, dict(sorted(by_type.items()))


def finish_status(proof, formulas, selected_checks):
    status = proof["status"]
    if status == "depth7_unsat":
        core = proof["unsat_core"]
        if (
            not core
            or len(core) != len(set(core))
            or any(label not in formulas for label in core)
        ):
            raise ValueError("cold seven-target core labels differ")
        solver = z3.Solver()
        solver.add([formulas[label] for label in core])
        if solver.check() != z3.unsat:
            raise ValueError("cold seven-target core is satisfiable")
        return len(core)
    if status != "depth7_sat" or proof["unsat_core"] is not None:
        raise ValueError("cold seven-target status fields differ")
    selected_checks(tuple(proof["model_targets"]))
    return None


def audit_paired(task):
    case, parent_case, roots, root_text, types = task
    p6_root, p5_root, v2_root = map(Path, roots)
    root = Path(root_text)
    proof, proof_sha = read_record(root / case["proof_file"], case["proof_file_sha256"])
    p6, p6_sha = read_record(
        p6_root / proof["parent_proof_file"], proof["parent_proof_file_sha256"]
    )
    p5, p5_sha = read_record(
        p5_root / p6["parent_proof_file"], p6["parent_proof_file_sha256"]
    )
    v2, v2_sha = read_record(
        v2_root / p5["parent_proof_file"], p5["parent_proof_file_sha256"]
    )
    if (
        proof.get("schema") != "connectplay-structural-forcing-depth7-proof-v1"
        or proof["domain"] != "paired"
        or proof_sha != case["proof_file_sha256"]
        or proof["parent_name"] != parent_case["name"]
        or p6_sha != parent_case["proof_file_sha256"]
        or p6["status"] != "depth6_sat"
        or p5_sha != p6["parent_proof_file_sha256"]
        or p5["status"] != "depth5_sat"
        or v2_sha != p5["parent_proof_file_sha256"]
        or v2["status"] != "forcing_sat"
    ):
        raise ValueError("cold seven-target paired proof chain differs")
    pairing, lines, pool = independent_paired_geometry(
        v2["source_row"], v2["screen_schema"]
    )
    if (
        pairing != proof["pairing"]
        or proof["shape_class"] != parent_case["shape_class"]
        or proof["source_lattice"] != parent_case["source_lattice"]
    ):
        raise ValueError("cold seven-target paired identity differs")
    clauses, by_type = validate_clauses(proof["depth7_clauses"], types, pool)
    if (
        proof["depth7_clauses_by_type"] != by_type
        or case["depth7_clauses"] != len(clauses)
        or case["depth7_clauses_by_type"] != by_type
    ):
        raise ValueError("cold seven-target paired clause counts differ")
    variables = {mask: z3.Bool(f"cold_{mask}") for mask in pool}
    formulas = {}
    for index, line in enumerate(lines):
        formulas[f"L{index}"] = z3.Or([variables[mask] for mask in line])
    for prefix, rows in (
        ("P", v2["pair_forks"]),
        ("Q", [row["targets"] for row in v2["forcing_embeddings"]]),
        ("D", [row[1] for row in p5["depth5_embeddings"]]),
        ("S", [row[1] for row in p6["depth6_clauses"]]),
        ("T", clauses),
    ):
        for index, targets in enumerate(rows):
            formulas[f"{prefix}{index}"] = z3.Or(
                [z3.Not(variables[mask]) for mask in targets]
            )

    def check_selected(selected):
        selected_set = set(selected)
        if (
            len(selected) != len(selected_set)
            or not selected_set <= set(pool)
            or any(not selected_set.intersection(line) for line in lines)
            or any(set(pair) <= selected_set for pair in v2["pair_forks"])
            or any(
                set(row["targets"]) <= selected_set
                for row in v2["forcing_embeddings"]
            )
            or any(set(row[1]) <= selected_set for row in p5["depth5_embeddings"])
            or any(set(row[1]) <= selected_set for row in p6["depth6_clauses"])
        ):
            raise ValueError("cold seven-target paired SAT model violates a parent")
        for type_row in types:
            if independent_embeddings(selected, tuple(type_row["abstract_targets"])):
                raise ValueError("cold paired SAT model contains a seven-target type")

    core_clauses = finish_status(proof, formulas, check_selected)
    return {
        "name": case["name"],
        "domain": "paired",
        "status": proof["status"],
        "depth7_clauses": len(clauses),
        "unsat_core_clauses": core_clauses,
    }


def audit_triple(task):
    case, parent_case, source_row, root_text, parent_root_text, base_types, types = task
    root = Path(root_text)
    parent_root = Path(parent_root_text)
    proof, proof_sha = read_record(root / case["proof_file"], case["proof_file_sha256"])
    parent, parent_sha = read_record(
        parent_root / proof["parent_proof_file"], proof["parent_proof_file_sha256"]
    )
    if (
        proof.get("schema") != "connectplay-structural-forcing-depth7-proof-v1"
        or proof["domain"] != "triple"
        or proof_sha != case["proof_file_sha256"]
        or proof["parent_name"] != parent_case["name"]
        or parent_sha != parent_case["proof_file_sha256"]
        or parent["status"] != "depth6_sat"
        or proof["parent_sequence"] != parent_case["parent_sequence"]
        or proof["shape_class"] != parent_case["shape_class"]
        or proof["source_lattice"] != parent_case["source_lattice"]
        or proof["triple_subgroup"] != parent_case["triple_subgroup"]
    ):
        raise ValueError("cold seven-target triple proof chain differs")
    lines, pool = independent_triple_geometry(source_row)
    pairs = tuple(
        (left, right)
        for left, right in combinations(
            (mask for mask in pool if mask.bit_count() == 2), 2
        )
        if left & right
    )
    combined_types = base_types + types
    clauses, by_type = validate_clauses(
        proof["depth7_clauses"], combined_types, pool
    )
    if (
        proof["depth7_clauses_by_type"] != by_type
        or case["depth7_clauses"] != len(clauses)
        or case["depth7_clauses_by_type"] != by_type
    ):
        raise ValueError("cold seven-target triple clause counts differ")
    variables = {mask: z3.Bool(f"cold_{mask}") for mask in pool}
    formulas = {}
    for index, line in enumerate(lines):
        formulas[f"L{index}"] = z3.Or([variables[mask] for mask in line])
    for index, pair in enumerate(pairs):
        formulas[f"P{index}"] = z3.Or(
            [z3.Not(variables[mask]) for mask in pair]
        )
    for prefix, rows in (
        ("B", [row[1] for row in parent["forcing_clauses"]]),
        ("T", clauses),
    ):
        for index, targets in enumerate(rows):
            formulas[f"{prefix}{index}"] = z3.Or(
                [z3.Not(variables[mask]) for mask in targets]
            )

    def check_selected(selected):
        selected_set = set(selected)
        if (
            len(selected) != len(selected_set)
            or not selected_set <= set(pool)
            or any(not selected_set.intersection(line) for line in lines)
            or any({left, right} <= selected_set for left, right in pairs)
            or any(
                set(row[1]) <= selected_set for row in parent["forcing_clauses"]
            )
        ):
            raise ValueError("cold seven-target triple SAT model violates a parent")
        for type_row in combined_types:
            if independent_embeddings(selected, tuple(type_row["abstract_targets"])):
                raise ValueError("cold triple SAT model contains a forcing type")

    core_clauses = finish_status(proof, formulas, check_selected)
    return {
        "name": case["name"],
        "domain": "triple",
        "status": proof["status"],
        "depth7_clauses": len(clauses),
        "unsat_core_clauses": core_clauses,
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
        != "connectplay-structural-forcing-depth7-manifest-v1"
        or manifest.get("domain_input_counts") != {"paired": 61, "triple": 174}
        or manifest.get("input_cases") != 235
        or len(manifest.get("cases", [])) != 235
    ):
        raise ValueError("cold seven-target manifest scope differs")
    p6_path = ROOT / manifest["paired_parent_manifest"]
    p6, p6_sha = read_record(p6_path, manifest["paired_parent_manifest_sha256"])
    p6_audit, p6_audit_sha = read_record(
        ROOT / manifest["paired_parent_audit"],
        manifest["paired_parent_audit_sha256"],
    )
    t6_path = ROOT / manifest["triple_parent_manifest"]
    t6, t6_sha = read_record(t6_path, manifest["triple_parent_manifest_sha256"])
    t6_audit, t6_audit_sha = read_record(
        ROOT / manifest["triple_parent_audit"],
        manifest["triple_parent_audit_sha256"],
    )
    if (
        p6_audit.get("verified") is not True
        or p6_audit.get("proof_manifest_sha256") != p6_sha
        or p6_audit_sha != manifest["paired_parent_audit_sha256"]
        or t6_audit.get("verified") is not True
        or t6_audit.get("proof_manifest_sha256") != t6_sha
        or t6_audit_sha != manifest["triple_parent_audit_sha256"]
    ):
        raise ValueError("cold seven-target parent audit bindings differ")
    catalog, catalog_sha = read_record(
        root / manifest["types_file"], manifest["types_file_sha256"]
    )
    types, attack_states, tree_nodes = audit_depth7_types(catalog)

    p5_path = ROOT / p6["parent_manifest"]
    p5, _ = read_record(p5_path, p6["parent_manifest_sha256"])
    v2_path = ROOT / p5["parent_manifest"]
    _v2, _ = read_record(v2_path, p5["parent_manifest_sha256"])
    paired_parents = {
        case["name"]: case for case in p6["cases"] if case["status"] == "depth6_sat"
    }
    triple_parents = {
        case["name"]: case for case in t6["cases"] if case["status"] == "depth6_sat"
    }
    if len(paired_parents) != 61 or len(triple_parents) != 174:
        raise ValueError("cold seven-target parent survivor counts differ")

    triple_base, _ = read_record(
        ROOT / t6["parent_screen"], t6["parent_screen_sha256"]
    )
    source_screen, _ = read_record(
        ROOT / triple_base["screen"], triple_base["screen_sha256"]
    )
    source_rows = [
        row
        for row in source_screen["rows"]
        if row["skeleton"]["status"] == "pair_skeleton_sat"
    ]
    old_types, _ = load_types(triple_base)
    d6_catalog, _ = read_record(
        ROOT / t6["depth6_types_file"], t6["depth6_types_file_sha256"]
    )
    base_types = old_types + d6_catalog["types"]
    if len(base_types) != 32:
        raise ValueError("cold seven-target base type count differs")

    paired_tasks = []
    triple_tasks = []
    for case in manifest["cases"]:
        if case["domain"] == "paired":
            parent_case = paired_parents.get(case["parent_name"])
            if parent_case is None:
                raise ValueError("cold seven-target paired parent differs")
            paired_tasks.append(
                (
                    case,
                    parent_case,
                    (str(p6_path.parent), str(p5_path.parent), str(v2_path.parent)),
                    str(root),
                    types,
                )
            )
        elif case["domain"] == "triple":
            parent_case = triple_parents.get(case["parent_name"])
            if parent_case is None:
                raise ValueError("cold seven-target triple parent differs")
            triple_tasks.append(
                (
                    case,
                    parent_case,
                    source_rows[parent_case["parent_sequence"] - 1],
                    str(root),
                    str(t6_path.parent),
                    base_types,
                    types,
                )
            )
        else:
            raise ValueError("cold seven-target domain differs")
    audited = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for index, row in enumerate(
            executor.map(audit_paired, paired_tasks, chunksize=1), 1
        ):
            audited.append(row)
            if index % 10 == 0:
                print(json.dumps({"audited_paired": index}), flush=True)
        for index, row in enumerate(
            executor.map(audit_triple, triple_tasks, chunksize=1), 1
        ):
            audited.append(row)
            if index % 10 == 0:
                print(json.dumps({"audited_triple": index}), flush=True)
    domain_counts = {
        domain: dict(
            sorted(
                Counter(
                    row["status"] for row in audited if row["domain"] == domain
                ).items()
            )
        )
        for domain in ("paired", "triple")
    }
    if (
        domain_counts != manifest["domain_status_counts"]
        or sum(row["depth7_clauses"] for row in audited)
        != manifest["depth7_clauses"]
    ):
        raise ValueError("cold seven-target audited totals differ")
    args.output.mkdir(parents=True)
    audit = {
        "schema": "connectplay-structural-forcing-depth7-audit-v1",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        "paired_parent_manifest_sha256": p6_sha,
        "triple_parent_manifest_sha256": t6_sha,
        "types_file_sha256": catalog_sha,
        "forcing_types": len(types),
        "forcing_tree_nodes_on_each_board_size": tree_nodes,
        "representative_attack_states": attack_states,
        "domain_status_counts": domain_counts,
        "depth7_clauses": manifest["depth7_clauses"],
        "cases": audited,
        "current_auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "The cold audit re-mines all seven-target types, replays "
        "trees on 24/36/48 cells, and checks every core and structural SAT model.",
    }
    audit_sha = write_record(args.output / "audit.json", audit)
    print(
        json.dumps(
            {
                "verified": True,
                "domain_status_counts": domain_counts,
                "audit_sha256": audit_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
