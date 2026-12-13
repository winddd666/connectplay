"""Audit fixed-anchor obstructions without identifying different physical blocks."""

import argparse
import hashlib
import json
import os
from collections import Counter, defaultdict
from itertools import combinations, product
from pathlib import Path
from time import monotonic

import z3

from connectplay.block_grouped import decode_tiling
from connectplay.game import DIRECTIONS
from tools.prepare_anchored_coverage import read_bound, write_record


def points(start, direction):
    return [(start[0] + step * direction[0], start[1] + step * direction[1])
            for step in range(7)]


def owners_from_unlocate(tiling, wanted):
    """Enumerate physical blocks directly, independently of locate()."""
    template = [tiling.unlocate((0, 0, kind), cell) for kind in range(tiling.kind_count)
                for cell in range(tiling.size)]
    px, py = tiling.period
    xmin, xmax = min(x for x, _ in wanted), max(x for x, _ in wanted)
    ymin, ymax = min(y for _, y in wanted), max(y for _, y in wanted)
    cx0, cx1 = (xmin - max(x for x, _ in template)) // px - 1, (
        xmax - min(x for x, _ in template)) // px + 1
    cy0, cy1 = (ymin - max(y for _, y in template)) // py - 1, (
        ymax - min(y for _, y in template)) // py + 1
    owners = {}
    for cx, cy, kind, cell in product(range(cx0, cx1 + 1), range(cy0, cy1 + 1),
                                      range(tiling.kind_count), range(tiling.size)):
        tile = (cx, cy, kind)
        point = tiling.unlocate(tile, cell)
        if point in wanted:
            if point in owners:
                raise ValueError("physical block enumeration overlaps")
            owners[point] = tile, cell
    if set(owners) != wanted:
        raise ValueError("physical block enumeration lost a required coordinate")
    return owners


def parts_from_owners(line_points, owners):
    parts = {}
    for point in line_points:
        tile, cell = owners[point]
        part = parts.setdefault(tile, {"tile": list(tile), "kind": tile[2], "mask": 0,
                                       "points": []})
        part["mask"] |= 1 << cell
        part["points"].append(list(point))
    return [parts[tile] for tile in sorted(parts)]


def parts_from_locate(tiling, line_points):
    owners = {}
    for point in line_points:
        tile, kind, cell = tiling.locate(point)
        if kind != tile[2]:
            raise ValueError("physical tile and local kind disagree")
        owners[point] = tuple(tile), cell
    return parts_from_owners(line_points, owners)


def covered(parts, baseline, anchor, protected):
    return any(target & part["mask"] == target for part in parts
               for target in (protected if tuple(part["tile"]) == anchor else
                              baseline[part["kind"]]))


def make_problem(lines, anchor, protected):
    """Only the two stated necessary local safety families are used."""
    pool = sorted({(tuple(part["tile"]), part["mask"]) for line in lines
                   for part in line["parts"] if part["mask"].bit_count() >= 2})
    variables = {key: z3.Bool("physical_" + json.dumps(key, separators=(",", ":"))) for key in pool}
    solver = z3.Solver()
    by_tile = defaultdict(list)
    for tile, mask in pool:
        by_tile[tile].append(mask)
        if tile == anchor:
            solver.add(variables[tile, mask] == any(
                target & mask == target for target in protected))
    pair_clauses = triple_clauses = 0
    for tile, masks in by_tile.items():
        pairs = [mask for mask in masks if mask.bit_count() == 2]
        for left, right in combinations(pairs, 2):
            if left & right:
                solver.add(z3.Or(z3.Not(variables[tile, left]), z3.Not(variables[tile, right])))
                pair_clauses += 1
        for triple in (mask for mask in masks if mask.bit_count() == 3):
            crossing = [pair for pair in pairs if (pair & triple).bit_count() == 1]
            for left, right in combinations(crossing, 2):
                if not left & right:
                    solver.add(z3.Or([z3.Not(variables[tile, target])
                                      for target in (triple, left, right)]))
                    triple_clauses += 1
    labels = {}
    for index, line in enumerate(lines):
        if line["required"]:
            label = z3.Bool(f"required_{index}")
            labels[index] = label
            solver.add(z3.Implies(label, z3.Or([
                variables[tuple(part["tile"]), part["mask"]] for part in line["parts"]
                if part["mask"].bit_count() >= 2])))
    return solver, labels, {"physical_blocks_with_variables": len(by_tile),
                            "variables": len(variables), "pair_clauses": pair_clauses,
                            "triple_clauses": triple_clauses}


def bounded_check(solver, assumptions, deadline):
    remaining = deadline - monotonic()
    if remaining <= 0:
        return z3.unknown
    solver.set(timeout=max(1, int(remaining * 1000)))
    return solver.check(*assumptions)


def finite_neighborhood(parent, certificate, kind, seconds, *, radius=6, solver_budget_only=False):
    started = monotonic()
    deadline = started + seconds
    tiling = decode_tiling(parent["tiling"])
    anchor = (0, 0, kind)
    baseline = {cert["kind"]: cert["targets"] for cert in parent["baseline"]["certificates"]}
    protected = certificate["targets"]
    cells = [tiling.unlocate(anchor, cell) for cell in range(tiling.size)]
    xmin, xmax = min(x for x, _ in cells), max(x for x, _ in cells)
    ymin, ymax = min(y for _, y in cells), max(y for _, y in cells)
    starts = [(x, y, direction) for x, y, direction in product(
        range(xmin - radius, xmax + radius + 1),
        range(ymin - radius, ymax + radius + 1), DIRECTIONS)]
    wanted = {point for x, y, direction in starts for point in points((x, y), direction)}
    owners = owners_from_unlocate(tiling, wanted)
    lines = []
    for x, y, direction in starts:
        line_points = points((x, y), direction)
        parts = parts_from_owners(line_points, owners)
        before = covered(parts, baseline, anchor, baseline[kind])
        after = covered(parts, baseline, anchor, protected)
        lines.append({"start": [x, y], "direction": list(direction), "parts": parts,
                      "baseline_covered": before, "single_anchor_covered": after,
                      "required": before or (after and not before)})
    solver, labels, counts = make_problem(lines, anchor, protected)
    setup_finished = monotonic()
    if solver_budget_only:
        deadline = setup_finished + seconds
    verdict = bounded_check(solver, list(labels.values()), deadline)
    result = {"anchor_tile": list(anchor), "anchor_cells": [list(point) for point in cells],
              "anchor_bbox": [xmin, ymin, xmax, ymax],
              "start_window_inclusive": [xmin - radius, ymin - radius,
                                          xmax + radius, ymax + radius],
              "radius": radius, "solver_budget_only": solver_budget_only,
              "setup_seconds": round(setup_finished - started, 3),
              "enumerated_lines": len(lines), "required_lines": len(labels),
              "baseline_covered": sum(line["baseline_covered"] for line in lines),
              "single_anchor_gains": [line for line in lines if line["single_anchor_covered"]
                                      and not line["baseline_covered"]],
              "single_anchor_losses": [line for line in lines if line["baseline_covered"]
                                       and not line["single_anchor_covered"]],
              **counts, "primary_verdict": str(verdict),
              "status": "necessary_relaxation_sat" if verdict == z3.sat else "unknown",
              "variables_identify": "complete physical (period_x, period_y, kind) tile and mask"}
    if verdict == z3.unsat:
        lookup = {str(label): index for index, label in labels.items()}
        core = sorted(lookup[str(label)] for label in solver.unsat_core())
        for index in core.copy():
            smaller = [item for item in core if item != index]
            if bounded_check(solver, [labels[item] for item in smaller], deadline) == z3.unsat:
                core = smaller
            if monotonic() >= deadline:
                break
        independent = []
        for index in core:
            line = lines[index]
            actual = parts_from_locate(tiling, points(line["start"], line["direction"]))
            if actual != line["parts"]:
                raise ValueError("independent coordinate ownership differs")
            before = covered(actual, baseline, anchor, baseline[kind])
            after = covered(actual, baseline, anchor, protected)
            if not before and not after:
                raise ValueError("core silently added a nonrequired physical line")
            independent.append({**line, "parts": actual, "required": True})
        checker, assumptions, check_counts = make_problem(independent, anchor, protected)
        verified = bounded_check(checker, list(assumptions.values()), deadline)
        result.update(core_lines=independent, core_indices=core,
                      independent_core_verdict=str(verified), independent_core_counts=check_counts,
                      status="independently_checked_unsat" if verified == z3.unsat else
                      "unsat_pending_independent_core")
    result["seconds"] = round(monotonic() - started, 3)
    result["max_seconds"] = seconds
    return result


def nonalias_blockers(row, root):
    data = {}
    for name in ("gain", "baseline", "obligations"):
        descriptor = row["files"][name]
        data[name], _ = read_bound(root / row["name"] / descriptor["path"], descriptor["sha256"])
    tiling = decode_tiling(data["baseline"]["tiling"])
    fixed = data["gain"]["fixed"][0]
    kind, targets = fixed["kind"], fixed["certificate"]["targets"]
    baseline = {cert["kind"]: cert["targets"] for cert in data["baseline"]["certificates"]}
    by_index = {line["index"]: line for line in data["obligations"]["lines"]}
    candidates = [by_index[index] for index in row["lost_lines"]]
    wanted = {point for line in candidates for point in points(line["start"], line["direction"])}
    owners = owners_from_unlocate(tiling, wanted)
    blockers = []
    for line in candidates:
        actual = parts_from_owners(points(line["start"], line["direction"]), owners)
        # The existing artifact orders by physical tile then kind, as does this audit.
        if actual != line["parts"]:
            raise ValueError("stored loss coordinates disagree with independent block enumeration")
        substantial = [part for part in actual if part["mask"].bit_count() >= 2]
        if len(substantial) != 1 or substantial[0]["kind"] != kind:
            continue
        part = substantial[0]
        if (any(target & part["mask"] == target for target in targets)
                or not any(target & part["mask"] == target for target in baseline[kind])):
            raise ValueError("claimed unavoidable loss is not a declared-capability loss")
        cx, cy, _ = part["tile"]
        dx, dy = -cx * tiling.period[0], -cy * tiling.period[1]
        start = [line["start"][0] + dx, line["start"][1] + dy]
        normalized = parts_from_locate(tiling, points(start, line["direction"]))
        multi = [part for part in normalized if part["mask"].bit_count() >= 2]
        if (len(multi) != 1 or multi[0]["tile"] != [0, 0, kind]
                or multi[0]["mask"] != substantial[0]["mask"]):
            raise ValueError("normalizing the obstruction changed its physical anchor")
        blockers.append({"original_index": line["index"], "start": start,
                         "direction": line["direction"], "parts": normalized,
                         "translation": [dx, dy], "anchor_intersection": multi[0]["mask"]})
    return {"name": row["name"], "double_gap_index": row["source"]["double_gap_index"],
            "period_multipliers": row["period_multipliers"],
            "fixed_certificate_sha256": fixed["certificate_sha256"],
            "blocker_count": len(blockers), "blockers": blockers}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seconds", type=float, default=10)
    args = parser.parse_args()
    if args.seconds <= 0 or args.output.exists():
        parser.error("positive budget and a new output path are required")
    os.nice(19)
    affinity = sorted(os.sched_getaffinity(0))[:2]
    os.sched_setaffinity(0, set(affinity))
    z3.set_param("parallel.enable", False)
    matrix, matrix_sha = read_bound(args.matrix)
    root = args.matrix.resolve().parent
    repository = Path(__file__).resolve().parents[1]
    blockers = [nonalias_blockers(row, root) for row in matrix["cases"]]
    results = []
    for number in (582, 584, 598, 616):
        row = next(row for row in matrix["cases"] if row["source"]["double_gap_index"] == number)
        source = row["source"]
        parent, _ = read_bound(repository / source["parent_path"], source["parent_sha256"])
        proof, _ = read_bound(repository / source["proof_path"], source["proof_sha256"])
        result = finite_neighborhood(parent, proof["certificate"], row["anchor_kind"], args.seconds)
        results.append({"double_gap_index": number, "source": source, **result})
        print(json.dumps({"seed": number, "status": result["status"],
                          "seconds": result["seconds"], "lines": result["enumerated_lines"],
                          "blocks": result["physical_blocks_with_variables"],
                          "core": len(result.get("core_lines", []))}), flush=True)
    report = {"schema": "connectplay-physical-anchor-audit-v1", "matrix_sha256": matrix_sha,
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "cpu_affinity": affinity, "nonalias_blockers": blockers, "neighborhoods": results,
              "blocker_case_count": sum(row["blocker_count"] > 0 for row in blockers),
              "neighborhood_statuses": dict(Counter(row["status"] for row in results)),
              "scope": ("same disjoint physical partition and certificate-declared anchored "
                        "coverage; all neighboring physical blocks may have different strategies; "
                        "no claim about "
                        "undeclared incidental fixed-policy capabilities or different partitions")}
    write_record(args.output, report)
    print(json.dumps({"blocker_cases": report["blocker_case_count"],
                      "neighborhoods": report["neighborhood_statuses"]}), flush=True)


if __name__ == "__main__":
    main()
