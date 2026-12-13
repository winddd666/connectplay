"""Run one incremental screen case using the audited four-batch forcing library."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from functools import cache
from itertools import combinations, permutations
from pathlib import Path

import z3

from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import atom_counts, enumerate_embeddings
from tools.audit_four_tile_screen import rebuild as rebuild_four
from tools.explore_triple_structural_forcing import reconstruct_case as triple_case
from tools.prove_paired_structural_forcing import reconstruct_case as paired_case

ROOT = Path(__file__).resolve().parents[1]


def add_negative_families(solver, variables, prefix, rows):
    count = 0
    for index, targets in enumerate(rows):
        family = tuple(targets)
        if not family or not set(family) <= set(variables):
            raise ValueError(f"{prefix} family lies outside the target pool")
        solver.assert_and_track(
            z3.Or([z3.Not(variables[mask]) for mask in family]),
            z3.Bool(f"{prefix}{index}"),
        )
        count += 1
    return count


def check_complete_model(solver, variables, selected):
    selected = tuple(selected)
    selected_set = set(selected)
    if len(selected) != len(selected_set) or not selected_set <= set(variables):
        raise ValueError("stored baseline model is not a target-pool subset")
    solver.push()
    solver.add(
        [variables[mask] if mask in selected_set else z3.Not(variables[mask]) for mask in variables]
    )
    verdict = solver.check()
    solver.pop()
    if verdict != z3.sat:
        raise ValueError("stored baseline model violates reconstructed constraints")


@cache
def incidence_orbit(abstract_targets: tuple[int, ...]):
    """All labelled atom vectors of one small type, cached across batch cases."""
    return frozenset(
        bytes(atom_counts(tuple(abstract_targets[index] for index in order)))
        for order in permutations(range(len(abstract_targets)))
    )


def validate_prior_novel_baseline(case, proof, pool, prior_types):
    """Cold-check every stored prior clause and its claimed SAT model."""
    pool_set = set(pool)
    clauses = []
    by_type = Counter()
    seen = set()
    for compact in proof["novel_clauses"]:
        if not isinstance(compact, list) or len(compact) != 2:
            raise ValueError("prior novel compact clause differs")
        type_index, target_list = compact
        if type(type_index) is not int or type_index not in range(len(prior_types)):
            raise ValueError("prior novel type index differs")
        targets = tuple(target_list)
        type_row = prior_types[type_index]
        key = type_index, targets
        if (
            key in seen
            or targets != tuple(sorted(targets))
            or len(set(targets)) != len(targets)
            or len(targets) != type_row["target_count"]
            or not set(targets) <= pool_set
            or bytes(atom_counts(targets))
            not in incidence_orbit(tuple(type_row["abstract_targets"]))
        ):
            raise ValueError("prior novel clause is not an incidence embedding")
        seen.add(key)
        clauses.append(targets)
        by_type[type_row["type_id"]] += 1
    by_type = dict(sorted(by_type.items()))
    if (
        case["novel_clauses"] != len(clauses)
        or case["novel_clauses_by_type"] != by_type
        or proof["novel_clauses_by_type"] != by_type
        or case["separation_rounds"] != proof["separation_rounds"]
        or proof["unsat_core"] is not None
    ):
        raise ValueError("prior novel SAT clause totals differ")
    selected = tuple(proof["model_targets"])
    if len(selected) != len(set(selected)) or not set(selected) <= pool_set:
        raise ValueError("prior novel SAT model identity differs")
    for type_row in prior_types:
        if enumerate_embeddings(selected, tuple(type_row["abstract_targets"])):
            raise ValueError("prior novel SAT model still contains a prior type")
    return clauses


def refine(solver, variables, pool, types):
    """Add every embedding of the first violated type in each SAT model."""
    discovered = []
    seen = set()
    rounds = 0
    model_targets = None
    while True:
        verdict = solver.check()
        if verdict == z3.unsat:
            return (
                discovered,
                rounds,
                "incremental_unsat",
                sorted(str(label) for label in solver.unsat_core()),
                None,
            )
        if verdict != z3.sat:
            raise ValueError(f"incremental structural solver returned {verdict}")
        rounds += 1
        model = solver.model()
        selected = tuple(
            mask
            for mask in pool
            if z3.is_true(model.eval(variables[mask], model_completion=True))
        )
        found = False
        for type_index, type_row in enumerate(types):
            new_rows = []
            for embedding in enumerate_embeddings(
                selected, tuple(type_row["abstract_targets"])
            ):
                key = type_index, tuple(embedding["targets"])
                if key not in seen:
                    seen.add(key)
                    new_rows.append(key)
            if not new_rows:
                continue
            new_rows.sort()
            for row in new_rows:
                _, family = row
                label = f"F{len(discovered)}"
                solver.assert_and_track(
                    z3.Or([z3.Not(variables[mask]) for mask in family]),
                    z3.Bool(label),
                )
                discovered.append([type_index, list(family)])
            found = True
            break
        if not found:
            model_targets = list(selected)
            return discovered, rounds, "incremental_sat", None, model_targets


def paired_solver(task, job):
    roots = job["dependencies"]["roots"]
    baseline_case = task["baseline_case"]
    parent_case = task["parent_case"]
    baseline_root = ROOT / roots["baseline_screen_root"]
    d7_root = ROOT / roots["depth7_root"]
    p6_root = ROOT / roots["paired_depth6_root"]
    p5_root = ROOT / roots["paired_depth5_root"]
    v2_root = ROOT / roots["paired_v2_root"]
    baseline, baseline_sha = read_record(
        baseline_root / baseline_case["proof_file"],
        baseline_case["proof_file_sha256"],
    )
    d7, d7_sha = read_record(
        d7_root / parent_case["proof_file"], parent_case["proof_file_sha256"]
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
        baseline_sha != baseline_case["proof_file_sha256"]
        or baseline.get("schema")
        != "connectplay-novel-structural-forcing-proof-v1"
        or baseline.get("status") != "novel_sat"
        or baseline.get("domain") != "paired"
        or baseline.get("parent_name") != parent_case["name"]
        or baseline.get("parent_proof_file") != parent_case["proof_file"]
        or baseline.get("parent_proof_file_sha256")
        != parent_case["proof_file_sha256"]
        or baseline.get("shape_class") != baseline_case["shape_class"]
        or baseline.get("source_lattice") != baseline_case["source_lattice"]
        or baseline.get("pairing") != baseline_case["pairing"]
        or d7_sha != parent_case["proof_file_sha256"]
        or d7.get("status") != "depth7_sat"
        or p6_sha != d7["parent_proof_file_sha256"]
        or p6.get("status") != "depth6_sat"
        or p5_sha != p6["parent_proof_file_sha256"]
        or p5.get("status") != "depth5_sat"
        or v2_sha != p5["parent_proof_file_sha256"]
        or v2.get("status") != "forcing_sat"
    ):
        raise ValueError("paired incremental parent chain differs")
    pairing, lines, pool = paired_case(v2["source_row"], v2["screen_schema"])
    if pairing != baseline["pairing"] or pairing != baseline_case["pairing"]:
        raise ValueError("paired incremental geometry differs")
    variables = {mask: z3.Bool(f"x_{mask}") for mask in pool}
    solver = z3.Solver()
    solver.set(random_seed=0, unsat_core=True)
    for index, line in enumerate(lines):
        solver.assert_and_track(
            z3.Or([variables[mask] for mask in line]), z3.Bool(f"L{index}")
        )
    prior_clauses = validate_prior_novel_baseline(
        baseline_case, baseline, pool, job["prior_types"]
    )
    baseline_counts = {"coverage": len(lines)}
    for prefix, name, rows in (
        ("P", "pair_forks", v2["pair_forks"]),
        ("Q", "forcing_embeddings", [row["targets"] for row in v2["forcing_embeddings"]]),
        ("D", "depth5_clauses", [row[1] for row in p5["depth5_embeddings"]]),
        ("S", "depth6_clauses", [row[1] for row in p6["depth6_clauses"]]),
        ("T", "depth7_clauses", [row[1] for row in d7["depth7_clauses"]]),
        ("O", "prior_novel_clauses", prior_clauses),
    ):
        baseline_counts[name] = add_negative_families(solver, variables, prefix, rows)
    check_complete_model(solver, variables, baseline["model_targets"])
    return solver, variables, pool, baseline_counts, {
        "baseline_proof": str((baseline_root / baseline_case["proof_file"]).relative_to(ROOT)),
        "baseline_proof_sha256": baseline_sha,
        "parent_proof_sha256": d7_sha,
    }


def triple_solver(task, job):
    roots = job["dependencies"]["roots"]
    baseline_case = task["baseline_case"]
    parent_case = task["parent_case"]
    baseline_root = ROOT / roots["baseline_screen_root"]
    d7_root = ROOT / roots["depth7_root"]
    t6_root = ROOT / roots["triple_depth6_root"]
    baseline, baseline_sha = read_record(
        baseline_root / baseline_case["proof_file"],
        baseline_case["proof_file_sha256"],
    )
    d7, d7_sha = read_record(
        d7_root / parent_case["proof_file"], parent_case["proof_file_sha256"]
    )
    t6, t6_sha = read_record(
        t6_root / d7["parent_proof_file"], d7["parent_proof_file_sha256"]
    )
    if (
        baseline_sha != baseline_case["proof_file_sha256"]
        or baseline.get("schema")
        != "connectplay-novel-structural-forcing-proof-v1"
        or baseline.get("status") != "novel_sat"
        or baseline.get("domain") != "triple"
        or baseline.get("parent_name") != parent_case["name"]
        or baseline.get("parent_proof_file") != parent_case["proof_file"]
        or baseline.get("parent_proof_file_sha256")
        != parent_case["proof_file_sha256"]
        or baseline.get("shape_class") != baseline_case["shape_class"]
        or baseline.get("source_lattice") != baseline_case["source_lattice"]
        or baseline.get("parent_sequence") != parent_case["parent_sequence"]
        or baseline.get("triple_subgroup") != baseline_case["triple_subgroup"]
        or baseline.get("triple_subgroup_mod3_kernel")
        != baseline_case["triple_subgroup_mod3_kernel"]
        or d7_sha != parent_case["proof_file_sha256"]
        or d7.get("status") != "depth7_sat"
        or t6_sha != d7["parent_proof_file_sha256"]
        or t6.get("status") != "depth6_sat"
    ):
        raise ValueError("triple incremental parent chain differs")
    lines, pool = triple_case(task["source_row"])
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
    prior_clauses = validate_prior_novel_baseline(
        baseline_case, baseline, pool, job["prior_types"]
    )
    baseline_counts = {"coverage": len(lines)}
    for prefix, name, rows in (
        ("P", "pair_forks", pairs),
        ("B", "depth6_clauses", [row[1] for row in t6["forcing_clauses"]]),
        ("T", "depth7_clauses", [row[1] for row in d7["depth7_clauses"]]),
        ("O", "prior_novel_clauses", prior_clauses),
    ):
        baseline_counts[name] = add_negative_families(solver, variables, prefix, rows)
    check_complete_model(solver, variables, baseline["model_targets"])
    return solver, variables, pool, baseline_counts, {
        "baseline_proof": str((baseline_root / baseline_case["proof_file"]).relative_to(ROOT)),
        "baseline_proof_sha256": baseline_sha,
        "parent_proof_sha256": d7_sha,
    }


def four_solver(task, _job):
    result_path = ROOT / task["exact_result"]
    result, result_sha = read_record(result_path, task["exact_result_sha256"])
    search = result["search"]
    screen_row = result.get("screen_row")
    if screen_row is None:
        screen_row = result["problem"]["screen_row"]
    result_rank = result.get("rank")
    if result_rank is None:
        result_rank = result["problem"]["rank"]
    _, raw_lines = rebuild_four(screen_row)
    lines = tuple(
        sorted(
            {
                tuple(mask for kind, mask in line if kind == 0)
                for line in raw_lines
            }
        )
    )
    pool = tuple(sorted({mask for line in lines for mask in line}))
    pairs = tuple(
        (left, right)
        for left, right in combinations(
            (mask for mask in pool if mask.bit_count() == 2), 2
        )
        if left & right
    )
    unresolved = search.get("unresolved_selection")
    if (
        result_sha != task["exact_result_sha256"]
        or result_rank != task["rank"]
        or search.get("status") != task["exact_status"]
        or search.get("status") not in ("unknown_template_time", "unknown_local_budget")
        or not isinstance(unresolved, dict)
        or set(unresolved) != {"0"}
        or len(lines) != screen_row["skeleton"]["unique_line_classes"]
        or len(pool) != screen_row["skeleton"]["target_variables"]
    ):
        raise ValueError("four-tile exact residual identity differs")
    variables = {mask: z3.Bool(f"x_{mask}") for mask in pool}
    solver = z3.Solver()
    solver.set(random_seed=0, unsat_core=True)
    for index, line in enumerate(lines):
        solver.assert_and_track(
            z3.Or([variables[mask] for mask in line]), z3.Bool(f"L{index}")
        )
    baseline_counts = {"coverage": len(lines)}
    baseline_counts["pair_forks"] = add_negative_families(
        solver, variables, "P", pairs
    )
    baseline_counts["exact_local_game_cores"] = add_negative_families(
        solver, variables, "E", [core["targets"] for core in search["cores"]]
    )
    # A template/local limit may be raised after a newly learned core was added.
    # In that case block_search preserves the previous iteration's selection as
    # diagnostic state, so unresolved_selection is not guaranteed to model the
    # final accumulated solver.  Cold-check the persisted cores and obtain a
    # fresh model in refine() instead.
    if solver.check() != z3.sat:
        raise ValueError("four-tile exact residual is no longer satisfiable")
    return solver, variables, pool, baseline_counts, {
        "exact_result": task["exact_result"],
        "exact_result_sha256": result_sha,
        "rank": task["rank"],
        "exact_status": search["status"],
    }


def run_case(job_path: Path, output: Path, job_expected_sha: str, task_index: int):
    if output.exists() or not output.parent.is_dir():
        raise ValueError("output must be new below an existing directory")
    job, job_sha = read_record(job_path.resolve(strict=True), job_expected_sha)
    if (
        job.get("schema") != "connectplay-four-batch-incremental-screen-job-v2"
        or job_sha != job_expected_sha
        or not 0 <= task_index < len(job.get("tasks", []))
    ):
        raise ValueError("incremental screen job identity differs")
    task = job["tasks"][task_index]
    builders = {"paired": paired_solver, "triple": triple_solver, "four": four_solver}
    if task.get("domain") not in builders:
        raise ValueError("incremental screen task domain differs")
    solver, variables, pool, baseline_counts, source = builders[task["domain"]](
        task, job
    )
    discovered, rounds, status, core, model_targets = refine(
        solver, variables, pool, job["types"]
    )
    by_type = Counter(job["types"][index]["type_id"] for index, _ in discovered)
    proof = {
        "schema": "connectplay-four-batch-incremental-screen-proof-v2",
        "domain": task["domain"],
        "name": task["name"],
        "task_index": task_index,
        "job_sha256": job_sha,
        "source": source,
        "baseline_clause_counts": baseline_counts,
        "new_clauses": discovered,
        "new_clauses_by_type": dict(sorted(by_type.items())),
        "separation_rounds": rounds,
        "status": status,
        "unsat_core": core,
        "model_targets": model_targets,
        "compact_clause_semantics": "[new type index, sorted target masks]",
        "baseline_validation": "paired/triple prior clauses were individually "
        "checked as audited 267-library embeddings and the stored type-free SAT "
        "model was independently verified",
    }
    proof_sha = write_record(output, proof)
    return {
        "domain": task["domain"],
        "name": task["name"],
        "task_index": task_index,
        "status": status,
        "new_clauses": len(discovered),
        "separation_rounds": rounds,
        "proof": output.name,
        "proof_sha256": proof_sha,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--job-sha256", required=True)
    parser.add_argument("--task-index", type=int, required=True)
    args = parser.parse_args()
    row = run_case(args.job, args.output, args.job_sha256, args.task_index)
    print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
