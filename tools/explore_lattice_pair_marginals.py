"""Screen full-pool one-site survivors with adjacent two-site transports."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_marginal import canonical_attacks, marginal_system
from connectplay.lattice_pair_marginal import (
    enumerate_capacity_signatures,
    raw_intersection_templates,
    solve_pair_marginal,
)

ROOT = Path(__file__).resolve().parents[1]
DISPLACEMENTS = ((1, 0), (0, 1))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", type=Path, required=True)
    parser.add_argument("--parent-sha256", required=True)
    parser.add_argument("--parent-audit", type=Path, required=True)
    parser.add_argument("--parent-audit-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout-ms", type=int, default=30_000)
    args = parser.parse_args()
    if args.output.exists() or args.timeout_ms < 1:
        parser.error("a new output and positive timeout are required")
    parent, parent_sha = read_record(args.parent, args.parent_sha256)
    audit, audit_sha = read_record(args.parent_audit, args.parent_audit_sha256)
    if (parent.get("schema")
            != "connectplay-lattice-one-site-full-pool-manifest-v1"
            or audit.get("schema")
            != "connectplay-lattice-one-site-full-pool-audit-v1"
            or audit.get("verified") is not True
            or audit.get("proof_manifest_sha256") != parent_sha):
        raise ValueError("full-pool parent or audit differs")
    cases = [row for row in parent["cases"] if row["status"] == "marginal_feasible"]
    if len(cases) != 140:
        raise ValueError("full-pool survivor count differs")
    rows = []
    counts = Counter()
    by_shape = defaultdict(list)
    for sequence, case in enumerate(cases):
        source, source_sha = read_record(
            ROOT / case["capacity_result"], case["capacity_result_sha256"]
        )
        attacks = canonical_attacks(record["targets"]
                                    for record in source["attack_pool"])
        system = marginal_system(case["cells"], case["lattice"], attacks)
        signatures = enumerate_capacity_signatures(system)
        templates = raw_intersection_templates(case["cells"], case["lattice"])
        solved = solve_pair_marginal(
            system["variables"], templates, signatures, DISPLACEMENTS,
            timeout_ms=args.timeout_ms,
        )
        row = {
            "shape_class": case["shape_class"], "cells": case["cells"],
            "lattice": case["lattice"], "status": solved["status"],
            "capacity_result": case["capacity_result"],
            "capacity_result_sha256": source_sha,
            "variables": list(system["variables"]),
            "signatures": list(signatures),
            "signature_count": len(signatures),
            "displacements": [list(item) for item in DISPLACEMENTS],
            "pair_edges": solved["pair_edges"],
            "transport_variables": solved["transport_variables"],
            "active_signatures": solved["active_signatures"],
            "conflicts": solved["conflicts"],
            "one_site_values": solved["one_site_values"],
        }
        rows.append(row)
        counts[row["status"]] += 1
        by_shape[row["shape_class"]].append(row["status"])
        print(json.dumps({"completed": sequence + 1,
                          "shape_class": row["shape_class"],
                          "lattice": row["lattice"],
                          "status": row["status"],
                          "signatures": len(signatures),
                          "edges": solved["pair_edges"],
                          "counts": dict(counts)}), flush=True)
    shape_counts = Counter()
    for statuses in by_shape.values():
        if "pair_feasible" in statuses or "pair_unknown" in statuses:
            shape_counts["pair_survivor"] += 1
        else:
            shape_counts["pair_excluded"] += 1
    report = {
        "schema": "connectplay-lattice-adjacent-pair-exploration-v1",
        "parent_manifest_sha256": parent_sha,
        "parent_audit_sha256": audit_sha,
        "displacements": [list(item) for item in DISPLACEMENTS],
        "witness_counts": dict(sorted(counts.items())),
        "shape_counts": dict(sorted(shape_counts.items())),
        "rows": rows,
        "boundary": "Pair feasibility is only a necessary-condition survivor; pair "
                    "infeasibility becomes formal only after exact Farkas export and audit.",
        "current_explorer_sha256": digest(Path(__file__)),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report_sha = write_record(args.output, report)
    print(json.dumps({"witness_counts": dict(counts),
                      "shape_counts": dict(shape_counts),
                      "report_sha256": report_sha}), flush=True)


if __name__ == "__main__":
    main()
