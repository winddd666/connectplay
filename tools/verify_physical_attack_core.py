"""Replay a tiny local attack and independently check a physical mandatory-line core."""

import argparse
import hashlib
import json
import os
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from time import monotonic

import z3

from connectplay.block_grouped import decode_tiling, verify_local_certificate
from tools.prepare_anchored_coverage import read_bound, write_record


def verify(packet, seconds=10):
    tiling = decode_tiling(packet["tiling"])
    anchor = tuple(packet["anchor_tile"])
    witness = packet["attack"]["witness"]
    count = verify_local_certificate(tiling.size, witness["targets"], witness["attack"], False)
    if count != witness["checked_states"]:
        raise ValueError("small attack replay count differs")
    reconstructed = []
    for line in packet["lines"]:
        parts = {}
        for step in range(7):
            point = tuple(line["start"][j] + step * line["direction"][j] for j in range(2))
            tile, kind, cell = tiling.locate(point)
            part = parts.setdefault(tuple(tile), {"tile": list(tile), "kind": kind,
                                                 "mask": 0, "points": []})
            part["mask"] |= 1 << cell
            part["points"].append(list(point))
        actual = [parts[tile] for tile in sorted(parts)]
        if actual != line["parts"]:
            raise ValueError("physical line mask, tile or coordinate was changed")
        if not any(target & part["mask"] == target for part in actual
                   for target in packet["baseline_targets"][str(part["kind"])]):
            raise ValueError("claimed core line is outside the stored baseline coverage")
        reconstructed.append(actual)
    pool = sorted({(tuple(part["tile"]), part["mask"]) for line in reconstructed
                   for part in line if part["mask"].bit_count() >= 2})
    by_tile = defaultdict(list)
    for tile, mask in pool:
        by_tile[tile].append(mask)
    variables = {key: z3.Bool(str(key)) for key in pool}
    common = []
    for tile, masks in by_tile.items():
        pairs = [mask for mask in masks if mask.bit_count() == 2]
        for a, b in combinations(pairs, 2):
            if a & b:
                common.append(z3.Or(z3.Not(variables[tile, a]), z3.Not(variables[tile, b])))
        for triple in (mask for mask in masks if mask.bit_count() == 3):
            crossing = [pair for pair in pairs if (pair & triple).bit_count() == 1]
            for a, b in combinations(crossing, 2):
                if not a & b:
                    common.append(z3.Or([z3.Not(variables[tile, mask]) for mask in (triple, a, b)]))
    attack_tile = tuple(packet["attack"]["tile"])
    # The final tiny packet uses exact targets; no subset-lifting lemma is needed.
    attack_clause = z3.Or([z3.Not(variables[attack_tile, target]) for target in witness["targets"]])
    obligations = [z3.Or([variables[tuple(part["tile"]), part["mask"]] for part in line
                          if part["mask"].bit_count() >= 2]) for line in reconstructed]
    obligations.append(attack_clause)
    rows = []
    for item in packet["anchors"]:
        started = monotonic()
        solver = z3.Solver()
        solver.add(common)
        for (tile, mask), variable in variables.items():
            if tile == anchor:
                solver.add(variable == any(target & mask == target for target in item["targets"]))
        labels = [z3.Bool(f"mandatory_{i}") for i in range(len(obligations))]
        solver.add([z3.Implies(label, clause)
                    for label, clause in zip(labels, obligations, strict=True)])

        def check(assumptions, bounded_solver=solver, start=started):
            remaining = seconds - (monotonic() - start)
            if remaining <= 0:
                return z3.unknown
            bounded_solver.set(timeout=max(1, int(1000 * remaining)))
            return bounded_solver.check(*assumptions)

        verdict = check(labels)
        if verdict != z3.unsat:
            raise ValueError("tiny complete core is not independently UNSAT")
        removals = [str(check(labels[:i] + labels[i + 1:])) for i in range(len(labels))]
        rows.append({"seed": item["seed"], "verdict": str(verdict),
                     "leave_one_out": removals,
                     "inclusion_minimal": all(r == "sat" for r in removals),
                     "seconds": round(monotonic() - started, 3)})
    return {"schema": "connectplay-physical-small-core-verification-v1", "anchors": rows,
            "lines": len(reconstructed), "attack_replayed_states": count,
            "variables": len(variables), "physical_blocks": len(by_tile),
            "necessary_safety_clauses": len(common),
            "scope": packet["scope"], "minimality": "inclusion only; no minimum-cardinality claim"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seconds", type=float, default=10)
    args = parser.parse_args()
    os.nice(19)
    os.sched_setaffinity(0, set(sorted(os.sched_getaffinity(0))[:2]))
    packet, digest = read_bound(args.packet)
    result = {"packet_sha256": digest, **verify(packet, args.seconds),
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    write_record(args.output, result)
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
