"""Independently replay a simultaneous constrained-capacity result."""

import argparse
import json
from pathlib import Path
from time import monotonic

from connectplay.constrained_capacity import verify_constrained_result
from connectplay.immutable_records import read_record, write_record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--result-sha256", required=True)
    parser.add_argument("--problem-sha256", required=True)
    parser.add_argument("--solver-seconds", type=float, default=60)
    args = parser.parse_args()
    if args.output.exists() or args.solver_seconds <= 0:
        parser.error("new output and a positive solver budget required")
    started = monotonic()
    result, result_sha = read_record(args.result, args.result_sha256)
    if result["problem_sha256"] != args.problem_sha256:
        raise ValueError("result belongs to another constrained problem")
    report = verify_constrained_result(result, solver_seconds=args.solver_seconds)
    report.update(result_sha256=result_sha, problem_sha256=args.problem_sha256,
                  seconds=round(monotonic() - started, 3))
    write_record(args.output, report)
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
