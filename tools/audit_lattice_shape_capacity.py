"""Cold-replay the non-row-profile connected lattice-tile capacity batch."""

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from connectplay.constrained_capacity import verify_constrained_result
from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_shape_scope import lattice_shape_classes, verify_lattice_shape_scope
from connectplay.twelve_shape_scope import shape_classes

ROOT = Path(__file__).resolve().parents[1]
CONSTRAINTS = [{"name": "total", "directions": [0, 1, 2, 3], "minimum": 49}]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_case(arguments):
    source_text, run_text, row, lifecycle = arguments
    source, run = Path(source_text), Path(run_text)
    name = row["name"]
    case = run / name
    summary_path = case / "summary.json"
    if digest(summary_path) != lifecycle["summary_sha256"]:
        raise ValueError("lifecycle summary hash differs")
    summary = json.loads(summary_path.read_text())
    problem_path = source / "prepared" / row["problem"]
    problem, problem_file_sha = read_record(problem_path, row["file_sha256"])
    result_path = case / "result.json.gz"
    result, result_sha = read_record(result_path, summary["result_sha256"])
    verification_path = case / "verification.json"
    stored, verification_sha = read_record(
        verification_path, summary["verification_sha256"]
    )
    review = verify_constrained_result(result, solver_seconds=90)
    expected_name = f"lattice-shape-{row['shape_class']:04d}-total-49"
    if (name != expected_name or problem_file_sha != row["file_sha256"]
            or problem != result["problem"]
            or problem["problem_sha256"] != row["problem_sha256"]
            or problem["constraints"] != CONSTRAINTS or problem["size"] != 12
            or problem["k"] != 7 or problem["cells"] != row["cells"]
            or len(problem["lines"]) != row["physical_line_catalog_size"]
            or summary["problem_sha256"] != problem["problem_sha256"]
            or summary["constraints"] != CONSTRAINTS
            or result_sha != summary["result_sha256"]
            or verification_sha != summary["verification_sha256"]
            or stored["result_sha256"] != result_sha
            or stored["problem_sha256"] != problem["problem_sha256"]
            or stored["verified"] is not True or stored["status"] != review["status"]
            or stored["attack_states"] != review["attack_states"]
            or stored["defense_states"] != review["defense_states"]):
        raise ValueError("cold capacity replay differs from its frozen lattice-shape question")
    files = {
        str(path.relative_to(ROOT)): digest(path)
        for path in (problem_path, summary_path, result_path, verification_path)
    }
    return {
        "name": name,
        "shape_class": row["shape_class"],
        "status": review["status"],
        "physical_line_catalog_size": len(problem["lines"]),
        "rounds": summary["rounds"],
        "attack_records": summary["attack_records"],
        "attack_states": review["attack_states"],
        "defense_states": review["defense_states"],
        "best_report": summary["best_report"],
        "search_and_verification_seconds": summary["seconds"],
        "files": files,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deployment", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("new output and one to sixteen workers required")
    source = (args.deployment / "source").resolve(strict=True)
    run = args.run.resolve(strict=True)
    source_manifest_path = source / "source-manifest.json"
    source_manifest = json.loads(source_manifest_path.read_text())
    if any(digest(source / name) != expected
           for name, expected in source_manifest.items()):
        raise ValueError("frozen source manifest differs")
    prepared_path = source / "prepared/manifest.json"
    prepared, prepared_sha = read_record(prepared_path)
    shapes, growth_counts = lattice_shape_classes()
    scope = verify_lattice_shape_scope(shapes, growth_counts)
    if prepared.get("shapes") != shapes:
        raise ValueError("prepared shapes differ from regenerated lattice scope")
    prior_cells = {tuple(map(tuple, row["cells"])) for row in shape_classes()}
    selected = {row["class_index"]: row for row in shapes
                if tuple(map(tuple, row["cells"])) not in prior_cells}
    cases = prepared["cases"]
    scope_audit = ROOT / prepared["scope_audit"]["path"]
    prior_audit = ROOT / prepared["prior_capacity_audit"]["path"]
    if (prepared.get("schema") != "connectplay-constrained-capacity-manifest-v1"
            or prepared.get("scope_schema")
            != "connectplay-connected-lattice-twelve-shapes-v1"
            or prepared.get("area") != 12 or prepared.get("k") != 7
            or len(prior_cells) != 130 or len(selected) != 2_582
            or len(cases) != 2_582 or len({row["name"] for row in cases}) != 2_582
            or digest(scope_audit) != prepared["scope_audit"]["sha256"]
            or digest(prior_audit) != prepared["prior_capacity_audit"]["sha256"]):
        raise ValueError("prepared lattice capacity scope differs")
    enriched = []
    for row in cases:
        shape = selected[row["shape_class"]]
        enriched.append({**row, "cells": shape["cells"]})
    if {row["shape_class"] for row in enriched} != selected.keys():
        raise ValueError("prepared cases do not cover every new shape exactly once")
    batch_path = run / "batch-summary.json"
    batch = json.loads(batch_path.read_text())
    lifecycles = {row["case"]: row for row in batch["results"]}
    if (len(lifecycles) != 2_582
            or lifecycles.keys() != {row["name"] for row in cases}
            or batch["all_exit_zero"] is not True
            or batch["all_children_reaped"] is not True
            or batch["source_unchanged"] is not True
            or any(row["exit_code"] or row["hard_timeout"]
                   or row["direct_child_reaped"] is not True
                   for row in lifecycles.values())):
        raise ValueError("remote lattice capacity batch did not close cleanly")
    arguments = [(str(source), str(run), row, lifecycles[row["name"]])
                 for row in enriched]
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        results = list(executor.map(verify_case, arguments))
    results.sort(key=lambda row: row["shape_class"])
    counts = Counter(row["status"] for row in results)
    files = {
        str(source_manifest_path.relative_to(ROOT)): digest(source_manifest_path),
        str(prepared_path.relative_to(ROOT)): prepared_sha,
        str(batch_path.relative_to(ROOT)): digest(batch_path),
        str(scope_audit.relative_to(ROOT)): digest(scope_audit),
        str(prior_audit.relative_to(ROOT)): digest(prior_audit),
    }
    for row in results:
        files.update(row.pop("files"))
    complete_exclusion = counts == {"constraints_infeasible": 2_582}
    report = {
        "schema": "connectplay-connected-lattice-twelve-capacity-audit-v1",
        "verified": True,
        "scope": scope,
        "prior_shape_classes": len(prior_cells),
        "new_shape_classes": len(selected),
        "capacity_question": CONSTRAINTS,
        "result_counts": dict(sorted(counts.items())),
        "complete_exclusion": complete_exclusion,
        "consequence": (
            "Together with the bound prior batch, every safe target family on all 2,712 "
            "declared lattice-tile shapes has capacity at most 48."
            if complete_exclusion else
            "Only constraints_infeasible cases prove capacity at most 48; safe and unknown "
            "cases must be handled separately."
        ),
        "boundary": "Local capacity alone does not prove a strict global coverage deficit at "
                    "capacity 48; direction tradeoffs and overlaps remain.",
        "source_manifest_files": len(source_manifest),
        "cases": results,
        "input_files": files,
        "current_auditor_sha256": digest(Path(__file__)),
    }
    args.output.mkdir(parents=True)
    sha = write_record(args.output / "audit.json", report)
    print(json.dumps({"verified": True, "cases": len(results),
                      "result_counts": dict(counts), "audit_sha256": sha}), flush=True)


if __name__ == "__main__":
    main()
