"""Measure a short structural explanation against all archived attack cores."""

import argparse
import json
from collections import Counter
from pathlib import Path

from audit_small_cores import explain

from connectplay.block_records import open_records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--depth", type=int, default=3)
    args = parser.parse_args()
    counts = Counter()
    by_size = {}
    explanations = []
    for directory in sorted(args.source.glob("deep-*")):
        with open_records(directory) as stream:
            for row in map(json.loads, stream):
                for index, core in enumerate(row["cores"]):
                    result = explain(core["targets"], depth=args.depth)
                    counts["cores"] += 1
                    counts["explained"] += result is not None
                    group = by_size.setdefault(len(core["targets"]), Counter())
                    group["cores"] += 1
                    group["explained"] += result is not None
                    if result:
                        explanations.append({"batch": directory.name,
                                             "case_index": row["case_index"], "core": index,
                                             "explanation": result})
        print(json.dumps({"batch": directory.name, **counts}), flush=True)
    args.output.write_text(json.dumps({"depth": args.depth, "counts": counts, "by_size": by_size,
                                      "explanations": explanations}, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
