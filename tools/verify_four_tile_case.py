"""Independently rebuild and replay one persisted four-tile batch result."""

import argparse
from itertools import combinations

import z3

from connectplay.immutable_records import read_record, write_record
from connectplay.wide_residual import FORMAT as WIDE_FORMAT
from connectplay.wide_residual import replay_wide_residual
from tools.audit_four_tile_screen import audit_skeleton, rebuild
from tools.run_four_tile_case import verify_problem


def audit_search(problem, search):
    tiling, lines = rebuild(problem["screen_row"])
    audit_skeleton(problem["screen_row"], lines)
    if (
        search.get("tiling")
        != {
            "cells": [list(point) for point in tiling.cells],
            "lattice": list(tiling.lattice),
            "kind_period": [1, 1],
        }
        or search.get("k") != 7
        or search.get("line_classes") != 192
        or search.get("target_variables")
        != len({item for line in lines for item in line})
        or search.get("window") is not None
        or search.get("seed_cores") != 0
        or search.get("minimize_states") != 100_000
        or any(
            search.get(name)
            for name in (
                "triple_forks",
                "centered_forks",
                "forcing_forks",
                "recursive_forks",
                "structural_only",
            )
        )
    ):
        raise ValueError("four-tile batch search geometry or flags differ")
    unique_lines = tuple(sorted(set(lines)))
    pool = tuple(sorted({item for line in unique_lines for item in line}))
    variables = {item: z3.Bool(f"x_{item[0]}_{item[1]}") for item in pool}
    solver = z3.Solver()
    solver.add(
        [z3.Or([variables[item] for item in line]) for line in unique_lines]
    )
    pairs = [item for item in pool if item[1].bit_count() == 2]
    for left, right in combinations(pairs, 2):
        if left[0] == right[0] and left[1] & right[1]:
            solver.add(z3.Or(z3.Not(variables[left]), z3.Not(variables[right])))
    attack_states = 0
    for core in search["cores"]:
        targets = core.get("targets", [])
        if (
            core.get("kind") != 0
            or core.get("kinds", [0]) != [0]
            or not targets
            or len(set(targets)) != len(targets)
            or any((0, target) not in variables for target in targets)
            or core.get("attack", {}).get("format") != WIDE_FORMAT
        ):
            raise ValueError("four-tile batch attack core identity differs")
        checked = replay_wide_residual(
            48, targets, core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("four-tile batch attack replay differs")
        solver.add(z3.Or([z3.Not(variables[0, target]) for target in targets]))
        attack_states += checked

    status = search["status"]
    verdict = solver.check()
    defense_states = 0
    if status.startswith("excluded_"):
        if verdict != z3.unsat:
            raise ValueError("four-tile batch exclusion remains satisfiable")
    elif status.startswith("unknown_"):
        if verdict != z3.sat or search.get("certificates"):
            raise ValueError("four-tile batch unknown has a conclusive result")
    elif status == "candidate":
        certificates = search.get("certificates", [])
        if verdict != z3.sat or len(certificates) != 1:
            raise ValueError("four-tile batch candidate structure differs")
        certificate = certificates[0]
        targets = certificate.get("targets", [])
        if (
            certificate.get("kind") != 0
            or not targets
            or len(set(targets)) != len(targets)
            or any((0, target) not in variables for target in targets)
            or not all(
                any(
                    target & mask == target
                    for _, mask in line
                    for target in targets
                )
                for line in unique_lines
            )
            or certificate.get("defense", {}).get("format") != WIDE_FORMAT
        ):
            raise ValueError("four-tile candidate does not cover its rooted lines")
        defense_states = replay_wide_residual(
            48, targets, certificate["defense"], defender=True
        )
        if defense_states != certificate["checked_states"]:
            raise ValueError("four-tile batch defense replay differs")
    else:
        raise ValueError("invalid four-tile batch status")
    return {
        "verified": True,
        "status": status,
        "attack_states": attack_states,
        "defense_states": defense_states,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result")
    parser.add_argument("output")
    parser.add_argument("--result-sha256", required=True)
    parser.add_argument("--problem-sha256", required=True)
    args = parser.parse_args()
    result, result_sha = read_record(args.result, args.result_sha256)
    problem = result.get("problem", {})
    if (
        result.get("schema") != "connectplay-four-tile-cover-result-v1"
        or result.get("problem_sha256") != args.problem_sha256
        or problem.get("problem_sha256") != args.problem_sha256
    ):
        raise ValueError("four-tile batch result identity differs")
    verify_problem(problem)
    checked = audit_search(problem, result["search"])
    if checked != result.get("producer_verification"):
        raise ValueError("four-tile producer and cold verification differ")
    verification = {
        "schema": "connectplay-four-tile-cover-verification-v1",
        **checked,
        "result_sha256": result_sha,
        "problem_sha256": problem["problem_sha256"],
    }
    write_record(args.output, verification)


if __name__ == "__main__":
    main()
