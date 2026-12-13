"""Independently compare pruned and unpruned connected lattice-tile enumeration."""

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.immutable_records import write_record
from connectplay.lattice_shape_scope import (
    grow_connected_shapes,
    index_lattices,
    injective_lattices,
)
from connectplay.twelve_shape_scope import AREA, shape_classes


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    args.output.mkdir(parents=True)
    pruned, pruned_counts = grow_connected_shapes(lattice_pruning=True)
    all_shapes, all_counts = grow_connected_shapes(lattice_pruning=False)
    filtered = tuple(shape for shape in all_shapes if injective_lattices(shape))
    if (pruned != filtered or len(all_shapes) != 63_600 or len(pruned) != 2_712
            or len(index_lattices()) != 28):
        raise ValueError("independent lattice-shape enumeration differs")
    row_shapes = {tuple(map(tuple, row["cells"])) for row in shape_classes()}
    if not row_shapes <= set(pruned) or len(row_shapes) != 130:
        raise ValueError("equal-row-width scope is not the expected subset")
    report = {
        "schema": "connectplay-lattice-twelve-shape-scope-audit-v1",
        "verified": True,
        "area": AREA,
        "hnf_lattices": [
            {"basis": [[a, 0], [b, c]], "a": a, "b": b, "c": c}
            for a, b, c in index_lattices()
        ],
        "unpruned_growth_counts": list(all_counts),
        "pruned_growth_counts": list(pruned_counts),
        "all_connected_free_shapes": len(all_shapes),
        "lattice_tiling_shape_classes": len(pruned),
        "equal_row_width_subset": len(row_shapes),
        "method": "D4-canonical edge growth, independently once with monotone HNF residue "
                  "pruning and once through all final connected free shapes",
        "completeness": "Every finite connected graph has a non-cut vertex. Repeated removal "
                        "gives a connected growth order; subsets of a lattice transversal "
                        "remain residue-injective, so pruning cannot discard a final witness.",
        "scope": "edge-connected twelve-cell shapes with an index-12 lattice translation "
                 "tiling; disconnected and non-lattice tilings are outside this scope",
        "source_sha256": {
            "src/connectplay/lattice_shape_scope.py": digest(
                Path("src/connectplay/lattice_shape_scope.py")
            ),
            "src/connectplay/twelve_shape_scope.py": digest(
                Path("src/connectplay/twelve_shape_scope.py")
            ),
            "tools/audit_lattice_shape_scope.py": digest(Path(__file__)),
        },
    }
    sha = write_record(args.output / "audit.json", report)
    print(json.dumps({"verified": True, "shape_classes": len(pruned),
                      "audit_sha256": sha}), flush=True)


if __name__ == "__main__":
    main()
