"""Cold verifier for one immutable lattice-cover result."""

import argparse
import json
from pathlib import Path
from time import monotonic

from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_cover import verify_lattice_search_result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--result-sha256", required=True)
    parser.add_argument("--problem-sha256", required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new verification output is required")
    result, result_sha = read_record(args.result, args.result_sha256)
    if result["problem_sha256"] != args.problem_sha256:
        raise ValueError("result belongs to another lattice-cover problem")
    started = monotonic()
    review = verify_lattice_search_result(result)
    report = {**review, "result_sha256": result_sha,
              "problem_sha256": args.problem_sha256,
              "seconds": round(monotonic() - started, 3)}
    sha = write_record(args.output, report)
    print(json.dumps({**report, "verification_sha256": sha}), flush=True)


if __name__ == "__main__":
    main()
