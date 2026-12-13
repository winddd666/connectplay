"""Refine one-site survivors with every applicable audited capacity attack."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_marginal import (
    canonical_attacks,
    marginal_system,
    solve_marginal_system,
)

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def relative(path):
    return str(path.resolve().relative_to(ROOT.resolve()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent-proofs", type=Path, required=True)
    parser.add_argument("--parent-proofs-sha256", required=True)
    parser.add_argument("--parent-audit", type=Path, required=True)
    parser.add_argument("--parent-audit-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    parent, parent_sha = read_record(
        args.parent_proofs, args.parent_proofs_sha256
    )
    audit, audit_sha = read_record(args.parent_audit, args.parent_audit_sha256)
    if (parent.get("schema")
            != "connectplay-lattice-one-site-marginal-manifest-v1"
            or audit.get("schema")
            != "connectplay-lattice-one-site-marginal-audit-v1"
            or audit.get("verified") is not True
            or audit.get("proof_manifest_sha256") != parent_sha
            or parent["witness_counts"].get("marginal_feasible") != 226):
        raise ValueError("parent marginal proof or audit differs")
    cases = [row for row in parent["cases"]
             if row["status"] == "marginal_feasible"]
    if len(cases) != 226:
        raise ValueError("parent marginal survivor count differs")

    args.output.mkdir(parents=True)
    output_cases = []
    counts = Counter()
    by_shape = defaultdict(list)
    for sequence, case in enumerate(cases):
        source_path = ROOT / case["capacity_result"]
        source, source_sha = read_record(
            source_path, case["capacity_result_sha256"]
        )
        if (source_sha != case["capacity_result_sha256"]
                or source["problem"]["cells"] != case["cells"]):
            raise ValueError("capacity source geometry differs")
        base_system = marginal_system(case["cells"], case["lattice"], [])
        pool = set(base_system["variables"])
        full_attacks = canonical_attacks(
            record["targets"] for record in source["attack_pool"]
        )
        applicable = tuple(attack for attack in full_attacks
                           if all(mask in pool for mask in attack))
        system = marginal_system(case["cells"], case["lattice"], applicable)
        solved = solve_marginal_system(system)
        status = solved["status"]
        proof = {
            "schema": "connectplay-lattice-one-site-full-pool-proof-v1",
            "shape_class": case["shape_class"],
            "cells": case["cells"],
            "lattice": case["lattice"],
            "parent_proof_manifest_sha256": parent_sha,
            "parent_audit_sha256": audit_sha,
            "capacity_result": case["capacity_result"],
            "capacity_result_sha256": source_sha,
            "source_attack_records": len(full_attacks),
            "applicable_attack_records": len(applicable),
            "variables": list(system["variables"]),
            "raw_line_orbits": len(system["lines"]),
            "attack_targets": [list(attack) for attack in applicable],
            "constraint_counts": {
                "inequalities": len(system["inequalities"]),
                "equations": len(system["equations"]),
            },
            "status": status,
            "certificate": solved.get("farkas"),
            "feasible_values": solved.get("values"),
        }
        lattice = case["lattice"]
        filename = (
            f"shape-{case['shape_class']:04d}-lattice-"
            f"{lattice[0]}-{lattice[1]}-{lattice[2]}.json.gz"
        )
        proof_sha = write_record(args.output / filename, proof)
        output_cases.append({
            "shape_class": case["shape_class"], "cells": case["cells"],
            "lattice": lattice, "status": status,
            "capacity_result": case["capacity_result"],
            "capacity_result_sha256": source_sha,
            "proof_file": filename, "proof_file_sha256": proof_sha,
            "source_attack_records": len(full_attacks),
            "applicable_attack_records": len(applicable),
        })
        counts[status] += 1
        by_shape[case["shape_class"]].append(status)
        if (sequence + 1) % 25 == 0:
            print(json.dumps({"completed": sequence + 1,
                              "counts": dict(counts)}), flush=True)
    shape_counts = Counter()
    for statuses in by_shape.values():
        shape_counts[
            "full_pool_survivor" if "marginal_feasible" in statuses
            else "newly_excluded"
        ] += 1
    manifest = {
        "schema": "connectplay-lattice-one-site-full-pool-manifest-v1",
        "parent_proofs": {"path": relative(args.parent_proofs),
                          "sha256": parent_sha},
        "parent_audit": {"path": relative(args.parent_audit),
                         "sha256": audit_sha},
        "input_witnesses": len(cases),
        "input_shape_classes": len(by_shape),
        "witness_counts": dict(sorted(counts.items())),
        "shape_counts": dict(sorted(shape_counts.items())),
        "cases": output_cases,
        "boundary": "Feasible rows remain necessary-condition survivors, not defenses.",
        "current_generator_sha256": digest(Path(__file__)),
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({"witness_counts": dict(counts),
                      "shape_counts": dict(shape_counts),
                      "manifest_sha256": manifest_sha}), flush=True)


if __name__ == "__main__":
    main()
