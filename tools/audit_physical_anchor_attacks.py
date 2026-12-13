"""Transfer hash-bound checked attacks to independent physical blocks in finite windows."""

import argparse
import hashlib
import json
import os
from collections import defaultdict
from itertools import product
from pathlib import Path
from time import monotonic

import z3

from connectplay.block_grouped import decode_tiling
from connectplay.game import DIRECTIONS
from tools.audit_physical_anchor import (
    bounded_check,
    covered,
    make_problem,
    owners_from_unlocate,
    parts_from_locate,
    parts_from_owners,
    points,
)
from tools.prepare_anchored_coverage import read_bound, write_record


def fingerprint(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def support_masks(masks, target):
    """A selected protected subset q blocks attack target a exactly when q is inside a."""
    return tuple(mask for mask in masks if mask & target == mask)


def add_attacks(solver, lines, attacks, selected=None):
    pool = sorted({(tuple(part["tile"]), part["mask"]) for line in lines
                   for part in line["parts"] if part["mask"].bit_count() >= 2})
    variables = {key: z3.Bool("physical_" + json.dumps(key, separators=(",", ":"))) for key in pool}
    by_tile = defaultdict(list)
    for tile, mask in pool:
        by_tile[tile].append(mask)
    chosen = None if selected is None else {(tuple(row["tile"]), row["fingerprint_sha256"])
                                            for row in selected}
    labels, details = {}, {}
    support_cache = {}
    for tile, masks in sorted(by_tile.items()):
        for attack in attacks:
            digest, targets = attack["fingerprint_sha256"], attack["witness"]["targets"]
            if chosen is not None and (tile, digest) not in chosen:
                continue
            key = tuple(masks), tuple(targets)
            if key not in support_cache:
                support_cache[key] = [support_masks(masks, target) for target in targets]
            supports = support_cache[key]
            if not all(supports):
                continue
            index = len(labels)
            label = z3.Bool(f"attack_{index}")
            labels[index] = label
            clause = z3.Or([z3.Not(z3.Or([variables[tile, mask] for mask in matching]))
                            for matching in supports])
            solver.add(z3.Implies(label, clause))
            details[index] = {"tile": list(tile), "fingerprint_sha256": digest,
                              "targets": targets, "support_masks": [list(s) for s in supports]}
    return labels, details


def validate_pool(pool, evidence):
    """Recheck exact witness membership in full immutable terminal artifacts; no DAG replay."""
    source_members = {}
    for source in pool["sources"]:
        record, digest = read_bound(evidence / source["path"], source["sha256"])
        if (record["status"] != "infeasible" or record["certificates"] is not None
                or record["coverage"] is not None or record["unresolved"]
                or record["constraints_sha256"] != source["constraints_sha256"]
                or record["final_verification_seconds"] <= 0):
            raise ValueError("source is not the completely checked terminal problem")
        source_members[digest] = {fingerprint(witness) for witness in record["attack_pool"]}
    chosen = {}
    for item in pool["attacks"]:
        digest, witness = item["fingerprint_sha256"], item["witness"]
        if (digest != fingerprint(witness) or not item["sources"] or any(
                digest not in source_members[source["result_sha256"]]
                for source in item["sources"])):
            raise ValueError("attack fingerprint or completed source membership differs")
        targets = tuple(witness["targets"])
        if targets not in chosen or witness["checked_states"] < chosen[targets]["witness"][
                "checked_states"]:
            chosen[targets] = item
    return sorted(chosen.values(), key=lambda item: tuple(item["witness"]["targets"]))


def investigate(parent, certificate, kind, radius, seconds, attacks):
    started = monotonic()
    tiling, anchor = decode_tiling(parent["tiling"]), (0, 0, kind)
    baseline = {c["kind"]: c["targets"] for c in parent["baseline"]["certificates"]}
    protected = certificate["targets"]
    cells = [tiling.unlocate(anchor, cell) for cell in range(tiling.size)]
    xmin, xmax = min(x for x, _ in cells), max(x for x, _ in cells)
    ymin, ymax = min(y for _, y in cells), max(y for _, y in cells)
    starts = list(product(range(xmin - radius, xmax + radius + 1),
                          range(ymin - radius, ymax + radius + 1), DIRECTIONS))
    wanted = {point for x, y, direction in starts for point in points((x, y), direction)}
    owners = owners_from_unlocate(tiling, wanted)
    lines = []
    for x, y, direction in starts:
        parts = parts_from_owners(points((x, y), direction), owners)
        before = covered(parts, baseline, anchor, baseline[kind])
        after = covered(parts, baseline, anchor, protected)
        lines.append({"start": [x, y], "direction": list(direction), "parts": parts,
                      "baseline_covered": before, "single_anchor_covered": after,
                      "required": before or after})
    solver, line_labels, counts = make_problem(lines, anchor, protected)
    attack_labels, details = add_attacks(solver, lines, attacks)
    setup = monotonic()
    deadline = setup + seconds
    assumptions = [*line_labels.values(), *attack_labels.values()]
    verdict = bounded_check(solver, assumptions, deadline)
    result = {"anchor_tile": list(anchor), "radius": radius, "enumerated_lines": len(lines),
              "required_lines": len(line_labels), "attack_instances": len(attack_labels),
              "primary_verdict": str(verdict), **counts,
              "status": "necessary_relaxation_sat" if verdict == z3.sat else "unknown"}
    if verdict == z3.unsat:
        names = {str(label): ("line", index) for index, label in line_labels.items()}
        names.update({str(label): ("attack", index) for index, label in attack_labels.items()})
        core = list(solver.unsat_core())
        for label in core.copy():
            smaller = [item for item in core if str(item) != str(label)]
            if bounded_check(solver, smaller, deadline) == z3.unsat:
                core = smaller
            if monotonic() >= deadline:
                break
        line_indices = sorted(names[str(label)][1] for label in core
                              if names[str(label)][0] == "line")
        core_attacks = [details[names[str(label)][1]] for label in core
                        if names[str(label)][0] == "attack"]
        independent = []
        for index in line_indices:
            line = lines[index]
            actual = parts_from_locate(tiling, points(line["start"], line["direction"]))
            if actual != line["parts"] or not (covered(actual, baseline, anchor, baseline[kind])
                                               or covered(actual, baseline, anchor, protected)):
                raise ValueError("independent physical core coordinates or obligations differ")
            independent.append({**line, "parts": actual})
        checker, check_lines, check_counts = make_problem(independent, anchor, protected)
        check_attacks, check_details = add_attacks(checker, independent, attacks, core_attacks)
        recheck = bounded_check(checker, [*check_lines.values(), *check_attacks.values()], deadline)
        result.update(status="independently_checked_unsat" if recheck == z3.unsat else
                      "unsat_pending_independent_core", independent_core_verdict=str(recheck),
                      core_lines=independent, core_line_indices=line_indices,
                      primary_core_attacks=core_attacks, independent_core_counts=check_counts,
                      independent_core_attacks=list(check_details.values()))
    result.update(setup_seconds=round(setup - started, 3),
                  solver_seconds=round(monotonic() - setup, 3), max_solver_seconds=seconds)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pool-sha256", required=True)
    parser.add_argument("--seconds", type=float, default=10)
    args = parser.parse_args()
    if args.output.exists() or args.seconds <= 0:
        parser.error("new output and positive solver budget required")
    os.nice(19)
    affinity = sorted(os.sched_getaffinity(0))[:2]
    os.sched_setaffinity(0, set(affinity))
    z3.set_param("parallel.enable", False)
    matrix, matrix_sha = read_bound(args.matrix)
    pool, pool_sha = read_bound(args.evidence / "terminal-attack-pool.json.gz", args.pool_sha256)
    attacks = validate_pool(pool, args.evidence)
    root = Path(__file__).resolve().parents[1]
    args.output.mkdir(parents=True)
    rows = []
    for number in (582, 598):
        item = next(row for row in matrix["cases"] if row["source"]["double_gap_index"] == number)
        source = item["source"]
        parent, _ = read_bound(root / source["parent_path"], source["parent_sha256"])
        proof, _ = read_bound(root / source["proof_path"], source["proof_sha256"])
        for radius in (6, 12):
            result = investigate(parent, proof["certificate"], item["anchor_kind"], radius,
                                 args.seconds, attacks)
            name = f"seed-{number:03d}-radius-{radius}.json.gz"
            digest = write_record(args.output / name, {"seed": number, "source": source, **result})
            row = {"seed": number, "radius": radius, "status": result["status"],
                   "core_lines": len(result.get("core_lines", [])),
                   "core_attacks": len(result.get("independent_core_attacks", [])),
                   "setup_seconds": result["setup_seconds"],
                   "solver_seconds": result["solver_seconds"], "path": name, "sha256": digest}
            rows.append(row)
            print(json.dumps(row), flush=True)
    write_record(args.output / "matrix.json", {
        "schema": "connectplay-physical-anchor-attack-audit-v1", "matrix_sha256": matrix_sha,
        "attack_pool_sha256": pool_sha, "unique_target_families": len(attacks),
        "cpu_affinity": affinity, "rows": rows,
        "source_replay_scope": "exact attack membership in fully replayed terminal result hashes",
        "source_results": pool["sources"],
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "scope": ("same physical partition and declared anchor capability; "
                  "arbitrary neighbor policies"),
        "incidental_capabilities": "unclaimed; larger strategy periods are not identified here"})


if __name__ == "__main__":
    main()
