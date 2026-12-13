"""Bind conditional geometry to an independently replayed complete enhanced answer."""

import argparse
import hashlib
from pathlib import Path

from connectplay.block_coverage import physical_lines
from connectplay.block_grouped import decode_tiling
from tools.prepare_anchored_coverage import read_bound, write_record


def bind(bindings, matrix, matrix_root, replay, replay_sha, repository):
    item = next(item for item in bindings["items"] if item["answer"]["seed"] == replay["seed"])
    if (replay.get("verified") is not True or replay["status"] != "independently_replayed_safe"
            or any(replay[key] != item["answer"][key] for key in (
                "seed", "candidate_id", "path", "sha256", "matrix_sha256"))
            or replay["matrix_sha256"] != bindings["matrix_sha256"]
            or replay["targets"] != item["candidate"]["requested"]
            or replay["fixed_gap_targets"] != item["fixed_gap_targets"]
            or replay["normalized_removed_targets"]):
        raise ValueError("enhanced replay differs from the full answer/requested target binding")
    for occurrence in item["occurrences"]:
        source = item["source_geometries"][occurrence["case"]]
        parent, _ = read_bound(repository / source["path"], source["sha256"])
        tiling, baseline = decode_tiling(parent["tiling"]), parent["baseline"]["certificates"]
        kind = occurrence["kind"]
        policies = [cert for cert in baseline if cert["kind"] != kind]
        new = physical_lines(tiling, 7, [*policies, {"kind": kind, "targets": replay["targets"]}])
        old = physical_lines(tiling, 7, [
            *policies, {"kind": kind, "targets": item["seed_targets"]}])
        base = physical_lines(tiling, 7, baseline)
        c = {i for i, line in enumerate(new) if line["covered"]}
        o = {i for i, line in enumerate(old) if line["covered"]}
        b = {i for i, line in enumerate(base) if line["covered"]}
        stored = next(row for row in replay["physical_coverage"]
                      if row["case"] == occurrence["case"] and row["kind"] == kind)
        expected = {"covered_line_ids": sorted(c), "covered": len(c), "total": len(new),
                    "signature": hex(sum(1 << index for index in c)),
                    "gained_from_seed": sorted(c - o), "lost_from_seed": sorted(o - c),
                    "gained_from_baseline": sorted(c - b), "lost_from_baseline": sorted(b - c)}
        if any(stored[key] != value for key, value in expected.items()):
            raise ValueError("enhanced physical signature differs from its bound parent geometry")
    released = []
    for row in matrix["rows"]:
        if row["seed"] != replay["seed"]:
            continue
        record, sha = read_bound(matrix_root / row["path"], row["sha256"])
        if (record["declared_new_targets"] != replay["targets"]
                or record["proof_reference"] != item["answer"]):
            raise ValueError("conditional preflight used different enhanced fixed capabilities")
        status = {"conditional_necessary_sat": "necessary_relaxation_sat",
                  "conditional_necessary_unsat": "independently_checked_necessary_unsat"}.get(
                      record["status"], "unknown")
        released.append({"preflight_path": row["path"], "preflight_sha256": sha,
                         "period_multipliers": row["period_multipliers"], "status": status,
                         "baseline_covered": record["baseline_covered"],
                         "new_anchor_covered": record["new_anchor_covered"],
                         "total": record["total"], "required_lines": len(record["required_lines"]),
                         "physical_lines_sha256": record["physical_lines_sha256"]})
    return {"schema": "connectplay-enhanced-anchor-replay-binding-v1", "seed": replay["seed"],
            "verified_source_binding": True, "answer": item["answer"],
            "replay_sha256": replay_sha, "actual_fixed_targets": replay["targets"],
            "checked_states": replay["checked_states"],
            "source_geometries": item["source_geometries"],
            "released_preflights": released,
            "scope": "actual certificate-declared coverage bound to full answer and guarded replay"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bindings", type=Path)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("replay", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--bindings-sha256", required=True)
    parser.add_argument("--matrix-sha256", required=True)
    parser.add_argument("--replay-sha256", required=True)
    args = parser.parse_args()
    bindings, binding_sha = read_bound(args.bindings, args.bindings_sha256)
    matrix, matrix_sha = read_bound(args.matrix, args.matrix_sha256)
    replay, replay_sha = read_bound(args.replay, args.replay_sha256)
    if matrix["binding_sha256"] != binding_sha:
        raise ValueError("conditional matrix points to another input binding")
    result = bind(bindings, matrix, args.matrix.parent, replay, replay_sha,
                  Path(__file__).resolve().parents[1])
    result.update(binding_sha256=binding_sha, preflight_matrix_sha256=matrix_sha,
                  script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    print(write_record(args.output, result), flush=True)


if __name__ == "__main__":
    main()
