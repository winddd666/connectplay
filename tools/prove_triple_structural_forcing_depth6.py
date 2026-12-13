"""Refine the 36-cell structural survivors with six-target forcing types."""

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
from connectplay.short_forcing import enumerate_embeddings, verify_forcing_tree
from tools.explore_triple_structural_forcing import reconstruct_case

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PARENT = (
    ROOT / "certificates/defense-triple-structural-forcing-v1/"
    "exploratory-screen-v1/screen.json"
)
DEFAULT_PARENT_AUDIT = (
    ROOT / "certificates/defense-triple-structural-forcing-v1/"
    "independent-audit-v1/audit.json"
)
DEFAULT_DEPTH6 = (
    ROOT / "certificates/defense-paired-structural-forcing-depth6-v1/proofs-v2"
)
DEFAULT_DEPTH6_AUDIT = (
    ROOT / "certificates/defense-paired-structural-forcing-depth6-v1/"
    "independent-audit-v1/audit.json"
)


def read_type_bundle(source):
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
        raise ValueError("triple depth6 parent type bundle differs")
    return catalog["types"]


def solve_case(task):
    sequence, parent_case, source_row, types, output_text = task
    output = Path(output_text)
    lines, pool = reconstruct_case(source_row)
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
    seen = set()
    rounds = 0
    model_targets = None
    while True:
        verdict = solver.check()
        if verdict == z3.unsat:
            status = "depth6_unsat"
            core = sorted(str(label) for label in solver.unsat_core())
            break
        if verdict != z3.sat:
            raise ValueError(f"triple depth6 solver returned {verdict}")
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
                if key not in seen:
                    seen.add(key)
                    new_rows.append((type_index, family))
        if not new_rows:
            status = "depth6_sat"
            core = None
            model_targets = list(selected)
            break
        new_rows.sort()
        for type_index, family in new_rows:
            label = f"F{len(discovered)}"
            discovered.append([type_index, list(family)])
            solver.assert_and_track(
                z3.Or([z3.Not(variables[mask]) for mask in family]),
                z3.Bool(label),
            )
    by_type = Counter(types[index]["type_id"] for index, _ in discovered)
    proof = {
        "schema": "connectplay-triple-structural-forcing-depth6-proof-v1",
        "parent_sequence": parent_case["sequence"],
        "shape_class": parent_case["shape_class"],
        "source_lattice": parent_case["source_lattice"],
        "triple_subgroup": parent_case["triple_subgroup"],
        "triple_subgroup_mod3_kernel": parent_case[
            "triple_subgroup_mod3_kernel"
        ],
        "unique_line_classes": len(lines),
        "target_variables": len(pool),
        "pair_forks": len(pairs),
        "forcing_clauses": discovered,
        "forcing_clauses_by_type": dict(sorted(by_type.items())),
        "separation_rounds": rounds,
        "status": status,
        "unsat_core": core,
        "model_targets": model_targets,
        "compact_clause_semantics": "[combined type index, sorted target masks]",
    }
    name = f"depth6-{sequence:03d}-parent-{parent_case['sequence']:03d}"
    path = output / f"{name}.json.gz"
    proof_sha = write_record(path, proof)
    return {
        "name": name,
        "parent_sequence": parent_case["sequence"],
        "shape_class": parent_case["shape_class"],
        "source_lattice": parent_case["source_lattice"],
        "triple_subgroup": parent_case["triple_subgroup"],
        "triple_subgroup_mod3_kernel": parent_case[
            "triple_subgroup_mod3_kernel"
        ],
        "status": status,
        "forcing_clauses": len(discovered),
        "forcing_clauses_by_type": dict(sorted(by_type.items())),
        "separation_rounds": rounds,
        "unsat_core_clauses": None if core is None else len(core),
        "proof_file": path.name,
        "proof_file_sha256": proof_sha,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", type=Path, default=DEFAULT_PARENT)
    parser.add_argument("--parent-audit", type=Path, default=DEFAULT_PARENT_AUDIT)
    parser.add_argument("--depth6", type=Path, default=DEFAULT_DEPTH6)
    parser.add_argument("--depth6-audit", type=Path, default=DEFAULT_DEPTH6_AUDIT)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("a new output directory and 1..16 workers are required")
    parent_path = args.parent.resolve(strict=True)
    parent, parent_sha = read_record(parent_path)
    parent_audit_path = args.parent_audit.resolve(strict=True)
    parent_audit, parent_audit_sha = read_record(parent_audit_path)
    if (
        parent.get("schema")
        != "connectplay-triple-structural-forcing-exploration-v1"
        or parent.get("status_counts")
        != {"structural_sat": 185, "structural_unsat": 285}
        or parent_audit.get("verified") is not True
        or parent_audit.get("screen_sha256") != parent_sha
    ):
        raise ValueError("triple depth6 parent proof/audit identity differs")
    source, source_sha = read_record(
        ROOT / parent["screen"], parent["screen_sha256"]
    )
    source_rows = [
        row
        for row in source["rows"]
        if row["skeleton"]["status"] == "pair_skeleton_sat"
    ]
    if source_sha != parent["screen_sha256"] or len(source_rows) != 470:
        raise ValueError("triple depth6 source screen differs")

    types = []
    for bundle in parent["type_bundles"]:
        types.extend(read_type_bundle(bundle))
    depth6_root = args.depth6.resolve(strict=True)
    depth6, depth6_sha = read_record(depth6_root / "manifest.json")
    depth6_audit_path = args.depth6_audit.resolve(strict=True)
    depth6_audit, depth6_audit_sha = read_record(depth6_audit_path)
    if (
        depth6.get("schema")
        != "connectplay-paired-structural-forcing-depth6-manifest-v1"
        or depth6_audit.get("verified") is not True
        or depth6_audit.get("proof_manifest_sha256") != depth6_sha
    ):
        raise ValueError("triple depth6 forcing catalog lacks its cold audit")
    depth6_catalog, depth6_catalog_sha = read_record(
        depth6_root / depth6["types_file"], depth6["types_file_sha256"]
    )
    types.extend(depth6_catalog["types"])
    if Counter(row["target_count"] for row in types) != {3: 2, 4: 3, 5: 10, 6: 17}:
        raise ValueError("triple depth6 combined type scope differs")
    for row in types:
        nodes = verify_forcing_tree(
            36,
            tuple(row["abstract_targets"]),
            row["maker_moves"],
            row["forcing_tree"],
        )
        if nodes != row["forcing_tree_nodes"]:
            raise ValueError("triple depth6 tree does not replay on 36 cells")
    compact_types = [
        {
            "type_id": row["type_id"],
            "target_count": row["target_count"],
            "abstract_targets": row["abstract_targets"],
        }
        for row in types
    ]
    survivors = [
        case for case in parent["cases"] if case["status"] == "structural_sat"
    ]
    if len(survivors) != 185:
        raise ValueError("triple depth6 parent survivor count differs")
    args.output.mkdir(parents=True)
    tasks = [
        (
            index,
            case,
            source_rows[case["sequence"] - 1],
            compact_types,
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
    subgroup_counts = {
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
    }
    manifest = {
        "schema": "connectplay-triple-structural-forcing-depth6-manifest-v1",
        "scope": "the 185 short-forcing triple-tile survivors only",
        "parent_screen": str(parent_path.relative_to(ROOT)),
        "parent_screen_sha256": parent_sha,
        "parent_audit": str(parent_audit_path.relative_to(ROOT)),
        "parent_audit_sha256": parent_audit_sha,
        "depth6_catalog_manifest": str(
            (depth6_root / "manifest.json").relative_to(ROOT)
        ),
        "depth6_catalog_manifest_sha256": depth6_sha,
        "depth6_catalog_audit": str(depth6_audit_path.relative_to(ROOT)),
        "depth6_catalog_audit_sha256": depth6_audit_sha,
        "depth6_types_file": str(
            (depth6_root / depth6["types_file"]).relative_to(ROOT)
        ),
        "depth6_types_file_sha256": depth6_catalog_sha,
        "input_cases": len(completed),
        "status_counts": dict(
            sorted(Counter(row["status"] for row in completed).items())
        ),
        "subgroup_status_counts": subgroup_counts,
        "forcing_clauses": sum(row["forcing_clauses"] for row in completed),
        "cases": completed,
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "UNSAT is a strict uniform triple-tile exclusion; SAT remains "
        "a necessary-condition survivor.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "status_counts": manifest["status_counts"],
                "subgroup_status_counts": subgroup_counts,
                "forcing_clauses": manifest["forcing_clauses"],
                "manifest_sha256": manifest_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
