"""Independently enumerate coverage unions for the finite pilot strategy library."""

import argparse
import gzip
import hashlib
import json
from itertools import product
from pathlib import Path

from connectplay.block_coverage import line_report, verify_partial
from connectplay.block_search import BandTiling, intersections, replay_local


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("library_results", type=Path)
    parser.add_argument("swaps", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    solutions = args.output.parent / "library-exact"
    solutions.mkdir()
    entries = {}
    for path in sorted(args.source.glob("*/result.json.gz")):
        record = json.loads(gzip.decompress(path.read_bytes()))
        for c in record["certificates"]:
            entries[tuple(sorted(c["targets"]))] = c
    swaps = json.loads(gzip.decompress(args.swaps.read_bytes()))
    for row in swaps["trials"]:
        if row["status"] == "safe":
            entries[tuple(sorted(row["targets"]))] = {
                "targets": row["targets"], "defense": row["choices"],
                "checked_states": row["checked_states"]}
    for cert in entries.values():
        assert replay_local(12, cert["targets"], cert["defense"], True) == cert["checked_states"]
    output = []
    for path in sorted(args.library_results.glob("*.json.gz")):
        raw = path.read_bytes()
        row = json.loads(gzip.decompress(raw))
        tiling = BandTiling.from_dict(row["tiling"])
        lines = intersections(tiling, row["k"])
        kinds = 1 if tiling.shared else len(tiling.signs) * tiling.column_period
        domains, representatives = [], []
        for kind in range(kinds):
            masks = {}
            for targets in entries:
                coverage = sum(1 << index for index, line in enumerate(lines)
                               if any(typ == kind and t & mask == t
                                      for typ, mask in line for t in targets))
                masks.setdefault(coverage, targets)
            # Subset coverages cannot improve any union, independent of other kinds.
            domains.append(sorted(m for m in masks
                                  if not any(m != n and m & n == m for n in masks)))
            representatives.append(masks)
        optimum = evaluated = 0
        best_assignment = None
        for assignment in product(*domains):
            union = 0
            for mask in assignment:
                union |= mask
            if best_assignment is None or union.bit_count() > optimum:
                optimum, best_assignment = union.bit_count(), assignment
            evaluated += 1
        assert optimum >= row["coverage"]["covered"]
        if row["status"] == "library_optimal":
            assert optimum == row["coverage"]["covered"]
        assert len(entries) == row["library_size"]
        certs = [{**entries[representatives[kind][mask]], "kind": kind}
                 for kind, mask in enumerate(best_assignment)]
        solution = {"schema": row["schema"], "tiling": row["tiling"], "k": row["k"],
                    "certificates": certs, "coverage": line_report(tiling, row["k"], certs),
                    "status": "library_enumerated", "library_size": len(entries),
                    "parent_sha256": hashlib.sha256(raw).hexdigest()}
        assert solution["coverage"]["covered"] == optimum
        verify_partial(solution)
        (solutions / path.name).write_bytes(gzip.compress(
            json.dumps(solution, separators=(",", ":")).encode(), mtime=0))
        output.append({"case": path.name.removesuffix(".json.gz"), "library_size": len(entries),
                       "previous_coverage": row["coverage"]["covered"],
                       "optimum_within_library": optimum, "total": len(lines),
                       "assignments_after_dominance": evaluated,
                       "parent_sha256": hashlib.sha256(raw).hexdigest()})
    args.output.write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps({"verified_cases": len(output), "library_size": len(entries)}))


if __name__ == "__main__":
    main()
