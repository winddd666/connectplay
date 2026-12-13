"""Bind the 13 corrected models to physical cells, directions, and source tiles."""

from __future__ import annotations

import argparse
from collections import Counter
from itertools import combinations
from math import gcd
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.analyze_paired_full_union_survivors import BASE, ROOT, UNION, digest
from tools.prove_paired_structural_forcing import reconstruct_case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    job, job_sha = read_record(UNION / "job.json.gz")
    analysis, analysis_sha = read_record(BASE / "full-union-survivor-structure-v1/models.json")
    tasks = {task["parent_case"]["name"]: task for task in job["tasks"]}
    roots = job["dependencies"]["roots"]
    rows = []
    for model in analysis["cases"]:
        task = tasks[model["parent_name"]]
        previous = task["parent_case"]
        path, sha = previous["proof_file"], previous["proof_file_sha256"]
        chain = []
        for root in ("depth7_root", "paired_depth6_root", "paired_depth5_root", "paired_v2_root"):
            proof_path = ROOT / roots[root] / path
            proof, proof_sha = read_record(proof_path, sha)
            chain.append({"path": str(proof_path.relative_to(ROOT)), "sha256": proof_sha})
            if root != "paired_v2_root":
                path, sha = proof["parent_proof_file"], proof["parent_proof_file_sha256"]
        source = proof["source_row"]
        pairing, _lines, pool = reconstruct_case(source, proof["screen_schema"])
        if pairing != model["pairing"] or not set(model["model_targets"]) <= set(pool):
            raise ValueError("model physical reconstruction differs")
        cells = tuple(map(tuple, source["paired_cells"]))
        first_tile = set(map(tuple, source["source_cells"]))
        first_mask = sum(1 << i for i, point in enumerate(cells) if point in first_tile)
        if first_mask.bit_count() != 12 or len(cells) != 24:
            raise ValueError("two source 12-cell blocks differ")
        edges = []
        for target in model["stats"]["minimal_targets"]:
            points = [cells[i] for i in range(24) if target & (1 << i)]
            x, y = points[0]
            dx, dy = points[1][0] - x, points[1][1] - y
            divisor = gcd(dx, dy)
            direction = dx // divisor, dy // divisor
            if direction not in ((1, 0), (0, 1), (1, 1), (1, -1)):
                raise ValueError("target is not a supported G7 direction")
            if any((px - x) * dy != (py - y) * dx for px, py in points):
                raise ValueError("target is not collinear")
            first = (target & first_mask).bit_count()
            second = target.bit_count() - first
            edges.append(
                {
                    "target": target,
                    "direction": list(direction),
                    "cells": points,
                    "source_block_counts": [first, second],
                    "crosses_source_blocks": first > 0 and second > 0,
                }
            )
        pairs = [row["target"] for row in edges if row["target"].bit_count() == 2]
        rows.append(
            {
                "model_index": model["index"],
                "shape_class": model["shape_class"],
                "source_lattice": model["source_lattice"],
                "pairing": pairing,
                "source_chain": chain,
                "paired_cells": cells,
                "first_source_tile_mask": first_mask,
                "minimal_targets": edges,
                "direction_counts": dict(Counter(str(row["direction"]) for row in edges)),
                "cross_block_target_count": sum(row["crosses_source_blocks"] for row in edges),
                "two_targets_are_disjoint": all(a & b == 0 for a, b in combinations(pairs, 2)),
            }
        )
    output = {
        "schema": "connectplay-paired-survivor-physical-geometry-v1",
        "rows": rows,
        "source_models_sha256": analysis_sha,
        "source_job_sha256": job_sha,
        "tool_sha256": digest(Path(__file__)),
    }
    sha = write_record(args.output, output)
    print({"geometry_sha256": sha}, flush=True)
    for row in rows:
        print(
            {
                k: row[k]
                for k in (
                    "model_index",
                    "shape_class",
                    "direction_counts",
                    "cross_block_target_count",
                )
            }
        )


if __name__ == "__main__":
    main()
