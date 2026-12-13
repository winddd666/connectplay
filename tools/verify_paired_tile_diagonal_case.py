"""Replay one persisted m+n-even paired-tile LocalGame result."""

import argparse

from connectplay.immutable_records import read_record, write_record
from tools.probe_paired_tile_diagonal_coset import verify_probe
from tools.run_paired_tile_diagonal_case import verify_problem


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
        result.get("schema")
        != "connectplay-paired-tile-diagonal-cover-result-v1"
        or result.get("problem_sha256") != args.problem_sha256
        or problem.get("problem_sha256") != args.problem_sha256
    ):
        raise ValueError("diagonal paired result identity differs")
    verify_problem(problem)
    search = result["search"]
    if (
        search.get("seed_cores") != len(problem["seed_cores"])
        or search.get("cores", [])[: search["seed_cores"]]
        != problem["seed_cores"]
    ):
        raise ValueError("diagonal search changed its frozen seed prefix")
    checked = verify_probe(problem["screen_row"], search)
    verification = {
        "schema": "connectplay-paired-tile-diagonal-cover-verification-v1",
        "verified": checked["verified"],
        "status": checked["status"],
        "attack_states": checked["attack_states"],
        "defense_states": checked["defense_states"],
        "result_sha256": result_sha,
        "problem_sha256": problem["problem_sha256"],
    }
    write_record(args.output, verification)


if __name__ == "__main__":
    main()
