"""Find small mandatory-line cores for already checked, attack-free preflights."""

import argparse
import hashlib
import json
from itertools import combinations
from pathlib import Path

import z3

from connectplay.block_coverage import coverage_constraints, physical_lines
from connectplay.block_grouped import decode_tiling
from tools.prepare_anchored_coverage import read_bound, write_record


def explain(record, source_digest):
    if record["status"] != "infeasible" or record.get("attacks"):
        raise ValueError("explanation requires a checked attack-free infeasible preflight")
    tiling = decode_tiling(record["tiling"])
    constraints = record["constraints"]
    solver, variables, lines, _ = coverage_constraints(tiling, record["k"])
    fixed = {row["kind"]: row["certificate"]["targets"] for row in constraints["fixed"]}
    for (kind, mask), variable in variables.items():
        if kind in fixed:
            solver.add(variable == any(target & mask == target for target in fixed[kind]))
    labels = {index: z3.Bool(f"required_line_{index}") for index in constraints["required_lines"]}
    for index, label in labels.items():
        solver.add(z3.Implies(label, z3.Or([variables[p] for p in lines[index]])))
    solver.set(timeout=10_000)
    if solver.check(*labels.values()) != z3.unsat:
        raise ValueError("stored infeasibility is not reproduced by the structural clauses")
    by_name = {str(label): index for index, label in labels.items()}
    core = sorted(by_name[str(label)] for label in solver.unsat_core())
    for index in core.copy():
        smaller = [item for item in core if item != index]
        if solver.check(*[labels[item] for item in smaller]) == z3.unsat:
            core = smaller
    if solver.check(*[labels[item] for item in core]) != z3.unsat:
        raise ValueError("mandatory-line core failed its own recheck")
    physical = physical_lines(tiling, record["k"])
    forced = set()
    details = []
    for index in core:
        alternatives = sorted({(kind, mask) for kind, mask in lines[index] if kind not in fixed})
        if len(alternatives) == 1:
            forced.add(alternatives[0])
        details.append({"index": index, **physical[index],
                        "unfixed_alternatives": [list(part) for part in alternatives]})
    pair_conflicts = [[list(a), list(b)] for a, b in combinations(sorted(forced), 2)
                     if a[0] == b[0] and a[1].bit_count() == b[1].bit_count() == 2
                     and a[1] & b[1]]
    return {"source_preflight_sha256": source_digest,
            "constraints_sha256": record["constraints_sha256"],
            "required_line_core": core, "core_lines": details,
            "forced_intersection_tasks": [list(part) for part in sorted(forced)],
            "forced_overlapping_pair_conflicts": pair_conflicts,
            "scope": ("explanatory structural core; checked proofs are in the bound "
                      "source preflight")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    matrix, matrix_sha = read_bound(args.matrix)
    root = args.matrix.resolve().parent
    rows = []
    for row in matrix["cases"]:
        descriptor = row["files"]["strict_preflight"]
        record, digest = read_bound(root / row["name"] / descriptor["path"], descriptor["sha256"])
        result = {"name": row["name"], **explain(record, digest)}
        rows.append(result)
        print(json.dumps({"name": row["name"], "core": result["required_line_core"],
                          "pair_conflicts": result["forced_overlapping_pair_conflicts"]}),
              flush=True)
    write_record(args.output, {"schema": "connectplay-anchored-strict-core-explanations-v1",
                               "matrix_sha256": matrix_sha, "rows": rows,
                               "script_sha256": hashlib.sha256(
                                   Path(__file__).read_bytes()).hexdigest()})


if __name__ == "__main__":
    main()
