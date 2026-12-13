"""Replay a scaled rational physical-capacity result and reconstruct its bound exactly."""

import argparse
import hashlib
import json
from pathlib import Path
from time import monotonic

from connectplay.rational_weighted_capacity import verify_rational_weighted_result
from tools.prepare_anchored_coverage import read_bound, write_record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--result-sha256", required=True)
    parser.add_argument("--problem-sha256", required=True)
    parser.add_argument("--solver-seconds", type=float, default=30)
    args = parser.parse_args()
    started = monotonic()
    result, result_sha = read_bound(args.result, args.result_sha256)
    if result["problem_sha256"] != args.problem_sha256:
        raise ValueError("verification problem identity differs from the submitted question")
    checked = verify_rational_weighted_result(result, max_solver_seconds=args.solver_seconds)
    report = {**checked, "result_sha256": result_sha,
              "problem_sha256": args.problem_sha256, "status": result["status"],
              "capacity": result["best_capacity"], "seconds": round(monotonic() - started, 3),
              "verifier_source_sha256": hashlib.sha256(
                  Path(__file__).read_bytes()).hexdigest(),
              "model_source_sha256": hashlib.sha256(Path(
                  "src/connectplay/rational_weighted_capacity.py").read_bytes()).hexdigest()}
    write_record(args.output, report)
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
