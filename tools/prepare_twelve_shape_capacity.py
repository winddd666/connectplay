"""Freeze total-capacity-49 questions for all connected equal-row-width 12-cell shapes."""

import argparse
import json
from pathlib import Path

from connectplay.constrained_capacity import make_constrained_problem
from connectplay.immutable_records import write_record
from connectplay.twelve_shape_scope import shape_classes, verify_shape_scope


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    args.output.mkdir(parents=True)
    shapes = shape_classes()
    counts = verify_shape_scope(shapes)
    cases = []
    constraints = [{"name": "total", "directions": [0, 1, 2, 3], "minimum": 49}]
    for row in shapes:
        name = f"shape-{row['class_index']:03d}-total-49"
        problem = make_constrained_problem(
            row["cells"], 7, constraints,
            source={
                "purpose": "equal-row-width twelve-cell shape total-capacity screen",
                "shape_class": row["class_index"],
                "translation_tiling": row["translation_tiling"],
            },
        )
        path = args.output / f"{name}.json.gz"
        file_sha = write_record(path, problem)
        cases.append({
            "name": name,
            "shape_class": row["class_index"],
            "problem": path.name,
            "file_sha256": file_sha,
            "problem_sha256": problem["problem_sha256"],
            "constraints": constraints,
            "physical_line_catalog_size": len(problem["lines"]),
        })
    manifest = {
        "schema": "connectplay-constrained-capacity-manifest-v1",
        "scope_schema": "connectplay-equal-row-width-twelve-shapes-v1",
        "area": 12,
        "k": 7,
        "equivalence": "translation and all eight square-grid D4 maps",
        "connectivity": "successive equal-width rows share at least one edge",
        "completeness": "all width divisors of 12 and all normalized connected row offsets",
        **counts,
        "shapes": shapes,
        "cases": cases,
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({**counts, "cases": len(cases),
                      "manifest_sha256": manifest_sha}), flush=True)


if __name__ == "__main__":
    main()
