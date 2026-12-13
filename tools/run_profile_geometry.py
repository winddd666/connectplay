"""One profile's eight finite cases, or an independent cold replay."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from time import monotonic

from connectplay.profile_geometry import screen_profile, verify_profile


def read(path):
    raw = path.read_bytes()
    value = json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)
    return value, hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix", type=Path, required=True)
    parser.add_argument("--profile", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    started = monotonic()
    matrix, matrix_sha = read(args.matrix)
    parent = args.matrix.resolve().parent
    source, source_sha = read(parent / matrix["policy_problem"])
    if source_sha != matrix["policy_problem_sha256"] or len(source["policy_targets"]) != 11017:
        raise ValueError("frozen source ability matrix changed")
    entry = matrix["profiles"][args.profile]
    if entry["profile_id"] != args.profile:
        raise ValueError("profile identity differs from the explicit case list")
    identities = {"matrix_sha256": matrix_sha, "policy_problem_sha256": source_sha}
    if args.verify is None:
        result = screen_profile(entry, source["policy_targets"], identities)
        raw = json.dumps(result, separators=(",", ":")).encode()
        with args.output.open("xb") as stream:
            stream.write(gzip.compress(raw, compresslevel=1, mtime=0))
        brief = [{"case_id": row["case"]["case_id"], "status": row["status"],
                  "capacity_sum": row["raw_capacity_sum"],
                  "finite_coverage": None if row["finite"] is None else row["finite"]["coverage"]}
                 for row in result["cases"]]
        print(json.dumps({"profile_id": args.profile, "cases": brief,
                          "seconds": monotonic() - started}), flush=True)
    else:
        result, result_sha = read(args.verify)
        report = verify_profile(entry, source["policy_targets"], identities, result)
        report.update(result_sha256=result_sha, seconds=monotonic() - started)
        with args.output.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
        print(json.dumps(report), flush=True)
    if (read(args.matrix)[1] != matrix_sha
            or read(parent / matrix["policy_problem"])[1] != source_sha):
        raise ValueError("input changed during profile evaluation")


if __name__ == "__main__":
    main()
