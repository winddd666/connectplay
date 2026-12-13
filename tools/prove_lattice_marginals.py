"""Generate exact one-site marginal proofs from the uniform-cover census."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_marginal import marginal_system, solve_marginal_system

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def relative(path):
    return str(path.resolve().relative_to(ROOT.resolve()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--census", type=Path, required=True)
    parser.add_argument("--census-sha256", required=True)
    parser.add_argument("--shape-manifest", type=Path, required=True)
    parser.add_argument("--shape-manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    census, census_sha = read_record(args.census, args.census_sha256)
    shape_manifest, shape_manifest_sha = read_record(
        args.shape_manifest, args.shape_manifest_sha256
    )
    if (census.get("schema") != "connectplay-lattice-uniform-cover-census-v1"
            or census.get("shape_classes") != 2712
            or census.get("lattice_witnesses") != 3228
            or len(shape_manifest.get("shapes", [])) != 2712):
        raise ValueError("census or lattice-shape scope differs")
    source_audits = {}
    positive_classes = None
    for name, expected in census["source_audits"].items():
        path = ROOT / name
        audit, actual = read_record(path, expected)
        if audit.get("verified") is not True:
            raise ValueError("an upstream capacity audit is not verified")
        source_audits[name] = actual
        if audit.get("schema") == "connectplay-constrained-capacity-retry-audit-v1":
            positive_classes = tuple(audit["positive_shape_classes"])
    if positive_classes != (832, 1081, 2302):
        raise ValueError("the audited capacity-49 exceptions differ")
    shapes = {row["class_index"]: row for row in shape_manifest["shapes"]}
    if set(shapes) != set(range(2712)):
        raise ValueError("shape manifest indices differ")

    args.output.mkdir(parents=True)
    cases = []
    counts = Counter()
    by_shape = defaultdict(list)
    remaining_rows = [row for row in census["rows"]
                      if row["shape_class"] not in positive_classes]
    if len(remaining_rows) != 3225:
        raise ValueError("remaining capacity-at-most-48 witness count differs")
    for sequence, row in enumerate(remaining_rows):
        shape = shapes[row["shape_class"]]
        lattice = tuple(row["lattice"])
        base = {
            "schema": "connectplay-lattice-one-site-marginal-proof-v1",
            "shape_class": row["shape_class"],
            "cells": shape["cells"],
            "lattice": list(lattice),
            "census_sha256": census_sha,
            "capacity_result": row["capacity_result"],
            "capacity_result_sha256": row["capacity_result_sha256"],
        }
        if row["status"] == "geometric_singletons":
            status = "geometric_singletons"
            case = {**base, "status": status, "proof": None,
                    "proof_file": None, "proof_file_sha256": None}
        elif row["status"] == "seed_unsat":
            system = marginal_system(
                shape["cells"], lattice, row["unsat_core_attack_targets"]
            )
            solved = solve_marginal_system(system)
            status = solved["status"]
            proof = {
                **base,
                "status": status,
                "variables": list(system["variables"]),
                "raw_line_orbits": len(system["lines"]),
                "attack_targets": [list(attack) for attack in system["attacks"]],
                "constraint_counts": {
                    "inequalities": len(system["inequalities"]),
                    "equations": len(system["equations"]),
                },
                "certificate": solved.get("farkas"),
                "feasible_values": solved.get("values"),
            }
            filename = (
                f"shape-{row['shape_class']:04d}-lattice-"
                f"{lattice[0]}-{lattice[1]}-{lattice[2]}.json.gz"
            )
            proof_sha = write_record(args.output / filename, proof)
            case = {**base, "status": status, "proof": None,
                    "proof_file": filename, "proof_file_sha256": proof_sha}
        else:
            raise ValueError("unexpected remaining uniform-census status")
        cases.append(case)
        counts[status] += 1
        by_shape[row["shape_class"]].append(status)
        if (sequence + 1) % 250 == 0:
            print(json.dumps({"completed_witnesses": sequence + 1,
                              "counts": dict(counts)}), flush=True)
    shape_counts = Counter()
    for statuses in by_shape.values():
        excluded = all(status in {"geometric_singletons", "marginal_infeasible"}
                       for status in statuses)
        shape_counts["marginal_excluded" if excluded else "marginal_survivor"] += 1
    manifest = {
        "schema": "connectplay-lattice-one-site-marginal-manifest-v1",
        "census": {"path": relative(args.census), "sha256": census_sha},
        "shape_manifest": {"path": relative(args.shape_manifest),
                           "sha256": shape_manifest_sha},
        "source_audits": source_audits,
        "capacity_at_most_48_shape_classes": 2709,
        "capacity_at_most_48_lattice_witnesses": len(cases),
        "excluded_capacity_49_shape_classes": list(positive_classes),
        "witness_counts": dict(sorted(counts.items())),
        "shape_counts": dict(sorted(shape_counts.items())),
        "cases": cases,
        "theorem": "Any heterogeneous full cover has an invariant orbit-limit with "
                   "capacity 48 at every tile and multiplicity one at every line. The "
                   "stored marginal equations are necessary for that limit.",
        "boundary": "Marginal feasibility is not a defense and needs higher-order "
                    "finite-window analysis.",
        "current_generator_sha256": digest(Path(__file__)),
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({"witness_counts": dict(counts),
                      "shape_counts": dict(shape_counts),
                      "manifest_sha256": manifest_sha}), flush=True)


if __name__ == "__main__":
    main()
