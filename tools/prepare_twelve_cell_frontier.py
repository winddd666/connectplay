"""Prepare exact capacity-frontier questions for the reusable twelve-cell shape."""

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.constrained_capacity import make_constrained_problem
from connectplay.immutable_records import write_record

ROOT = Path(__file__).resolve().parents[1]
CORE_PATHS = [
    ROOT / "certificates/defense-pricing-components-v1/source-93/component-00/certificate.json.gz",
    ROOT / "certificates/defense-pricing-components-v1/source-93/component-01/certificate.json.gz",
]
CELLS = [(x + y, y) for y in range(3) for x in range(4)]
CASES = {
    "total-49": [{"name": "total", "directions": [0, 1, 2, 3], "minimum": 49}],
    "axis-37": [{"name": "axis", "directions": [0, 1], "minimum": 37}],
    "total-48-axis-24": [
        {"name": "total", "directions": [0, 1, 2, 3], "minimum": 48},
        {"name": "axis", "directions": [0, 1], "minimum": 24},
    ],
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    args.output.mkdir(parents=True)
    sources = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
               for path in CORE_PATHS}
    rows = []
    for name, constraints in CASES.items():
        problem = make_constrained_problem(
            CELLS, 7, constraints,
            source={"purpose": "twelve-cell safe-capacity frontier", "proof_sources": sources},
        )
        path = args.output / f"{name}.json.gz"
        file_sha = write_record(path, problem)
        rows.append({"name": name, "problem": path.name, "file_sha256": file_sha,
                     "problem_sha256": problem["problem_sha256"],
                     "constraints": constraints})
    manifest = {"schema": "connectplay-twelve-cell-frontier-prepared-v1",
                "cells": CELLS, "k": 7, "sources": sources, "cases": rows}
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({"manifest_sha256": manifest_sha, "cases": len(rows)}), flush=True)


if __name__ == "__main__":
    main()
