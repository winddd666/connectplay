"""Freeze directional frontier questions for the first capacity-49 lattice shape."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from connectplay.constrained_capacity import make_constrained_problem, verify_constrained_result
from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
SOURCE_RESULT = (ROOT / "certificates/defense-lattice-twelve-capacity-v1/deployment-v1/"
                 "positive-2302-early-v1/result.json.gz")
SOURCE_RESULT_SHA = "aa55678992ab7cd3209144334312411c9d2ec48125f1929bf778530b72e78f0d"
TOTAL = [0, 1, 2, 3]
CASES = {
    "total-50": [{"name": "total", "directions": TOTAL, "minimum": 50}],
    "total-51": [{"name": "total", "directions": TOTAL, "minimum": 51}],
    "total-52": [{"name": "total", "directions": TOTAL, "minimum": 52}],
    "total-49-d3-8": [
        {"name": "total", "directions": TOTAL, "minimum": 49},
        {"name": "d3", "directions": [3], "minimum": 8},
    ],
    "total-49-d3-12": [
        {"name": "total", "directions": TOTAL, "minimum": 49},
        {"name": "d3", "directions": [3], "minimum": 12},
    ],
    "total-48-d3-16": [
        {"name": "total", "directions": TOTAL, "minimum": 48},
        {"name": "d3", "directions": [3], "minimum": 16},
    ],
    "diagonal-25": [{"name": "diagonal", "directions": [2, 3], "minimum": 25}],
    "d3-20": [{"name": "d3", "directions": [3], "minimum": 20}],
    "balanced-12": [
        {"name": f"d{direction}", "directions": [direction], "minimum": 12}
        for direction in range(4)
    ],
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    result, source_sha = read_record(SOURCE_RESULT, SOURCE_RESULT_SHA)
    review = verify_constrained_result(result, solver_seconds=90)
    problem = result["problem"]
    if (source_sha != SOURCE_RESULT_SHA or review["status"] != "safe"
            or problem["source"].get("lattice_shape_class") != 2302
            or result["best_report"]["total"] != 49):
        raise ValueError("source is not the verified class-2302 capacity-49 result")
    args.output.mkdir(parents=True)
    attack_source = args.output / "attack-source.json.gz"
    shutil.copy2(SOURCE_RESULT, attack_source)
    if hashlib.sha256(attack_source.read_bytes()).hexdigest() != SOURCE_RESULT_SHA:
        raise ValueError("copied attack source differs")
    cases = []
    for name, constraints in CASES.items():
        question = make_constrained_problem(
            problem["cells"], problem["k"], constraints,
            source={"purpose": "class-2302 directional frontier",
                    "capacity49_result_sha256": SOURCE_RESULT_SHA},
        )
        path = args.output / f"{name}.json.gz"
        file_sha = write_record(path, question)
        cases.append({"name": name, "problem": path.name, "file_sha256": file_sha,
                      "problem_sha256": question["problem_sha256"],
                      "constraints": constraints,
                      "attack_source": attack_source.name,
                      "attack_source_file_sha256": SOURCE_RESULT_SHA})
    manifest = {"schema": "connectplay-constrained-capacity-manifest-v1",
                "scope_schema": "connectplay-lattice-shape-2302-frontier-v1",
                "shape_class": 2302, "cells": problem["cells"], "k": problem["k"],
                "lattice_witness": problem["source"]["lattice_witness"],
                "source_result_sha256": SOURCE_RESULT_SHA, "cases": cases}
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({"cases": len(cases), "manifest_sha256": manifest_sha}), flush=True)


if __name__ == "__main__":
    main()
