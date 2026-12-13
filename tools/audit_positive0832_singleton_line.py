"""Verify the singleton-only seven-line obstruction for lattice shape class 832."""

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.block_search import LocalGame, replay_search_certificate
from connectplay.constrained_capacity import verify_constrained_result
from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
CELLS = (
    (0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2),
    (1, 3), (2, 1), (2, 2), (2, 3), (3, 2), (3, 3),
)
LATTICE = (6, 4, 2)
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def residue(point, lattice):
    a, b, c = lattice
    n = point[1] // c
    return (point[0] - b * n) % a, point[1] % c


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


def singleton_lines():
    representatives = {residue(cell, LATTICE): (index, cell)
                       for index, cell in enumerate(CELLS)}
    a, b, c = LATTICE

    def owner(point):
        index, cell = representatives[residue(point, LATTICE)]
        n = (point[1] - cell[1]) // c
        m = (point[0] - cell[0] - b * n) // a
        if (cell[0] + a * m + b * n, cell[1] + c * n) != point:
            raise ValueError("independent owner reconstruction differs")
        return (m, n), index

    found = []
    for direction_index, direction in enumerate(DIRECTIONS):
        for start_index, start in enumerate(CELLS):
            owners = []
            parts = {}
            for offset in range(7):
                point = (start[0] + offset * direction[0],
                         start[1] + offset * direction[1])
                tile, cell = owner(point)
                owners.append({"point": list(point), "tile": list(tile), "cell": cell})
                parts[tile] = parts.get(tile, 0) | 1 << cell
            if all(mask.bit_count() == 1 for mask in parts.values()):
                found.append({"start_cell": start_index,
                              "direction": direction_index, "owners": owners})
    if (len(representatives) != 12 or len(found) != 2
            or {row["start_cell"] for row in found} != {0, 11}
            or {row["direction"] for row in found} != {3}
            or any(len({tuple(item["tile"]) for item in row["owners"]}) != 7
                   for row in found)):
        raise ValueError("singleton-only line reconstruction differs")
    return found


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
        raise ValueError("retry frozen source differs")
    prepared_path = source / "prepared/manifest.json"
    prepared, prepared_sha = read_record(prepared_path)
    row = next(row for row in prepared["cases"] if row["shape_class"] == 832)
    batch_path = run / "batch-summary.json"
    batch = json.loads(batch_path.read_text())
    lifecycles = {item["case"]: item for item in batch["results"]}
    lifecycle = lifecycles[row["name"]]
    case = run / row["name"]
    summary_path = case / "summary.json"
    if (not batch["all_exit_zero"] or not batch["all_children_reaped"]
            or not batch["source_unchanged"] or lifecycle["exit_code"]
            or lifecycle["hard_timeout"] or not lifecycle["direct_child_reaped"]
            or digest(summary_path) != lifecycle["summary_sha256"]):
        raise ValueError("retry lifecycle differs")
    summary = json.loads(summary_path.read_text())
    problem, problem_file_sha = read_record(
        source / "prepared" / row["problem"], row["file_sha256"]
    )
    result, result_sha = read_record(
        case / "result.json.gz", summary["result_sha256"]
    )
    verification, verification_sha = read_record(
        case / "verification.json", summary["verification_sha256"]
    )
    review = verify_constrained_result(result, solver_seconds=90)
    witness = problem["source"]["lattice_witness"]
    if (problem != result["problem"] or problem_file_sha != row["file_sha256"]
            or tuple(map(tuple, problem["cells"])) != CELLS
            or problem["source"]["lattice_shape_class"] != 832
            or (witness["a"], witness["b"], witness["c"]) != LATTICE
            or review["status"] != "safe" or verification.get("verified") is not True
            or verification.get("result_sha256") != result_sha
            or hnf_witnesses() != [LATTICE]):
        raise ValueError("class-832 capacity artifact or lattice scope differs")
    lines = singleton_lines()
    singleton_attacks = []
    for cell in sorted({item["cell"] for row in lines for item in row["owners"]}):
        target = 1 << cell
        game = LocalGame(12, [target])
        attack = game.certificate(False)
        count = replay_search_certificate(12, [target], attack, defender=False)
        singleton_attacks.append({"cell": cell, "target": target,
                                  "checked_states": count})
    args.output.mkdir(parents=True)
    report = {
        "schema": "connectplay-positive0832-singleton-line-audit-v1",
        "verified": True,
        "excluded": True,
        "scope": "arbitrary heterogeneous, nonperiodic, independently safe local target "
                 "families on translation-lattice copies of shape class 832",
        "cells": [list(cell) for cell in CELLS],
        "lattice": list(LATTICE),
        "all_hnf_witnesses": [list(item) for item in hnf_witnesses()],
        "singleton_only_lines": lines,
        "singleton_attack_replays": singleton_attacks,
        "reason": "Each displayed seven-line meets seven distinct tiles in one cell each. "
                  "Covering it would require a safe singleton target, but an attacker claims "
                  "that target on the first move.",
        "source_manifest_sha256": digest(source_manifest_path),
        "prepared_manifest_sha256": prepared_sha,
        "batch_summary_sha256": digest(batch_path),
        "problem_file_sha256": problem_file_sha,
        "result_sha256": result_sha,
        "verification_sha256": verification_sha,
        "summary_sha256": digest(summary_path),
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "This does not cover cross-tile responses, non-translation tilings, "
                    "other shape classes, or the unrestricted G7 game.",
    }
    report_sha = write_record(args.output / "audit.json", report)
    print(json.dumps({"verified": True, "excluded": True,
                      "singleton_lines": len(lines),
                      "audit_sha256": report_sha}), flush=True)


if __name__ == "__main__":
    main()
