"""Independently verify the two-tile obstruction for lattice shape class 1081."""

import argparse
import hashlib
import json
from pathlib import Path

import z3

from connectplay.block_search import LocalGame, replay_search_certificate
from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_cover import verify_lattice_search_result

ROOT = Path(__file__).resolve().parents[1]
CELLS = (
    (0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 1),
    (2, 2), (2, 3), (3, 2), (3, 3), (3, 4), (4, 3),
)
LATTICE = (6, 5, 2)
PATCH = ((0, 2), (2, 0))
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))
EXPECTED_LINES = (
    ((2, 48), (6, 384)),
    ((2, 340),),
    ((2, 384), (6, 3072)),
    ((2, 2336),),
    ((2, 3072),),
    ((6, 340),),
    ((6, 2336),),
    ((6, 3072),),
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def residue(point, lattice):
    a, b, c = lattice
    n = point[1] // c
    return (point[0] - b * n) % a, point[1] % c


def independent_lines():
    representatives = {residue(cell, LATTICE): (index, cell)
                       for index, cell in enumerate(CELLS)}
    if len(representatives) != 12:
        raise ValueError("shape is not a lattice transversal")
    a, b, c = LATTICE

    def owner(point):
        index, cell = representatives[residue(point, LATTICE)]
        n = (point[1] - cell[1]) // c
        m = (point[0] - cell[0] - b * n) // a
        if (cell[0] + a * m + b * n, cell[1] + c * n) != point:
            raise ValueError("independent owner reconstruction differs")
        return (m, n), index

    templates = []
    local_masks = set()
    for direction_index, direction in enumerate(DIRECTIONS):
        for start in CELLS:
            parts = {}
            for offset in range(7):
                point = (start[0] + offset * direction[0],
                         start[1] + offset * direction[1])
                tile, index = owner(point)
                parts[tile] = parts.get(tile, 0) | 1 << index
            template = tuple(sorted((tile, mask) for tile, mask in parts.items()
                                    if mask.bit_count() >= 2))
            if not template:
                raise ValueError("unexpected singleton-only line")
            templates.append((direction_index, template))
            local_masks.update(mask for _, mask in template)
    patch = set(PATCH)
    kind_of = {(0, 2): 2, (2, 0): 6}
    by_direction = [set() for _ in DIRECTIONS]
    for direction_index, template in templates:
        for source, _ in template:
            for destination in PATCH:
                delta = destination[0] - source[0], destination[1] - source[1]
                translated = tuple(
                    ((tile[0] + delta[0], tile[1] + delta[1]), mask)
                    for tile, mask in template
                )
                if all(tile in patch for tile, _ in translated):
                    by_direction[direction_index].add(tuple(sorted(
                        (kind_of[tile], mask) for tile, mask in translated
                    )))
    lines = tuple(sorted(set().union(*by_direction)))
    normalized = set()
    for _, template in templates:
        origin = template[0][0]
        normalized.add(tuple(
            ((tile[0] - origin[0], tile[1] - origin[1]), mask)
            for tile, mask in template
        ))
    if (lines != EXPECTED_LINES or len(templates) != 48 or len(normalized) != 35
            or len(local_masks) != 38
            or [len(rows) for rows in by_direction] != [2, 0, 2, 4]):
        raise ValueError("independent class-1081 patch geometry differs")
    return templates, normalized, local_masks, by_direction, lines


def hnf_witnesses():
    result = []
    for a in range(1, 13):
        if 12 % a:
            continue
        c = 12 // a
        for b in range(a):
            lattice = a, b, c
            if len({residue(cell, lattice) for cell in CELLS}) == 12:
                result.append(lattice)
    return result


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
    row = rows["shape-1081-patch-custom"]
    batch_path = run / "batch-summary.json"
    batch = json.loads(batch_path.read_text())
    lifecycles = {item["case"]: item for item in batch["results"]}
    lifecycle = lifecycles[row["name"]]
    if (set(lifecycles) != set(rows) or not batch["all_exit_zero"]
            or not batch["all_children_reaped"] or not batch["no_hard_timeouts"]
            or not batch["source_unchanged"] or lifecycle["exit_code"]
            or lifecycle["hard_timeout"] or not lifecycle["direct_child_reaped"]):
        raise ValueError("remote batch lifecycle differs")
    case = run / row["name"]
    summary_path = case / "summary.json"
    if digest(summary_path) != lifecycle["summary_sha256"]:
        raise ValueError("patch summary hash differs")
    summary = json.loads(summary_path.read_text())
    problem_path = source / "prepared" / row["problem"]
    problem, problem_file_sha = read_record(problem_path, row["file_sha256"])
    result, result_sha = read_record(
        case / "result.json.gz", summary["result_sha256"]
    )
    verification, verification_sha = read_record(
        case / "verification.json", summary["verification_sha256"]
    )
    review = verify_lattice_search_result(result)
    if (result["problem"] != problem
            or result["search"]["cores"] != problem["seed_cores"]
            or result["search"]["rounds"] != 0
            or review["status"] != "excluded_local_games"
            or verification.get("verified") is not True
            or verification.get("result_sha256") != result_sha):
        raise ValueError("stored patch result differs")
    templates, normalized, local_masks, by_direction, lines = independent_lines()
    pool = sorted({item for line in lines for item in line})
    if (problem["tiling"]["cells"] != [list(cell) for cell in CELLS]
            or problem["tiling"]["lattice"] != list(LATTICE)
            or problem["tiling"]["kind_period"] != [3, 3]
            or problem["window"] != [list(tile) for tile in PATCH]
            or problem["line_classes"] != 8 or problem["target_variables"] != 9
            or problem["k"] != 7 or len(problem["seed_cores"]) != 3
            or hnf_witnesses() != [LATTICE]):
        raise ValueError("stored patch problem differs from independent geometry")
    replay_states = 0
    labelled_states = 0
    for core in problem["seed_cores"]:
        replay = replay_search_certificate(
            12, core["targets"], core["attack"], defender=False
        )
        game = LocalGame(12, core["targets"])
        if replay != core["checked_states"] or game.safe():
            raise ValueError("patch attack certificate differs")
        replay_states += replay
        labelled_states += game.visited
    expected_cores = {
        (2, (48, 384, 2336)),
        (2, (48, 3072, 2336)),
        (2, (384, 3072, 2336)),
        (6, (384, 3072, 2336)),
    }
    actual_cores = {(kind, tuple(core["targets"]))
                    for core in problem["seed_cores"] for kind in core["kinds"]}
    if actual_cores != expected_cores:
        raise ValueError("projected attack clauses differ")

    variables = {item: z3.Bool(f"x_{item[0]}_{item[1]}") for item in pool}
    solver = z3.Solver()
    for line in lines:
        solver.add(z3.Or([variables[item] for item in line]))
    for kind, targets in actual_cores:
        solver.add(z3.Or([z3.Not(variables[kind, target]) for target in targets]))
    if len(solver.assertions()) != 12 or solver.check() != z3.unsat:
        raise ValueError("independent twelve-clause CNF is not UNSAT")

    # Seven clauses give a direct implication proof. Four units require 2336 and
    # 3072 in both tiles. Their two attack clauses forbid 6:384 and 2:48, while
    # the remaining coverage clause requires at least one of exactly those two.
    units = {(2, 2336), (2, 3072), (6, 2336), (6, 3072)}
    if (not all((item,) in lines for item in units)
            or ((2, 48), (6, 384)) not in lines
            or (2, (48, 3072, 2336)) not in actual_cores
            or (6, (384, 3072, 2336)) not in actual_cores):
        raise ValueError("seven-clause implication kernel differs")
    args.output.mkdir(parents=True)
    kernel_sha = write_record(args.output / "seven-clause-kernel.json", {
        "schema": "connectplay-positive1081-two-tile-kernel-v1",
        "unit_coverage": [[kind, mask] for kind, mask in sorted(units)],
        "binary_coverage": [[2, 48], [6, 384]],
        "attack_clauses": [
            {"kind": 2, "targets": [48, 3072, 2336]},
            {"kind": 6, "targets": [384, 3072, 2336]},
        ],
        "derivation": [
            "the kind-6 units and its attack clause imply not (6,384)",
            "the binary coverage clause then implies (2,48)",
            "the kind-2 units and its attack clause imply not (2,48)",
        ],
    })
    report = {
        "schema": "connectplay-positive1081-two-tile-audit-v1",
        "verified": True,
        "excluded": True,
        "scope": "arbitrary heterogeneous, nonperiodic, independently safe local target "
                 "families on translation-lattice copies of shape class 1081",
        "cells": [list(cell) for cell in CELLS],
        "lattice": list(LATTICE),
        "all_hnf_witnesses": [list(item) for item in hnf_witnesses()],
        "patch": [list(tile) for tile in PATCH],
        "raw_line_templates": len(templates),
        "unique_line_templates": len(normalized),
        "local_masks": len(local_masks),
        "coverage_by_direction": [len(rows) for rows in by_direction],
        "coverage_clauses": len(lines),
        "target_variables": len(pool),
        "attack_core_records": len(problem["seed_cores"]),
        "attack_clause_instances": len(actual_cores),
        "full_cnf_clauses": len(solver.assertions()),
        "human_kernel_clauses": 7,
        "attack_replay_states": replay_states,
        "labelled_attack_states": labelled_states,
        "source_manifest_sha256": digest(source_manifest_path),
        "prepared_manifest_sha256": prepared_sha,
        "batch_summary_sha256": digest(batch_path),
        "problem_file_sha256": problem_file_sha,
        "result_sha256": result_sha,
        "verification_sha256": verification_sha,
        "summary_sha256": digest(summary_path),
        "kernel_sha256": kernel_sha,
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "This does not cover cross-tile responses, non-translation tilings, "
                    "other shape classes, or the unrestricted G7 game.",
    }
    report_sha = write_record(args.output / "audit.json", report)
    print(json.dumps({"verified": True, "excluded": True,
                      "clauses": 12, "human_kernel": 7,
                      "audit_sha256": report_sha}), flush=True)


if __name__ == "__main__":
    main()
