"""Independently rebuild and replay one persisted triple-tile result."""

import argparse

from connectplay.immutable_records import read_record, write_record
from tools.audit_triple_tile_screen import audit_probe, audit_skeleton, rebuild
from tools.probe_triple_tile_defenses import verify_probe
from tools.run_triple_tile_case import verify_problem


def independent_view(problem, search):
    return {
        "schema": "connectplay-triple-tile-defense-probe-v1",
        "shape_class": problem["shape_class"],
        "source_lattice": problem["source_lattice"],
        "triple_subgroup_mod3_kernel": problem[
            "triple_subgroup_mod3_kernel"
        ],
        "screen_row": problem["screen_row"],
        "verification": {"verified": True},
        "search": search,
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
        result.get("schema") != "connectplay-triple-tile-cover-result-v1"
        or result.get("problem_sha256") != args.problem_sha256
        or problem.get("problem_sha256") != args.problem_sha256
    ):
        raise ValueError("triple result identity differs")
    verify_problem(problem)
    tiling, lines = rebuild(problem["screen_row"])
    audit_skeleton(problem["screen_row"], lines)
    if tiling.size != 36:
        raise ValueError("independent triple geometry size differs")
    checked = verify_probe(problem["screen_row"], result["search"])
    status, independent_attack_states, independent_defense_states = audit_probe(
        independent_view(problem, result["search"]), problem["screen_row"]
    )
    if (
        checked != result.get("producer_verification")
        or status != checked["status"]
        or independent_attack_states != checked["attack_states"]
        or independent_defense_states != checked["defense_states"]
    ):
        raise ValueError("triple producer and independent replay differ")
    verification = {
        "schema": "connectplay-triple-tile-cover-verification-v1",
        "verified": True,
        "status": checked["status"],
        "attack_states": checked["attack_states"],
        "defense_states": checked["defense_states"],
        "result_sha256": result_sha,
        "problem_sha256": problem["problem_sha256"],
    }
    write_record(args.output, verification)


if __name__ == "__main__":
    main()
