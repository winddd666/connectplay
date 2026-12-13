"""Freeze 24-cell paired-tile CEGAR problems from the complete SAT screen."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.probe_paired_tile_defenses import row_key, verify_probe
from tools.screen_paired_tile_defenses import paired_tiling

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROBE_MANIFESTS = (
    ROOT / "certificates/defense-paired-tile-defense-v1/exact-probes-v2/manifest.json",
    ROOT
    / "certificates/defense-paired-tile-defense-v1/"
    "exact-probes-ranks13-40-v1/manifest.json",
)


def value_digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def load_seeds(manifest_paths, screen_rows):
    seeds = {}
    for manifest_path in manifest_paths:
        manifest, manifest_sha = read_record(manifest_path)
        if manifest.get("schema") != "connectplay-paired-tile-defense-probe-manifest-v1":
            raise ValueError("invalid paired probe manifest")
        for case in manifest["cases"]:
            result_path = manifest_path.parent / case["result_file"]
            result, result_sha = read_record(result_path, case["result_sha256"])
            key = (
                result["shape_class"],
                tuple(result["source_lattice"]),
                result["pair_axis"],
            )
            if key not in screen_rows or result["screen_row"] != screen_rows[key]:
                raise ValueError("paired probe belongs to another screen row")
            verification = verify_probe(screen_rows[key], result["search"])
            if verification != result["verification"]:
                raise ValueError("paired probe verification differs")
            if key in seeds:
                raise ValueError("duplicate paired probe seed")
            seeds[key] = {
                "cores": result["search"]["cores"],
                "prior_status": result["search"]["status"],
                "probe_manifest": str(manifest_path.relative_to(ROOT)),
                "probe_manifest_sha256": manifest_sha,
                "probe_result": str(result_path.relative_to(ROOT)),
                "probe_result_sha256": result_sha,
            }
    return seeds


def load_continuations(paths, screen_rows, seeds):
    for path in paths:
        result, result_sha = read_record(path)
        if result.get("schema") != "connectplay-paired-tile-cover-result-v1":
            raise ValueError("invalid paired continuation result")
        problem = result["problem"]
        row = problem["screen_row"]
        key = row_key(row)
        if key not in screen_rows or row != screen_rows[key]:
            raise ValueError("paired continuation belongs to another screen row")
        verification = verify_probe(row, result["search"])
        if not verification["verified"]:
            raise ValueError("paired continuation did not replay")
        if key in seeds and len(result["search"]["cores"]) <= len(seeds[key]["cores"]):
            raise ValueError("paired continuation did not extend its seed")
        seeds[key] = {
            "cores": result["search"]["cores"],
            "prior_status": result["search"]["status"],
            "continuation_result": str(path.relative_to(ROOT)),
            "continuation_result_sha256": result_sha,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("screen", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--probe-manifest", type=Path, action="append")
    parser.add_argument("--continuation-result", type=Path, action="append", default=[])
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    screen, screen_sha = read_record(args.screen)
    if (
        screen.get("schema") != "connectplay-paired-tile-defense-screen-v1"
        or screen.get("status_counts")
        != {"pair_skeleton_sat": 233, "pair_skeleton_unsat": 219}
        or screen.get("paired_witnesses") != 452
    ):
        raise ValueError("paired screen identity differs")
    rows = {
        row_key(row): row
        for row in screen["rows"]
        if row["skeleton"]["status"] == "pair_skeleton_sat"
    }
    if len(rows) != 233:
        raise ValueError("paired SAT rows differ")
    probe_manifests = tuple(
        path.resolve(strict=True)
        for path in (args.probe_manifest or DEFAULT_PROBE_MANIFESTS)
    )
    seeds = load_seeds(probe_manifests, rows)
    continuation_results = tuple(
        path.resolve(strict=True) for path in args.continuation_result
    )
    load_continuations(continuation_results, rows, seeds)
    ordered = sorted(
        rows.values(),
        key=lambda row: (
            len(row["skeleton"]["model_targets"]),
            row["skeleton"]["target_variables"],
            -row["geometry"]["unique_protectable_line_classes"],
            row["shape_class"],
            row["source_lattice"],
            row["pair_axis"],
        ),
    )
    args.output.mkdir(parents=True)
    cases = []
    for priority, row in enumerate(ordered, 1):
        key = row_key(row)
        tiling, shift = paired_tiling(
            tuple(map(tuple, row["source_cells"])),
            tuple(row["source_lattice"]),
            row["pair_axis"],
        )
        lines = tiling.intersection_classes(7)
        pool = {item for line in lines for item in line}
        if (
            len(lines) != 96
            or any(not line for line in lines)
            or len(pool) != row["skeleton"]["target_variables"]
            or list(shift) != row["pair_shift"]
        ):
            raise ValueError("paired problem geometry differs from screen")
        seed = seeds.get(key, {"cores": [], "prior_status": None})
        problem = {
            "schema": "connectplay-paired-tile-cover-problem-v1",
            "priority": priority,
            "shape_class": row["shape_class"],
            "source_cells": row["source_cells"],
            "source_lattice": row["source_lattice"],
            "pair_axis": row["pair_axis"],
            "pair_shift": row["pair_shift"],
            "paired_cells": row["paired_cells"],
            "paired_lattice": row["paired_lattice"],
            "k": 7,
            "raw_rooted_line_orbits": 96,
            "unique_line_classes": len(set(lines)),
            "target_variables": len(pool),
            "screen_sha256": screen_sha,
            "screen_row": row,
            "seed_cores": seed["cores"],
            "seed_source": None
            if key not in seeds
            else {name: value for name, value in seed.items() if name != "cores"},
        }
        problem["problem_sha256"] = value_digest(problem)
        name = (
            f"paired-{priority:03d}-shape-{row['shape_class']:04d}-"
            f"hnf-{'-'.join(map(str, row['source_lattice']))}-axis-{row['pair_axis']}"
        )
        problem_path = args.output / f"{name}.json.gz"
        problem_file_sha = write_record(problem_path, problem)
        cases.append(
            {
                "name": name,
                "problem": problem_path.name,
                "file_sha256": problem_file_sha,
                "problem_sha256": problem["problem_sha256"],
                "priority": priority,
                "shape_class": row["shape_class"],
                "source_lattice": row["source_lattice"],
                "pair_axis": row["pair_axis"],
                "line_classes": 96,
                "target_variables": len(pool),
                "seed_cores": len(seed["cores"]),
                "prior_status": seed["prior_status"],
            }
        )
    manifest = {
        "schema": "connectplay-paired-tile-cover-manifest-v1",
        "scope": "all 233 pair-skeleton-SAT directions from 226 marginal survivors",
        "screen": str(args.screen.resolve().relative_to(ROOT)),
        "screen_sha256": screen_sha,
        "cases_count": len(cases),
        "seeded_cases": sum(bool(row["seed_cores"]) for row in cases),
        "seed_cores": sum(row["seed_cores"] for row in cases),
        "probe_manifests": [str(path.relative_to(ROOT)) for path in probe_manifests],
        "continuation_results": [
            str(path.relative_to(ROOT)) for path in continuation_results
        ],
        "cases": cases,
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "Problems include only replayable learned attacks. Unknown remains "
        "inconclusive; only a replayed candidate defense is positive evidence.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "cases": len(cases),
                "seeded_cases": manifest["seeded_cases"],
                "seed_cores": manifest["seed_cores"],
                "manifest_sha256": manifest_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
