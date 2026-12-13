"""Solve one frozen extended pairing bound and independently replay its geometry."""

import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path
from time import monotonic

from verify_static_pairing_lp import read, verify_geometry

from connectplay.static_pairing_lp import semantic_sha256
from connectplay.static_pairing_lp_highs import propose


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seconds", type=float, default=240)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    started = monotonic()
    raw = args.problem.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    problem = read(args.problem)
    geometry = verify_geometry(problem)
    result = propose(
        problem, seconds=args.seconds, threshold=Fraction(11 * problem["line_count"], 12)
    )
    if hashlib.sha256(args.problem.read_bytes()).hexdigest() != sha:
        raise ValueError("frozen physical problem changed")
    record = {
        "problem_file_sha256": sha,
        "problem_sha256": semantic_sha256(problem),
        "geometry_index": problem["geometry_index"],
        "geometry_replay": geometry,
        "result": result,
        "seconds": monotonic() - started,
        "all_static_pairings_included": True,
        "positive_construction_claimed": False,
    }
    path = args.output / "result.json"
    with path.open("x") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    print(
        json.dumps(
            {
                "geometry": problem["geometry_index"],
                "status": result["status"],
                "upper_bound": None
                if result["certificate"] is None
                else result["certificate"]["upper_bound"],
                "seconds": record["seconds"],
                "result_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
