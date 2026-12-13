"""Freeze capacity-49 questions beyond the equal-row-width twelve-shape subset."""

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.constrained_capacity import make_constrained_problem
from connectplay.immutable_records import write_record
from connectplay.lattice_shape_scope import lattice_shape_classes, verify_lattice_shape_scope
from connectplay.twelve_shape_scope import shape_classes

ROOT = Path(__file__).resolve().parents[1]
SCOPE_AUDIT = ROOT / "certificates/defense-lattice-twelve-shapes-v1/scope-audit-v1/audit.json"
PRIOR_AUDIT = (ROOT / "certificates/defense-twelve-shape-capacity-v1/"
               "independent-audit-v1/audit.json")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    if (digest(SCOPE_AUDIT)
            != "5353dbd6244d81a52f173eef7dcd9bdf5f8f1911233ef9e4d5f84964f9cbc646"
            or digest(PRIOR_AUDIT)
            != "c2323f62f2e04df7307485c39e853240f6c641bef06bd3a21f56d3269df74068"):
        raise ValueError("scope or prior-capacity audit differs")
    args.output.mkdir(parents=True)
    shapes, growth_counts = lattice_shape_classes()
    counts = verify_lattice_shape_scope(shapes, growth_counts)
    prior_cells = {tuple(map(tuple, row["cells"])) for row in shape_classes()}
    selected = [row for row in shapes if tuple(map(tuple, row["cells"])) not in prior_cells]
    if len(prior_cells) != 130 or len(selected) != 2_582:
        raise ValueError("prior and new lattice shape scopes do not partition 2,712 classes")
    constraints = [{"name": "total", "directions": [0, 1, 2, 3], "minimum": 49}]
    cases = []
    for row in selected:
        name = f"lattice-shape-{row['class_index']:04d}-total-49"
        problem = make_constrained_problem(
            row["cells"], 7, constraints,
            source={
                "purpose": "new connected lattice-tile twelve-cell capacity screen",
                "lattice_shape_class": row["class_index"],
                "lattice_witness": row["lattices"][0],
                "scope_audit_sha256": digest(SCOPE_AUDIT),
                "prior_audit_sha256": digest(PRIOR_AUDIT),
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
        "scope_schema": "connectplay-connected-lattice-twelve-shapes-v1",
        "area": 12,
        "k": 7,
        "equivalence": "translation and all eight square-grid D4 maps",
        "connectivity": "edge-connected",
        "lattice_scope": "all 28 HNF index-12 sublattices",
        **counts,
        "scope_audit": {"path": str(SCOPE_AUDIT.relative_to(ROOT)),
                        "sha256": digest(SCOPE_AUDIT)},
        "prior_capacity_audit": {"path": str(PRIOR_AUDIT.relative_to(ROOT)),
                                 "sha256": digest(PRIOR_AUDIT),
                                 "excluded_shape_classes": len(prior_cells)},
        "shapes": shapes,
        "cases": cases,
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({"all_shape_classes": len(shapes),
                      "prior_shape_classes": len(prior_cells),
                      "new_cases": len(cases),
                      "geometric_under_49": sum(
                          row["physical_line_catalog_size"] < 49 for row in cases
                      ),
                      "manifest_sha256": manifest_sha}), flush=True)


if __name__ == "__main__":
    main()
