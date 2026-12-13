"""Independently rebuild and check the five-tile shape-2302 obstruction."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import z3

from connectplay.block_search import LocalGame, replay_search_certificate
from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_cover import verify_lattice_search_result

ROOT = Path(__file__).resolve().parents[1]
CELLS = (
    (0, 1), (0, 2), (0, 3), (1, 0), (1, 1), (1, 2),
    (1, 3), (2, 1), (2, 2), (2, 3), (2, 4), (3, 2),
)
LATTICE = (6, 3, 2)
PATCH = ((0, 2), (0, 3), (1, 0), (1, 1), (1, 2))
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def residue(point, lattice):
    a, b, c = lattice
    n = point[1] // c
    return (point[0] - b * n) % a, point[1] % c


def independent_geometry():
    representatives = {residue(cell, LATTICE): (index, cell)
                       for index, cell in enumerate(CELLS)}
    if len(representatives) != 12:
        raise ValueError("shape is not an index-12 lattice transversal")
    a, b, c = LATTICE

    def owner(point):
        index, cell = representatives[residue(point, LATTICE)]
        dy = point[1] - cell[1]
        if dy % c:
            raise ValueError("independent owner vertical coordinate differs")
        n = dy // c
        dx = point[0] - cell[0] - b * n
        if dx % a:
            raise ValueError("independent owner horizontal coordinate differs")
        m = dx // a
        return (m, n), index

    templates = []
    local_masks = set()
    for direction_index, (dx, dy) in enumerate(DIRECTIONS):
        for start in CELLS:
            parts = {}
            for offset in range(7):
                tile, index = owner((start[0] + offset * dx,
                                     start[1] + offset * dy))
                parts[tile] = parts.get(tile, 0) | 1 << index
            template = tuple(sorted((tile, mask) for tile, mask in parts.items()
                                    if mask.bit_count() >= 2))
            if not template:
                raise ValueError("a seven-cell line has no protectable intersection")
            templates.append((direction_index, template))
            local_masks.update(mask for _, mask in template)
    patch = set(PATCH)
    kind_of = {tile: tile[0] * 4 + tile[1] for tile in PATCH}
    by_direction = [set() for _ in DIRECTIONS]
    for direction_index, template in templates:
        for source_tile, _ in template:
            for destination in PATCH:
                delta = (destination[0] - source_tile[0],
                         destination[1] - source_tile[1])
                translated = tuple(
                    ((tile[0] + delta[0], tile[1] + delta[1]), mask)
                    for tile, mask in template
                )
                if all(tile in patch for tile, _ in translated):
                    by_direction[direction_index].add(tuple(sorted(
                        (kind_of[tile], mask) for tile, mask in translated
                    )))
    lines = sorted(set().union(*by_direction))
    pool = sorted({item for line in lines for item in line})
    normalized_templates = set()
    for _, template in templates:
        origin = template[0][0]
        normalized_templates.add(tuple(
            ((tile[0] - origin[0], tile[1] - origin[1]), mask)
            for tile, mask in template
        ))
    if (len(templates) != 48 or len(normalized_templates) != 39
            or len(local_masks) != 41 or [len(rows) for rows in by_direction]
            != [14, 27, 18, 8] or len(lines) != 67 or len(pool) != 96):
        raise ValueError({
            "raw_templates": len(templates),
            "unique_templates": len(normalized_templates),
            "local_masks": len(local_masks),
            "coverage_by_direction": [len(rows) for rows in by_direction],
            "lines": len(lines),
            "pool": len(pool),
        })
    return templates, normalized_templates, local_masks, by_direction, lines, pool


def simplify(clauses, literal):
    reduced = []
    for clause in clauses:
        if literal in clause:
            continue
        row = tuple(item for item in clause if item != -literal)
        if not row:
            return None
        reduced.append(row)
    return tuple(reduced)


def dpll(clauses, memo, stats):
    stats["nodes"] += 1
    while True:
        if not clauses:
            return True
        unit = next((clause[0] for clause in clauses if len(clause) == 1), None)
        if unit is None:
            break
        clauses = simplify(clauses, unit)
        if clauses is None:
            return False
    key = tuple(sorted(clauses))
    if key in memo:
        stats["memo_hits"] += 1
        return memo[key]
    counts = Counter(abs(literal) for clause in clauses for literal in clause)
    variable = max(counts, key=counts.get)
    answer = False
    for literal in (variable, -variable):
        branch = simplify(clauses, literal)
        if branch is not None and dpll(branch, memo, stats):
            answer = True
            break
    memo[key] = answer
    return answer


def hnf_witnesses():
    witnesses = []
    for a in range(1, 13):
        if 12 % a:
            continue
        c = 12 // a
        for b in range(a):
            lattice = (a, b, c)
            if len({residue(cell, lattice) for cell in CELLS}) == 12:
                witnesses.append(lattice)
    return witnesses


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deployment", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    source = (args.deployment / "source").resolve(strict=True)
    run = args.run.resolve(strict=True)
    source_manifest_path = source / "source-manifest.json"
    source_manifest = json.loads(source_manifest_path.read_text())
    if any(digest(source / name) != expected
           for name, expected in source_manifest.items()):
        raise ValueError("frozen source differs")
    prepared_path = source / "prepared/manifest.json"
    prepared, prepared_sha = read_record(prepared_path)
    rows = {row["name"]: row for row in prepared["cases"]}
    row = rows["patch-five"]
    batch_path = run / "batch-summary.json"
    batch = json.loads(batch_path.read_text())
    lifecycles = {item["case"]: item for item in batch["results"]}
    lifecycle = lifecycles["patch-five"]
    if (set(lifecycles) != set(rows) or not batch["all_exit_zero"]
            or not batch["all_children_reaped"] or not batch["no_hard_timeouts"]
            or not batch["source_unchanged"] or lifecycle["exit_code"]
            or lifecycle["hard_timeout"] or not lifecycle["direct_child_reaped"]):
        raise ValueError("remote batch lifecycle differs")
    case = run / "patch-five"
    summary_path = case / "summary.json"
    if digest(summary_path) != lifecycle["summary_sha256"]:
        raise ValueError("patch lifecycle summary hash differs")
    summary = json.loads(summary_path.read_text())
    problem_path = source / "prepared" / row["problem"]
    problem, problem_file_sha = read_record(problem_path, row["file_sha256"])
    result, result_sha = read_record(
        case / "result.json.gz", summary["result_sha256"]
    )
    verification, verification_sha = read_record(
        case / "verification.json", summary["verification_sha256"]
    )
    standard = verify_lattice_search_result(result)
    if (problem_file_sha != row["file_sha256"] or result["problem"] != problem
            or result["search"]["cores"] != problem["seed_cores"]
            or result["search"]["rounds"] != 0
            or standard["status"] != "excluded_local_games"
            or verification.get("verified") is not True
            or verification.get("result_sha256") != result_sha
            or verification.get("problem_sha256") != problem["problem_sha256"]):
        raise ValueError("stored patch result differs")
    (templates, normalized_templates, local_masks, by_direction, lines,
     pool) = independent_geometry()
    if (problem["tiling"]["cells"] != [list(cell) for cell in CELLS]
            or problem["tiling"]["lattice"] != list(LATTICE)
            or problem["tiling"]["kind_period"] != [2, 4]
            or problem["window"] != [list(tile) for tile in PATCH]
            or problem["k"] != 7 or problem["line_classes"] != len(lines)
            or problem["target_variables"] != len(pool)
            or hnf_witnesses() != [LATTICE]):
        raise ValueError("stored patch geometry differs from independent reconstruction")
    pool_set = set(pool)
    present_kinds = sorted({kind for kind, _ in pool})
    replay_states = 0
    labelled_states = 0
    for core in problem["seed_cores"]:
        expected_kinds = [
            kind for kind in present_kinds
            if all((kind, target) in pool_set for target in core["targets"])
        ]
        if (core["kind"] != expected_kinds[0] or core["kinds"] != expected_kinds
                or core["source_result_sha256"] not in
                set(problem["source"]["capacity_results"].values())):
            raise ValueError("patch attack generalization differs")
        count = replay_search_certificate(
            12, core["targets"], core["attack"], defender=False
        )
        if count != core["checked_states"]:
            raise ValueError("patch attack certificate count differs")
        replay_states += count
        game = LocalGame(12, core["targets"])
        if game.safe():
            raise ValueError("labelled solver disagrees with an attack certificate")
        labelled_states += game.visited
    if len(problem["seed_cores"]) != 390:
        raise ValueError("projected patch attack family count differs")

    identifiers = {item: index + 1 for index, item in enumerate(pool)}
    variables = {item: z3.Bool(f"x_{index + 1}")
                 for index, item in enumerate(pool)}
    clauses = []
    labels = []
    solver = z3.Solver()
    solver.set(unsat_core=True, random_seed=0)
    for index, line in enumerate(lines):
        clause = tuple(identifiers[item] for item in line)
        clauses.append(clause)
        labels.append({"type": "coverage", "index": index})
        solver.assert_and_track(z3.Or([variables[item] for item in line]),
                                f"c{len(clauses) - 1}")
    for core_index, core in enumerate(problem["seed_cores"]):
        for kind in core["kinds"]:
            clause = tuple(-identifiers[kind, target] for target in core["targets"])
            clauses.append(clause)
            labels.append({"type": "attack", "core": core_index, "kind": kind})
            solver.assert_and_track(
                z3.Or([z3.Not(variables[kind, target])
                       for target in core["targets"]]),
                f"c{len(clauses) - 1}",
            )
    if len(clauses) != 591 or solver.check() != z3.unsat:
        raise ValueError("independent reduced patch CNF is not UNSAT")
    core_indices = sorted(int(str(label)[1:]) for label in solver.unsat_core())
    kernel = tuple(clauses[index] for index in core_indices)
    dpll_stats = {"nodes": 0, "memo_hits": 0}
    if dpll(kernel, {}, dpll_stats):
        raise ValueError("independent DPLL found the extracted kernel satisfiable")

    args.output.mkdir(parents=True)
    dimacs_path = args.output / "patch-reduced.cnf"
    dimacs = [f"p cnf {len(pool)} {len(clauses)}"]
    dimacs.extend(" ".join(map(str, clause)) + " 0" for clause in clauses)
    with dimacs_path.open("xb") as stream:
        stream.write(("\n".join(dimacs) + "\n").encode())
    kernel_path = args.output / "unsat-kernel.json"
    kernel_sha = write_record(kernel_path, {
        "schema": "connectplay-positive2302-free-patch-kernel-v1",
        "full_clause_count": len(clauses),
        "kernel_clause_indices": core_indices,
        "kernel_clauses": [list(clause) for clause in kernel],
        "kernel_labels": [labels[index] for index in core_indices],
        "dpll": {**dpll_stats, "satisfiable": False},
    })
    report = {
        "schema": "connectplay-positive2302-free-patch-audit-v1",
        "verified": True,
        "scope": "arbitrary heterogeneous, nonperiodic, independently safe local target "
                 "families on index-12 translation-lattice copies of shape class 2302",
        "excluded": True,
        "cells": [list(cell) for cell in CELLS],
        "lattice": list(LATTICE),
        "all_hnf_witnesses": [list(item) for item in hnf_witnesses()],
        "patch": [list(tile) for tile in PATCH],
        "raw_line_templates": len(templates),
        "unique_line_templates": len(normalized_templates),
        "local_masks": len(local_masks),
        "coverage_by_direction": [len(rows) for rows in by_direction],
        "coverage_clauses": len(lines),
        "target_variables": len(pool),
        "attack_core_records": len(problem["seed_cores"]),
        "attack_clause_instances": len(clauses) - len(lines),
        "total_clauses": len(clauses),
        "z3_unsat_kernel_clauses": len(kernel),
        "dpll": {**dpll_stats, "satisfiable": False},
        "attack_replay_states": replay_states,
        "labelled_attack_states": labelled_states,
        "source_manifest_sha256": digest(source_manifest_path),
        "prepared_manifest_sha256": prepared_sha,
        "batch_summary_sha256": digest(batch_path),
        "problem_file_sha256": problem_file_sha,
        "result_sha256": result_sha,
        "verification_sha256": verification_sha,
        "summary_sha256": digest(summary_path),
        "dimacs_sha256": digest(dimacs_path),
        "kernel_sha256": kernel_sha,
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "This does not cover cross-tile responses, non-translation tilings, "
                    "other shape classes, or the unrestricted G7 game.",
    }
    report_sha = write_record(args.output / "audit.json", report)
    print(json.dumps({"verified": True, "excluded": True,
                      "clauses": len(clauses), "kernel": len(kernel),
                      "dpll_nodes": dpll_stats["nodes"],
                      "audit_sha256": report_sha}), flush=True)


if __name__ == "__main__":
    main()
