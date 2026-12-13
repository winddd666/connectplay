"""Prepare and search a replay-bound enhanced anchor inside one guarded session."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from time import monotonic

from connectplay.block_grouped import decode_tiling
from tools.prepare_anchored_coverage import prepare_case, read_bound, write_record


def validate_binding(config, records):
    """Check source identity here; prepare_case subsequently replays the full proof."""
    binding, replay, release, conditional, answer = [records[key] for key in (
        "binding", "replay", "release", "conditional", "answer")]
    item = next(item for item in binding["items"] if item["answer"]["seed"] == config["seed"])
    identity = item["answer"]
    targets = item["candidate"]["requested"]
    if (identity["sha256"] != config["inputs"]["answer"]["sha256"]
            or identity["matrix_sha256"] != binding["matrix_sha256"]
            or any(answer[key] != identity[key] for key in (
                "seed", "candidate_id", "status", "matrix_sha256"))
            or answer["status"] != "safe" or answer["requested"] != targets
            or answer["certificate"]["targets"] != targets):
        raise ValueError("complete enhanced answer differs from source identity or actual targets")
    if (replay["verified"] is not True or replay["status"] != "independently_replayed_safe"
            or any(replay[key] != identity[key] for key in (
                "seed", "candidate_id", "path", "sha256", "matrix_sha256"))
            or replay["targets"] != targets
            or replay["fixed_gap_targets"] != item["fixed_gap_targets"]
            or replay["normalized_removed_targets"]):
        raise ValueError("guarded replay differs from the complete enhanced answer")
    if (release["verified_source_binding"] is not True or release["answer"] != identity
            or release["actual_fixed_targets"] != targets
            or release["replay_sha256"] != config["inputs"]["replay"]["sha256"]
            or release["binding_sha256"] != config["inputs"]["binding"]["sha256"]
            or release["checked_states"] != replay["checked_states"]):
        raise ValueError("released geometry does not bind the actual source replay")
    occurrence = conditional["source_occurrence"]
    geometry = item["source_geometries"][occurrence["case"]]
    if (geometry != conditional["source_geometry"]
            or geometry["sha256"] != config["inputs"]["parent"]["sha256"]
            or occurrence not in item["occurrences"]
            or conditional["declared_new_targets"] != targets
            or conditional["binding_sha256"] != config["inputs"]["binding"]["sha256"]
            or conditional["proof_reference"] != identity
            or conditional["period_multipliers"] != config["period_multipliers"]):
        raise ValueError("enhanced geometry or physical occurrence binding differs")
    released = next(row for row in release["released_preflights"]
                    if row["period_multipliers"] == config["period_multipliers"])
    if (released["preflight_sha256"] != config["inputs"]["conditional"]["sha256"]
            or released["status"] != "necessary_relaxation_sat"
            or conditional["status"] != "conditional_necessary_sat"
            or not set(item["seed_targets"]) < set(targets)
            or not set(item["fixed_gap_targets"]) <= set(targets)):
        raise ValueError("strict queue needs a released necessary SAT enhanced target family")
    return item, occurrence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    root = Path.cwd().resolve()
    if not root.is_relative_to("/home/amax/xzq"):
        raise ValueError("enhanced proof preparation must run in its own remote guarded directory")
    config, config_sha = read_bound(args.input, args.input_sha256)
    if config["root"] != str(root) or len(os.sched_getaffinity(0)) > 2:
        raise ValueError("unexpected preparation root or CPU allocation")
    started = monotonic()
    records = {}
    for label, descriptor in config["inputs"].items():
        path = (root / descriptor["path"]).resolve(strict=True)
        if not path.is_relative_to(root):
            raise ValueError("input escapes this frozen enhanced-anchor directory")
        records[label], _ = read_bound(path, descriptor["sha256"])
    item, occurrence = validate_binding(config, records)
    write_record(root / "source-binding-check.json", {
        "input_sha256": config_sha, "source_binding_checked": True,
        "actual_fixed_targets": records["answer"]["certificate"]["targets"],
        "source_replay_sha256": config["inputs"]["replay"]["sha256"],
        "source_answer_sha256": config["inputs"]["answer"]["sha256"],
        "large_proof_replay": "now performed by guarded prepare_case"})
    print(json.dumps({"stage": "binding_checked", "seed": config["seed"]}), flush=True)
    output = root / "prepared"
    output.mkdir()
    library = config["inputs"]["library"]
    with (output / "old-library.json.gz").open("xb") as stream:
        stream.write((root / library["path"]).read_bytes())
    source = {"double_gap_index": config["seed"], "enhanced_answer": item["answer"],
              "proof_path": item["answer"]["path"], "proof_sha256": item["answer"]["sha256"],
              "source_replay_sha256": config["inputs"]["replay"]["sha256"],
              "release_sha256": config["inputs"]["release"]["sha256"],
              "parent_path": item["source_geometries"][occurrence["case"]]["path"],
              "parent_sha256": config["inputs"]["parent"]["sha256"],
              "occurrence": occurrence, "scope": config["scope"]}
    columns, bands = config["period_multipliers"]
    row = prepare_case(decode_tiling(records["parent"]["tiling"]), 7,
                       records["parent"]["baseline"]["certificates"],
                       records["answer"]["certificate"], occurrence["kind"], columns, bands,
                       output / f"enhanced-{config['seed']:03d}-{columns}x{bands}", source)
    expected = records["conditional"]
    if (row["strict_preflight_status"] != "constraint_relaxation_sat"
            or any(row[key] != expected[key] for key in (
                "baseline_covered", "total", "gained_lines", "lost_lines"))
            or row["anchored_covered"] != expected["new_anchor_covered"]):
        raise ValueError("full-proof preparation did not reproduce released enhanced geometry")
    constraints, _ = read_bound(output / row["name"] / row["files"]["compensation"]["path"],
                                row["files"]["compensation"]["sha256"])
    if any(constraints[key] != expected[key] for key in (
            "geometry_sha256", "physical_lines_sha256", "required_lines")):
        raise ValueError("prepared strict constraints differ from released physical B union G")
    matrix = {"schema": "connectplay-anchored-coverage-matrix-v1", "cases": [row],
              "input_sha256": config_sha, "scope": config["scope"],
              "old_library": {"path": "old-library.json.gz", "sha256": library["sha256"],
                              "certificates": len(records["library"]["certificates"])},
              "preparation_seconds": round(monotonic() - started, 3)}
    digest = write_record(output / "matrix.json", matrix)
    print(json.dumps({"stage": "prepared", "matrix_sha256": digest,
                      "seconds": matrix["preparation_seconds"],
                      **{key: row[key] for key in ("baseline_covered", "anchored_covered",
                                                   "total", "gained", "lost")}}), flush=True)
    command = [sys.executable, "-m", "tools.run_strict_anchor_batch", str(output / "matrix.json"),
               str(root / "results"), "--native", str(root / "native/local_game_residual"),
               *config["search_arguments"]]
    completed = subprocess.run(command, check=False)
    write_record(root / "pipeline-exit.json", {
        "input_sha256": config_sha, "prepared_matrix_sha256": digest,
        "returncode": completed.returncode, "seconds": round(monotonic() - started, 3),
        "scope": config["scope"]})
    raise SystemExit(completed.returncode)


if __name__ == "__main__":
    main()
