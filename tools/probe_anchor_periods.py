"""Bounded physical-window and periodic necessary-condition probes for two anchors."""

import argparse
import hashlib
import json
import os
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from time import monotonic

import z3

from connectplay.block_coverage import (
    coverage_constraints,
    make_coverage_constraints,
    physical_lines,
)
from connectplay.block_grouped import decode_tiling, verify_defense
from tools.audit_physical_anchor import (
    bounded_check,
    finite_neighborhood,
    make_problem,
    owners_from_unlocate,
    parts_from_owners,
    points,
)
from tools.prepare_anchored_coverage import read_bound, write_record
from tools.search_joint_coverage import repeat_grouped


def periodic_probe(parent, certificate, kind, columns, bands, seconds, directory):
    started = monotonic()
    original = decode_tiling(parent["tiling"])
    lifted, baseline = repeat_grouped(
        original, parent["baseline"]["certificates"], columns, bands)
    anchor = {**certificate, "kind": kind}
    revised = [anchor if cert["kind"] == kind else cert for cert in baseline]
    before, after = physical_lines(lifted, 7, baseline), physical_lines(lifted, 7, revised)
    if ([lifted.unlocate((0, 0, kind), cell) for cell in range(lifted.size)]
            != [original.unlocate((0, 0, kind), cell) for cell in range(original.size)]):
        raise ValueError("lifting changed anchor coordinates or cell identities")
    baseline_set = {index for index, line in enumerate(before) if line["covered"]}
    anchored_set = {index for index, line in enumerate(after) if line["covered"]}
    gained, lost = anchored_set - baseline_set, baseline_set - anchored_set
    required = baseline_set | gained
    constraints = make_coverage_constraints(lifted, 7, fixed=[anchor], required_lines=required)

    # Build one relaxation by explicit block enumeration, with periodic kind
    # equality applied only after physical coordinate ownership is reconstructed.
    wanted = {point for line in before for point in points(line["start"], line["direction"])}
    owners = owners_from_unlocate(lifted, wanted)
    independent_lines = []
    physical = []
    for index, line in enumerate(before):
        actual = parts_from_owners(points(line["start"], line["direction"]), owners)
        if actual != line["parts"]:
            raise ValueError("periodic physical line coordinates disagree")
        physical.append({"index": index, **line, "required": index in required,
                         "anchored_covered": index in anchored_set})
        independent_lines.append({"parts": [{**part, "tile": [0, 0, part["kind"]]}
                                              for part in actual],
                                  "required": index in required})
    primary, labels, counts = make_problem(independent_lines, (0, 0, kind), certificate["targets"])

    # Independently use the runtime's intersection enumeration and safety clauses.
    # The complete new constraint record already replayed the fixed certificate.
    checker, variables, enumerated, _ = coverage_constraints(lifted, 7)
    for (local_kind, mask), variable in variables.items():
        if local_kind == kind:
            checker.add(variable == any(
                target & mask == target for target in certificate["targets"]))
    checker.add([z3.Or([variables[part] for part in enumerated[index]]) for index in required])
    setup_finished = monotonic()
    deadline = setup_finished + seconds
    verdict = bounded_check(primary, list(labels.values()), deadline)
    checked = bounded_check(checker, [], deadline) if verdict != z3.unknown else z3.unknown
    if checked != z3.unknown and checked != verdict:
        raise ValueError("independent necessary-condition models disagree")
    status = ("constraint_relaxation_sat" if verdict == checked == z3.sat else
              "independently_checked_unsat" if verdict == checked == z3.unsat else "unknown")
    core_indices = []
    if verdict == z3.unsat:
        lookup = {str(label): index for index, label in labels.items()}
        core_indices = sorted(lookup[str(label)] for label in primary.unsat_core())
    result = {"schema": "connectplay-anchor-period-probe-v1", "tiling": asdict(lifted), "k": 7,
              "period_multipliers": [columns, bands], "kind_count": lifted.kind_count,
              "anchor_kind": kind, "constraints": constraints,
              "baseline_covered": len(baseline_set), "anchored_covered": len(anchored_set),
              "total": len(before), "gained_lines": sorted(gained), "lost_lines": sorted(lost),
              "required_lines": sorted(required), "physical_lines": physical,
              "primary_verdict": str(verdict), "independent_verdict": str(checked),
              "status": status, "primary_core_indices": core_indices, **counts,
              "setup_seconds": round(setup_finished - started, 3),
              "solver_seconds": round(monotonic() - setup_finished, 3),
              "max_solver_seconds": seconds, "local_oracle_calls": 0,
              "variable_identity": "periodic strategy kind and intersection mask",
              "scope": ("this physical partition, declared fixed capability, "
                        "strategy period, B union G"),
              "capability_scope": ("False means uncounted by declared targets; "
                                   "incidental ability unknown")}
    directory.mkdir(parents=True)
    constraints_sha = write_record(directory / "constraints-compensation.json.gz", constraints)
    result["constraints_file_sha256"] = constraints_sha
    digest = write_record(directory / "probe.json.gz", result)
    return {key: result[key] for key in (
        "period_multipliers", "kind_count", "baseline_covered", "anchored_covered", "total",
        "status", "setup_seconds", "solver_seconds", "primary_verdict", "independent_verdict"
    )} | {"path": str(directory.name + "/probe.json.gz"), "sha256": digest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seconds", type=float, default=10)
    args = parser.parse_args()
    if args.seconds <= 0 or args.output.exists():
        parser.error("positive budget and new output directory required")
    os.nice(19)
    affinity = sorted(os.sched_getaffinity(0))[:2]
    os.sched_setaffinity(0, set(affinity))
    z3.set_param("parallel.enable", False)
    matrix, matrix_sha = read_bound(args.matrix)
    root = Path(__file__).resolve().parents[1]
    args.output.mkdir(parents=True)
    source_files = ("tools/probe_anchor_periods.py", "tools/audit_physical_anchor.py",
                    "src/connectplay/block_coverage.py", "src/connectplay/block_grouped.py",
                    "src/connectplay/block_search.py", "src/connectplay/game.py",
                    "tools/search_joint_coverage.py", "tools/prepare_anchored_coverage.py")
    manifest = {}
    for name in source_files:
        raw = (root / name).read_bytes()
        manifest[name] = hashlib.sha256(raw).hexdigest()
        snapshot = args.output / "source" / name
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        with snapshot.open("xb") as stream:
            stream.write(raw)
    write_record(args.output / "source-hashes.json", manifest)
    results = {"schema": "connectplay-anchor-period-probe-matrix-v1", "matrix_sha256": matrix_sha,
               "source_hashes": manifest, "cpu_affinity": affinity,
               "max_solver_seconds": args.seconds,
               "windows": [], "periods": []}
    for number in (582, 598):
        row = next(row for row in matrix["cases"] if row["source"]["double_gap_index"] == number)
        source = row["source"]
        parent, _ = read_bound(root / source["parent_path"], source["parent_sha256"])
        proof, _ = read_bound(root / source["proof_path"], source["proof_sha256"])
        certificate, kind = proof["certificate"], row["anchor_kind"]
        verify_defense(decode_tiling(parent["tiling"]).size, certificate)
        for radius in (12, 18):
            result = finite_neighborhood(parent, certificate, kind, args.seconds,
                                         radius=radius, solver_budget_only=True)
            record = {"double_gap_index": number, "source": source, **result}
            name = f"seed-{number:03d}-radius-{radius}.json.gz"
            digest = write_record(args.output / name, record)
            compact = {"seed": number, "radius": radius, "status": result["status"],
                       "enumerated_lines": result["enumerated_lines"],
                       "blocks": result["physical_blocks_with_variables"],
                       "seconds": result["seconds"], "path": name, "sha256": digest}
            results["windows"].append(compact)
            print(json.dumps(compact), flush=True)
        for columns, bands in ((2, 2), (3, 1), (1, 3), (3, 2), (2, 3)):
            name = f"seed-{number:03d}-{columns}x{bands}"
            result = periodic_probe(parent, certificate, kind, columns, bands, args.seconds,
                                    args.output / name)
            compact = {"seed": number, "source": source, **result}
            results["periods"].append(compact)
            print(json.dumps({key: value for key, value in compact.items() if key != "source"}),
                  flush=True)
    results["period_status_counts"] = dict(Counter(row["status"] for row in results["periods"]))
    write_record(args.output / "matrix.json", results)
    print(json.dumps(results["period_status_counts"]), flush=True)


if __name__ == "__main__":
    main()
