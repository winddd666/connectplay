"""Compute conditional geometry for five new target families without replaying large proofs."""

import argparse
import hashlib
import json
import os
from dataclasses import asdict
from pathlib import Path
from time import monotonic

import z3

from connectplay.block_coverage import coverage_constraints, physical_lines
from connectplay.block_grouped import decode_tiling
from tools.audit_physical_anchor import (
    bounded_check,
    make_problem,
    owners_from_unlocate,
    parts_from_owners,
    points,
)
from tools.prepare_anchored_coverage import read_bound, write_record
from tools.search_joint_coverage import repeat_grouped


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def prepare(parent, item, occurrence, columns, bands, seconds):
    original = decode_tiling(parent["tiling"])
    kind = occurrence["kind"]
    tiling, baseline = repeat_grouped(original, parent["baseline"]["certificates"], columns, bands)
    targets = item["candidate"]["requested"]
    old_cert = {"kind": kind, "targets": item["seed_targets"]}
    new_cert = {"kind": kind, "targets": targets}
    old = [old_cert if cert["kind"] == kind else cert for cert in baseline]
    new = [new_cert if cert["kind"] == kind else cert for cert in baseline]
    before, previous, after = [physical_lines(tiling, 7, certs) for certs in (baseline, old, new)]
    b = {i for i, line in enumerate(before) if line["covered"]}
    o = {i for i, line in enumerate(previous) if line["covered"]}
    c = {i for i, line in enumerate(after) if line["covered"]}
    if not o < c:
        raise ValueError("enhanced targets failed strict inclusion of old physical coverage")
    gained, lost, required = c - b, b - c, b | c
    wanted = {point for line in before for point in points(line["start"], line["direction"])}
    owners = owners_from_unlocate(tiling, wanted)
    independent, blockers = [], []
    for index, line in enumerate(before):
        actual = parts_from_owners(points(line["start"], line["direction"]), owners)
        if actual != line["parts"]:
            raise ValueError("enhanced geometry differs under independent block enumeration")
        independent.append({"parts": [{**part, "tile": [0, 0, part["kind"]]}
                                       for part in actual], "required": index in required})
        substantial = [part for part in actual if part["mask"].bit_count() >= 2]
        if index in lost and len(substantial) == 1 and substantial[0]["kind"] == kind:
            if any(target & substantial[0]["mask"] == target for target in targets):
                raise ValueError("a claimed blocker is covered by enhanced declared targets")
            blockers.append({"index": index, **line})
    primary, variables, intersections, _ = coverage_constraints(tiling, 7)
    for (typ, mask), variable in variables.items():
        if typ == kind:
            primary.add(variable == any(target & mask == target for target in targets))
    primary.add([z3.Or([variables[p] for p in intersections[index]]) for index in required])
    checker, labels, counts = make_problem(independent, (0, 0, kind), targets)
    started = monotonic()
    deadline = started + seconds
    verdict = bounded_check(primary, [], deadline)
    checked = bounded_check(checker, list(labels.values()), deadline)
    if checked != z3.unknown and verdict != z3.unknown and verdict != checked:
        raise ValueError("independent enhanced necessary-condition models disagree")
    status = ("conditional_necessary_sat" if verdict == checked == z3.sat else
              "conditional_necessary_unsat" if verdict == checked == z3.unsat else "unknown")
    core = []
    if checked == z3.unsat:
        lookup = {str(label): index for index, label in labels.items()}
        core = sorted(lookup[str(label)] for label in checker.unsat_core())
        for index in core.copy():
            smaller = [item for item in core if item != index]
            if bounded_check(checker, [labels[i] for i in smaller], deadline) == z3.unsat:
                core = smaller
            if monotonic() >= deadline:
                break
    return {"tiling": asdict(tiling), "k": 7, "period_multipliers": [columns, bands],
            "anchor_kind": kind, "anchor_cells": [list(tiling.unlocate((0, 0, kind), cell))
                                                   for cell in range(tiling.size)],
            "declared_new_targets": targets, "declared_old_targets": item["seed_targets"],
            "geometry_sha256": digest({"tiling": asdict(tiling), "k": 7}),
            "physical_lines_sha256": digest(physical_lines(tiling, 7)),
            "baseline_covered": len(b), "old_anchor_covered": len(o), "new_anchor_covered": len(c),
            "total": len(before), "gained_lines": sorted(gained), "lost_lines": sorted(lost),
            "newly_recovered_old_losses": sorted((b - o) & c),
            "gained_from_old_anchor": sorted(c - o), "lost_from_old_anchor": sorted(o - c),
            "required_lines": sorted(required), "single_block_blockers": blockers,
            "physical_obligations": [{"index": i, **before[i], "old_covered": i in o,
                                      "new_covered": i in c}
                                     for i in sorted(gained | lost | (c - o))],
            "status": status, "primary_verdict": str(verdict), "independent_verdict": str(checked),
            "required_core_indices": core,
            "core_physical_lines": [{"index": i, **before[i]} for i in core],
            "solver_seconds": round(monotonic() - started, 3), "max_solver_seconds": seconds,
            "local_oracle_calls": 0, **counts,
            "evidence_status": "pending individual target-export replay; conditional on requested",
            "proof_reference": item["answer"], "replay_reference": item["replay_remote"],
            "scope": "same partition and stated period; new declared ability and B union G"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bindings", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--bindings-sha256", required=True)
    parser.add_argument("--seconds", type=float, default=10)
    args = parser.parse_args()
    if args.output.exists() or args.seconds <= 0:
        parser.error("new output and positive solver budget required")
    os.nice(19)
    affinity = sorted(os.sched_getaffinity(0))[:2]
    os.sched_setaffinity(0, set(affinity))
    z3.set_param("parallel.enable", False)
    bindings, binding_sha = read_bound(args.bindings, args.bindings_sha256)
    root = Path(__file__).resolve().parents[1]
    args.output.mkdir(parents=True)
    rows = []
    for item in bindings["items"]:
        number = item["answer"]["seed"]
        occurrence = sorted(item["occurrences"], key=lambda row: (row["case"], row["kind"]))[0]
        source = item["source_geometries"][occurrence["case"]]
        parent, _ = read_bound(root / source["path"], source["sha256"])
        old = item["seed_proof_source"]
        proof, _ = read_bound(root / old["path"], old["sha256"])
        if set(proof["certificate"]["targets"]) != set(item["seed_targets"]):
            raise ValueError("old seed identity does not match the binding")
        if not set(item["seed_targets"]) < set(item["candidate"]["requested"]):
            raise ValueError("this batch only supports declared target additions without removals")
        periods = [(2, 1), (1, 2), (2, 2)] if number == 37 else [(1, 1)]
        for columns, bands in periods:
            record = {"seed": number, "source_geometry": source, "source_occurrence": occurrence,
                      "binding_sha256": binding_sha, **prepare(
                          parent, item, occurrence, columns, bands, args.seconds)}
            name = f"seed-{number:03d}-{columns}x{bands}.json.gz"
            sha = write_record(args.output / name, record)
            row = {key: record[key] for key in (
                "seed", "period_multipliers", "baseline_covered", "old_anchor_covered",
                "new_anchor_covered", "total", "status", "solver_seconds")}
            row.update(single_block_blockers=len(record["single_block_blockers"]),
                       path=name, sha256=sha)
            rows.append(row)
            print(json.dumps(row), flush=True)
    write_record(args.output / "matrix.json", {
        "schema": "connectplay-enhanced-anchor-conditional-preflight-v1",
        "binding_sha256": binding_sha, "binding_file": str(args.bindings), "rows": rows,
        "source_target_matrix_sha256": bindings["matrix_sha256"],
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "cpu_affinity": affinity,
        "evidence_status": "await actual targets from bound guarded replay"})


if __name__ == "__main__":
    main()
