"""Cold-audit the novel 4--7-target paired/triple structural screen."""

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
    independent_paired_geometry,
)
from tools.audit_triple_structural_forcing import independent_triple_geometry

ROOT = Path(__file__).resolve().parents[1]


def validate_novel_clauses(rows, types, pool):
    clauses = []
    seen = set()
    by_type = Counter()
    pool_set = set(pool)
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError("cold novel compact clause fields differ")
        type_index, target_list = row
        if type(type_index) is not int or type_index not in range(len(types)):
            raise ValueError("cold novel type index differs")
        targets = tuple(target_list)
        key = type_index, targets
        type_row = types[type_index]
        if (
            key in seen
            or tuple(sorted(targets)) != targets
            or len(targets) != type_row["target_count"]
            or len(set(targets)) != len(targets)
            or not set(targets) <= pool_set
            or canonical_incidence(targets)
            != canonical_incidence(tuple(type_row["abstract_targets"]))
        ):
            raise ValueError("cold novel clause is not an incidence embedding")
        embeddings = independent_embeddings(targets, tuple(type_row["abstract_targets"]))
        if not any(tuple(embedding["targets"]) == targets for embedding in embeddings):
            raise ValueError("cold novel clause has no independent permutation map")
        seen.add(key)
        clauses.append(targets)
        by_type[type_row["type_id"]] += 1
    return clauses, dict(sorted(by_type.items()))


def finish_status(proof, formulas, check_selected):
    status = proof["status"]
    if status == "novel_unsat":
        core = proof["unsat_core"]
        if (
            not core
            or core != sorted(set(core))
            or any(label not in formulas for label in core)
            or proof["model_targets"] is not None
        ):
            raise ValueError("cold novel UNSAT fields differ")
        solver = z3.Solver()
        solver.add([formulas[label] for label in core])
        if solver.check() != z3.unsat:
            raise ValueError("cold novel stored core is satisfiable")
        return len(core)
    if (
        status != "novel_sat"
        or proof["unsat_core"] is not None
        or proof["model_targets"] is None
    ):
        raise ValueError("cold novel structural SAT fields differ")
    check_selected(tuple(proof["model_targets"]))
    return None


def audit_paired(task):
    case, parent_case, roots, screen_root_text, types = task
    d7_root, p6_root, p5_root, v2_root = map(Path, roots)
    screen_root = Path(screen_root_text)
    proof, proof_sha = read_record(
        screen_root / case["proof_file"], case["proof_file_sha256"]
    )
    d7, d7_sha = read_record(
        d7_root / proof["parent_proof_file"], proof["parent_proof_file_sha256"]
    )
    p6, p6_sha = read_record(
        p6_root / d7["parent_proof_file"], d7["parent_proof_file_sha256"]
    )
    p5, p5_sha = read_record(
        p5_root / p6["parent_proof_file"], p6["parent_proof_file_sha256"]
    )
    v2, v2_sha = read_record(
        v2_root / p5["parent_proof_file"], p5["parent_proof_file_sha256"]
    )
    if (
        proof.get("schema") != "connectplay-novel-structural-forcing-proof-v1"
        or proof["domain"] != "paired"
        or proof_sha != case["proof_file_sha256"]
        or proof["parent_name"] != parent_case["name"]
        or d7_sha != parent_case["proof_file_sha256"]
        or d7["status"] != "depth7_sat"
        or p6_sha != d7["parent_proof_file_sha256"]
        or p6["status"] != "depth6_sat"
        or p5_sha != p6["parent_proof_file_sha256"]
        or p5["status"] != "depth5_sat"
        or v2_sha != p5["parent_proof_file_sha256"]
        or v2["status"] != "forcing_sat"
        or proof["shape_class"] != case["shape_class"]
        or proof["source_lattice"] != case["source_lattice"]
    ):
        raise ValueError("cold novel paired proof chain differs")
    pairing, lines, pool = independent_paired_geometry(
        v2["source_row"], v2["screen_schema"]
    )
    if pairing != proof["pairing"] or pairing != case["pairing"]:
        raise ValueError("cold novel paired geometry identity differs")
    clauses, by_type = validate_novel_clauses(proof["novel_clauses"], types, pool)
    if (
        proof["novel_clauses_by_type"] != by_type
        or case["novel_clauses"] != len(clauses)
        or case["novel_clauses_by_type"] != by_type
        or proof["separation_rounds"] != case["separation_rounds"]
    ):
        raise ValueError("cold novel paired clause totals differ")
    variables = {mask: z3.Bool(f"cold_{mask}") for mask in pool}
    formulas = {}
    for index, line in enumerate(lines):
        formulas[f"L{index}"] = z3.Or([variables[mask] for mask in line])
    for prefix, rows in (
        ("P", v2["pair_forks"]),
        ("Q", [row["targets"] for row in v2["forcing_embeddings"]]),
        ("D", [row[1] for row in p5["depth5_embeddings"]]),
        ("S", [row[1] for row in p6["depth6_clauses"]]),
        ("T", [row[1] for row in d7["depth7_clauses"]]),
        ("N", clauses),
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
            or any(set(row[1]) <= selected_set for row in d7["depth7_clauses"])
        ):
            raise ValueError("cold novel paired model violates a parent clause")
        for type_row in types:
            if independent_embeddings(selected, tuple(type_row["abstract_targets"])):
                raise ValueError("cold novel paired model contains a novel type")

    core_size = finish_status(proof, formulas, check_selected)
    if case["unsat_core_clauses"] != core_size:
        raise ValueError("cold novel paired core total differs")
    return {
        "name": case["name"],
        "domain": "paired",
        "status": proof["status"],
        "novel_clauses": len(clauses),
        "unsat_core_clauses": core_size,
    }


def audit_triple(task):
    case, parent_case, source_row, roots, screen_root_text, types = task
    d7_root, t6_root = map(Path, roots)
    screen_root = Path(screen_root_text)
    proof, proof_sha = read_record(
        screen_root / case["proof_file"], case["proof_file_sha256"]
    )
    d7, d7_sha = read_record(
        d7_root / proof["parent_proof_file"], proof["parent_proof_file_sha256"]
    )
    t6, t6_sha = read_record(
        t6_root / d7["parent_proof_file"], d7["parent_proof_file_sha256"]
    )
    if (
        proof.get("schema") != "connectplay-novel-structural-forcing-proof-v1"
        or proof["domain"] != "triple"
        or proof_sha != case["proof_file_sha256"]
        or proof["parent_name"] != parent_case["name"]
        or d7_sha != parent_case["proof_file_sha256"]
        or d7["status"] != "depth7_sat"
        or t6_sha != d7["parent_proof_file_sha256"]
        or t6["status"] != "depth6_sat"
        or proof["parent_sequence"] != parent_case["parent_sequence"]
        or proof["shape_class"] != case["shape_class"]
        or proof["source_lattice"] != case["source_lattice"]
        or proof["triple_subgroup"] != case["triple_subgroup"]
        or proof["triple_subgroup_mod3_kernel"]
        != case["triple_subgroup_mod3_kernel"]
    ):
        raise ValueError("cold novel triple proof chain differs")
    lines, pool = independent_triple_geometry(source_row)
    pairs = tuple(
        (left, right)
        for left, right in combinations(
            (mask for mask in pool if mask.bit_count() == 2), 2
        )
        if left & right
    )
    clauses, by_type = validate_novel_clauses(proof["novel_clauses"], types, pool)
    if (
        proof["novel_clauses_by_type"] != by_type
        or case["novel_clauses"] != len(clauses)
        or case["novel_clauses_by_type"] != by_type
        or proof["separation_rounds"] != case["separation_rounds"]
    ):
        raise ValueError("cold novel triple clause totals differ")
    variables = {mask: z3.Bool(f"cold_{mask}") for mask in pool}
    formulas = {}
    for index, line in enumerate(lines):
        formulas[f"L{index}"] = z3.Or([variables[mask] for mask in line])
    for index, pair in enumerate(pairs):
        formulas[f"P{index}"] = z3.Or(
            [z3.Not(variables[mask]) for mask in pair]
        )
    for prefix, rows in (
        ("B", [row[1] for row in t6["forcing_clauses"]]),
        ("T", [row[1] for row in d7["depth7_clauses"]]),
        ("N", clauses),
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
            or any(set(row[1]) <= selected_set for row in t6["forcing_clauses"])
            or any(set(row[1]) <= selected_set for row in d7["depth7_clauses"])
        ):
            raise ValueError("cold novel triple model violates a parent clause")
        for type_row in types:
            if independent_embeddings(selected, tuple(type_row["abstract_targets"])):
                raise ValueError("cold novel triple model contains a novel type")

    core_size = finish_status(proof, formulas, check_selected)
    if case["unsat_core_clauses"] != core_size:
        raise ValueError("cold novel triple core total differs")
    return {
        "name": case["name"],
        "domain": "triple",
        "status": proof["status"],
        "novel_clauses": len(clauses),
        "unsat_core_clauses": core_size,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("a new audit directory and 1..16 workers are required")
    screen_root = args.proofs.resolve(strict=True)
    manifest, manifest_sha = read_record(screen_root / "manifest.json")
    if (
        manifest.get("schema")
        != "connectplay-novel-structural-forcing-manifest-v1"
        or manifest.get("domain_input_counts") != {"paired": 61, "triple": 174}
        or manifest.get("input_cases") != 235
        or len(manifest.get("cases", [])) != 235
    ):
        raise ValueError("cold novel screen manifest scope differs")
    parent_path = ROOT / manifest["parent_manifest"]
    parent, parent_sha = read_record(parent_path, manifest["parent_manifest_sha256"])
    parent_audit, parent_audit_sha = read_record(
        ROOT / manifest["parent_audit"], manifest["parent_audit_sha256"]
    )
    library_path = ROOT / manifest["library_manifest"]
    library, library_sha = read_record(
        library_path, manifest["library_manifest_sha256"]
    )
    library_audit, library_audit_sha = read_record(
        ROOT / manifest["library_audit"], manifest["library_audit_sha256"]
    )
    catalog, catalog_sha = read_record(
        ROOT / manifest["types_file"], manifest["types_file_sha256"]
    )
    if (
        parent_sha != manifest["parent_manifest_sha256"]
        or parent_audit_sha != manifest["parent_audit_sha256"]
        or parent_audit.get("verified") is not True
        or parent_audit.get("proof_manifest_sha256") != parent_sha
        or library_sha != manifest["library_manifest_sha256"]
        or library_audit_sha != manifest["library_audit_sha256"]
        or library_audit.get("verified") is not True
        or library_audit.get("proof_manifest_sha256") != library_sha
        or catalog_sha != manifest["types_file_sha256"]
        or library.get("forcing_types") != 267
        or len(catalog.get("types", [])) != 267
    ):
        raise ValueError("cold novel screen dependency binding differs")
    types = [
        {
            "type_id": row["type_id"],
            "target_count": row["target_count"],
            "abstract_targets": row["abstract_targets"],
        }
        for row in catalog["types"]
    ]

    p6_path = ROOT / parent["paired_parent_manifest"]
    p6, _ = read_record(p6_path, parent["paired_parent_manifest_sha256"])
    p5_path = ROOT / p6["parent_manifest"]
    p5, _ = read_record(p5_path, p6["parent_manifest_sha256"])
    v2_path = ROOT / p5["parent_manifest"]
    _v2, _ = read_record(v2_path, p5["parent_manifest_sha256"])
    t6_path = ROOT / parent["triple_parent_manifest"]
    t6, _ = read_record(t6_path, parent["triple_parent_manifest_sha256"])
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
    parent_cases = {case["name"]: case for case in parent["cases"]}
    if (
        len(parent_cases) != 235
        or any(case["status"] != "depth7_sat" for case in parent_cases.values())
    ):
        raise ValueError("cold novel parent survivor set differs")

    paired_tasks = []
    triple_tasks = []
    for case in manifest["cases"]:
        parent_case = parent_cases.get(case["parent_name"])
        if parent_case is None:
            raise ValueError("cold novel case parent differs")
        if case["domain"] == "paired":
            paired_tasks.append(
                (
                    case,
                    parent_case,
                    (
                        str(parent_path.parent),
                        str(p6_path.parent),
                        str(p5_path.parent),
                        str(v2_path.parent),
                    ),
                    str(screen_root),
                    types,
                )
            )
        elif case["domain"] == "triple":
            triple_tasks.append(
                (
                    case,
                    parent_case,
                    source_rows[parent_case["parent_sequence"] - 1],
                    (str(parent_path.parent), str(t6_path.parent)),
                    str(screen_root),
                    types,
                )
            )
        else:
            raise ValueError("cold novel screen domain differs")
    if len(paired_tasks) != 61 or len(triple_tasks) != 174:
        raise ValueError("cold novel domain case totals differ")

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
        or sum(row["novel_clauses"] for row in audited)
        != manifest["novel_clauses"]
    ):
        raise ValueError("cold novel audited totals differ")
    args.output.mkdir(parents=True)
    audit = {
        "schema": "connectplay-novel-structural-forcing-audit-v1",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        "parent_manifest_sha256": parent_sha,
        "library_manifest_sha256": library_sha,
        "library_audit_sha256": library_audit_sha,
        "types_file_sha256": catalog_sha,
        "forcing_types": len(types),
        "domain_status_counts": domain_counts,
        "novel_clauses": manifest["novel_clauses"],
        "cases": audited,
        "current_auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "UNSAT is a strict structural exclusion. SAT is only a "
        "model of this finite forcing relaxation and is not an exact LocalGame result.",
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
