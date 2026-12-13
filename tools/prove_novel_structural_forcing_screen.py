"""Screen paired and triple survivors with the audited 267-type novel library."""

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
from connectplay.short_forcing import enumerate_embeddings
from tools.explore_triple_structural_forcing import reconstruct_case as triple_case
from tools.prove_paired_structural_forcing import reconstruct_case

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PARENT = ROOT / "certificates/defense-structural-forcing-depth7-v1/proofs-v1"
DEFAULT_PARENT_AUDIT = (
    ROOT / "certificates/defense-structural-forcing-depth7-v1/"
    "independent-audit-v1/audit.json"
)
DEFAULT_LIBRARY = ROOT / "certificates/defense-novel-structural-forcing-v1/proofs-v1"
DEFAULT_LIBRARY_AUDIT = (
    ROOT / "certificates/defense-novel-structural-forcing-v1/"
    "independent-audit-v1/audit.json"
)


def refine(solver, variables, pool, types):
    discovered = []
    seen = set()
    rounds = 0
    model_targets = None
    while True:
        verdict = solver.check()
        if verdict == z3.unsat:
            status = "novel_unsat"
            core = sorted(str(label) for label in solver.unsat_core())
            break
        if verdict != z3.sat:
            raise ValueError(f"novel structural solver returned {verdict}")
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
            status = "novel_sat"
            core = None
            model_targets = list(selected)
            break
        new_rows.sort()
        for type_index, family in new_rows:
            label = f"N{len(discovered)}"
            discovered.append([type_index, list(family)])
            solver.assert_and_track(
                z3.Or([z3.Not(variables[mask]) for mask in family]),
                z3.Bool(label),
            )
    return discovered, rounds, status, core, model_targets


def write_case(sequence, domain, case, parent_sha, types, result, output):
    discovered, rounds, status, core, model_targets = result
    by_type = Counter(types[index]["type_id"] for index, _ in discovered)
    proof = {
        "schema": "connectplay-novel-structural-forcing-proof-v1",
        "domain": domain,
        "parent_name": case["name"],
        "parent_proof_file": case["proof_file"],
        "parent_proof_file_sha256": parent_sha,
        "shape_class": case["shape_class"],
        "source_lattice": case["source_lattice"],
        "novel_clauses": discovered,
        "novel_clauses_by_type": dict(sorted(by_type.items())),
        "separation_rounds": rounds,
        "status": status,
        "unsat_core": core,
        "model_targets": model_targets,
        "compact_clause_semantics": "[novel type index, sorted target masks]",
    }
    if domain == "paired":
        proof["pairing"] = case["pairing"]
    else:
        proof["parent_sequence"] = case["parent_sequence"]
        proof["triple_subgroup"] = case["triple_subgroup"]
        proof["triple_subgroup_mod3_kernel"] = case[
            "triple_subgroup_mod3_kernel"
        ]
    name = f"novel-{sequence:03d}-{domain}-{case['name']}"
    path = output / f"{name}.json.gz"
    proof_sha = write_record(path, proof)
    row = {
        "name": name,
        "domain": domain,
        "parent_name": case["name"],
        "shape_class": case["shape_class"],
        "source_lattice": case["source_lattice"],
        "status": status,
        "novel_clauses": len(discovered),
        "novel_clauses_by_type": dict(sorted(by_type.items())),
        "separation_rounds": rounds,
        "unsat_core_clauses": None if core is None else len(core),
        "proof_file": path.name,
        "proof_file_sha256": proof_sha,
    }
    if domain == "paired":
        row["screen_schema"] = case["screen_schema"]
        row["pairing"] = case["pairing"]
    else:
        row["parent_sequence"] = case["parent_sequence"]
        row["triple_subgroup"] = case["triple_subgroup"]
        row["triple_subgroup_mod3_kernel"] = case[
            "triple_subgroup_mod3_kernel"
        ]
    return row


def solve_paired(task):
    sequence, case, roots, types, output_text = task
    d7_root, p6_root, p5_root, v2_root = map(Path, roots)
    output = Path(output_text)
    d7, d7_sha = read_record(d7_root / case["proof_file"], case["proof_file_sha256"])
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
        d7["status"] != "depth7_sat"
        or d7_sha != case["proof_file_sha256"]
        or p6_sha != d7["parent_proof_file_sha256"]
        or p6["status"] != "depth6_sat"
        or p5_sha != p6["parent_proof_file_sha256"]
        or p5["status"] != "depth5_sat"
        or v2_sha != p5["parent_proof_file_sha256"]
        or v2["status"] != "forcing_sat"
    ):
        raise ValueError("novel paired parent chain differs")
    _, lines, pool = reconstruct_case(v2["source_row"], v2["screen_schema"])
    variables = {mask: z3.Bool(f"x_{mask}") for mask in pool}
    solver = z3.Solver()
    solver.set(random_seed=0, unsat_core=True)
    for index, line in enumerate(lines):
        solver.assert_and_track(
            z3.Or([variables[mask] for mask in line]), z3.Bool(f"L{index}")
        )
    for prefix, rows in (
        ("P", v2["pair_forks"]),
        ("Q", [row["targets"] for row in v2["forcing_embeddings"]]),
        ("D", [row[1] for row in p5["depth5_embeddings"]]),
        ("S", [row[1] for row in p6["depth6_clauses"]]),
        ("T", [row[1] for row in d7["depth7_clauses"]]),
    ):
        for index, targets in enumerate(rows):
            solver.assert_and_track(
                z3.Or([z3.Not(variables[mask]) for mask in targets]),
                z3.Bool(f"{prefix}{index}"),
            )
    result = refine(solver, variables, pool, types)
    return write_case(sequence, "paired", case, d7_sha, types, result, output)


def solve_triple(task):
    sequence, case, roots, source_row, types, output_text = task
    d7_root, t6_root = map(Path, roots)
    output = Path(output_text)
    d7, d7_sha = read_record(d7_root / case["proof_file"], case["proof_file_sha256"])
    t6, t6_sha = read_record(
        t6_root / d7["parent_proof_file"], d7["parent_proof_file_sha256"]
    )
    if (
        d7["status"] != "depth7_sat"
        or d7_sha != case["proof_file_sha256"]
        or t6_sha != d7["parent_proof_file_sha256"]
        or t6["status"] != "depth6_sat"
    ):
        raise ValueError("novel triple parent chain differs")
    lines, pool = triple_case(source_row)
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
    for prefix, rows in (
        ("P", pairs),
        ("B", [row[1] for row in t6["forcing_clauses"]]),
        ("T", [row[1] for row in d7["depth7_clauses"]]),
    ):
        for index, targets in enumerate(rows):
            solver.assert_and_track(
                z3.Or([z3.Not(variables[mask]) for mask in targets]),
                z3.Bool(f"{prefix}{index}"),
            )
    result = refine(solver, variables, pool, types)
    return write_case(sequence, "triple", case, d7_sha, types, result, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", type=Path, default=DEFAULT_PARENT)
    parser.add_argument("--parent-audit", type=Path, default=DEFAULT_PARENT_AUDIT)
    parser.add_argument("--library", type=Path, default=DEFAULT_LIBRARY)
    parser.add_argument("--library-audit", type=Path, default=DEFAULT_LIBRARY_AUDIT)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("a new output directory and 1..16 workers are required")
    parent_root = args.parent.resolve(strict=True)
    parent, parent_sha = read_record(parent_root / "manifest.json")
    parent_audit_path = args.parent_audit.resolve(strict=True)
    parent_audit, parent_audit_sha = read_record(parent_audit_path)
    library_root = args.library.resolve(strict=True)
    library, library_sha = read_record(library_root / "manifest.json")
    library_audit_path = args.library_audit.resolve(strict=True)
    library_audit, library_audit_sha = read_record(library_audit_path)
    if (
        parent.get("domain_status_counts")
        != {"paired": {"depth7_sat": 61}, "triple": {"depth7_sat": 174}}
        or parent_audit.get("verified") is not True
        or parent_audit.get("proof_manifest_sha256") != parent_sha
        or library.get("forcing_types") != 267
        or library_audit.get("verified") is not True
        or library_audit.get("proof_manifest_sha256") != library_sha
    ):
        raise ValueError("novel structural parent/library audit identities differ")
    catalog, catalog_sha = read_record(
        library_root / library["types_file"], library["types_file_sha256"]
    )
    types = catalog["types"]
    if len(types) != 267:
        raise ValueError("novel structural type count differs")
    compact_types = [
        {
            "type_id": row["type_id"],
            "target_count": row["target_count"],
            "abstract_targets": row["abstract_targets"],
        }
        for row in types
    ]
    args.output.mkdir(parents=True)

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
    paired_cases = [case for case in parent["cases"] if case["domain"] == "paired"]
    triple_cases = [case for case in parent["cases"] if case["domain"] == "triple"]
    if len(paired_cases) != 61 or len(triple_cases) != 174:
        raise ValueError("novel structural input counts differ")
    paired_tasks = [
        (
            index,
            case,
            (
                str(parent_root),
                str(p6_path.parent),
                str(p5_path.parent),
                str(v2_path.parent),
            ),
            compact_types,
            str(args.output),
        )
        for index, case in enumerate(paired_cases, 1)
    ]
    triple_tasks = [
        (
            len(paired_tasks) + index,
            case,
            (str(parent_root), str(t6_path.parent)),
            source_rows[case["parent_sequence"] - 1],
            compact_types,
            str(args.output),
        )
        for index, case in enumerate(triple_cases, 1)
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
        "schema": "connectplay-novel-structural-forcing-manifest-v1",
        "scope": "all 61 paired and 174 triple old-seven-type survivors",
        "parent_manifest": str((parent_root / "manifest.json").relative_to(ROOT)),
        "parent_manifest_sha256": parent_sha,
        "parent_audit": str(parent_audit_path.relative_to(ROOT)),
        "parent_audit_sha256": parent_audit_sha,
        "library_manifest": str((library_root / "manifest.json").relative_to(ROOT)),
        "library_manifest_sha256": library_sha,
        "library_audit": str(library_audit_path.relative_to(ROOT)),
        "library_audit_sha256": library_audit_sha,
        "types_file": str(
            (library_root / library["types_file"]).relative_to(ROOT)
        ),
        "types_file_sha256": catalog_sha,
        "input_cases": len(completed),
        "domain_input_counts": {"paired": 61, "triple": 174},
        "domain_status_counts": domain_counts,
        "novel_clauses": sum(row["novel_clauses"] for row in completed),
        "cases": completed,
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "UNSAT is a strict exclusion. SAT is only a structural "
        "survivor and is distinct from an exact LocalGame UNKNOWN result.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "domain_status_counts": domain_counts,
                "novel_clauses": manifest["novel_clauses"],
                "manifest_sha256": manifest_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
