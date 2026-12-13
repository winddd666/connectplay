"""Prepare nine verified 28/30/32-cell experiments around three joint cores."""

import argparse
import hashlib
import json
from pathlib import Path
from time import monotonic

from connectplay.block_grouped import GroupedTiling, verify_defense
from connectplay.block_search import LocalGame
from connectplay.boundary_extension import (
    compare_controls,
    embedded_certificate,
    make_embedding,
    map_target,
    optimize_boundary_pairs,
    partial_record,
    pure_pairing_initial,
    read_record,
    tiling_data,
    verify_case,
    write_new_record,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--seed", type=int, default=20260905)
    parser.add_argument("--pairing-random", type=int, default=24)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be a new directory")
    if args.pairing_random < 0 or not 0 <= args.seed < 2**31:
        parser.error("invalid pairing initialization settings")
    root = args.root.resolve()
    structure = root / "certificates/defense-joint-v2/structure"
    paths = {
        "frontier": structure / "double-gap-frontier.json",
        "verified_index": structure / "cooperative-verified-index.json",
        "library": structure / "cooperative-library.json.gz",
        "source_geometry": root / (
            "certificates/defense-joint-v1/remote/results/case-02/result.json.gz"),
    }
    sources = {key: {"path": str(path.relative_to(root)),
                     "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
               for key, path in paths.items()}
    frontier = read_record(paths["frontier"])
    index = read_record(paths["verified_index"])
    parent = read_record(paths["source_geometry"])
    if (index["library_sha256"] != sources["library"]["sha256"]
            or index["source_frontier_sha256"] != sources["frontier"]["sha256"]
            or frontier["parents"][sources["source_geometry"]["path"]]
            != sources["source_geometry"]["sha256"]):
        parser.error("joint core source hashes disagree")
    source_tiling = GroupedTiling.from_dict(parent["tiling"])
    source_by_index = {row["double_gap_index"]: row for row in index["certificates"]}
    baseline_core = parent["baseline"]["certificates"][0]
    verify_defense(24, baseline_core)
    args.output.mkdir(parents=True)
    started = monotonic()
    rows = []
    pure_controls = {}
    with (args.output / "events.jsonl").open("x", buffering=1) as events:
        for core_index in (37, 86, 118):
            tick = monotonic()
            proof_source = source_by_index[core_index]
            proof_path = root / proof_source["path"]
            if hashlib.sha256(proof_path.read_bytes()).hexdigest() != proof_source["sha256"]:
                raise ValueError("individual core proof source hash mismatch")
            answer = read_record(proof_path)
            core = answer["certificate"]
            question = frontier["questions"][core_index]
            if (answer["double_gap_index"] != core_index
                    or LocalGame(24, core["targets"]).targets
                    != LocalGame(24, question["targets"]).targets):
                raise ValueError("joint source question and proof disagree")
            occurrence = next(row for row in question["occurrences"]
                              if row["case"] == "case-02" and row["kind"] == 0)
            verify_defense(24, core)
            core_verification_seconds = monotonic() - tick
            for area in (28, 30, 32):
                setup = monotonic()
                tiling, embedding = make_embedding(source_tiling, area)
                mapping, boundary = embedding["core_cells"], embedding["boundary_cells"]
                if area not in pure_controls:
                    pure_controls[area] = pure_pairing_initial(
                        tiling, 7, args.seed, args.pairing_random)
                pure, pure_metadata = pure_controls[area]
                independent, metadata = optimize_boundary_pairs(tiling, 7, core, mapping, boundary)
                inherited = partial_record(tiling, 7, [
                    embedded_certificate(baseline_core, mapping, pairs, kind)
                    for kind, pairs in enumerate(metadata["chosen_pairings"])])
                added = [map_target(target, mapping) for target in occurrence["added"]]
                case = {
                    "schema": "connectplay-boundary-extension-case-v1",
                    "name": f"core-{core_index:03d}-area-{area}", "case_index": len(rows),
                    "core_index": core_index, "area": area, "k": 7,
                    "tiling": tiling_data(tiling), "embedding": embedding,
                    "sources": {**sources, "core_proof": proof_source},
                    "source_question": question, "source_occurrence": occurrence,
                    "mapped_added_targets": added,
                    "pure_pairing": pure, "pure_pairing_scope": pure_metadata,
                    "core_independent": independent, "core_independent_scope": metadata,
                    "inherited_same_boundary": inherited,
                    "comparison": compare_controls(tiling, 7, pure, independent, inherited,
                                                   boundary, added),
                    "timing": {"source_core_proof_verification_seconds":
                               round(core_verification_seconds, 6),
                               "initialization_seconds": round(monotonic() - setup, 6)},
                }
                verify_case(case)
                filename = f"case-{case['case_index']:02d}.json.gz"
                digest = write_new_record(args.output / filename, case)
                summary = {
                    "case_index": case["case_index"], "name": case["name"],
                    "core_index": core_index, "area": area, "path": filename, "sha256": digest,
                    "pure_pairing_covered": pure["coverage"]["covered"],
                    "core_independent_covered": independent["coverage"]["covered"],
                    "inherited_same_boundary_covered": inherited["coverage"]["covered"],
                    "total": independent["coverage"]["total"],
                    "core_gained_classes": len(case["comparison"]["core_gained_ids"]),
                    "core_lost_classes": len(case["comparison"]["core_lost_ids"]),
                    "related_intersections": len(case["comparison"]["related_intersections"]),
                    "boundary_intersections": sum(
                        row["boundary_cell_count"] > 0
                        for row in case["comparison"]["related_intersections"]),
                    "boundary_matching_assignments": metadata["assignments_checked"],
                    "verified": True,
                }
                rows.append(summary)
                events.write(json.dumps(summary, separators=(",", ":")) + "\n")
                print(json.dumps(summary), flush=True)
    manifest = {
        "schema": "connectplay-boundary-extension-frontier-v1", "k": 7, "cases": rows,
        "source_hashes": sources, "elapsed_seconds": round(monotonic() - started, 6),
        "declared_scope": {"core_indices": [37, 86, 118], "areas": [28, 30, 32],
                           "case_count": 9, "strategy_period_columns": 2,
                           "full_local_oracle_limit": 32},
    }
    write_new_record(args.output / "frontier.json", manifest)


if __name__ == "__main__":
    main()
