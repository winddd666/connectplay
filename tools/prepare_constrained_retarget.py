"""Retarget a completed capacity batch and attach each prior result as an attack source."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from connectplay.constrained_capacity import make_constrained_problem
from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
OLD_CONSTRAINTS = [{"name": "total", "directions": [0, 1, 2, 3], "minimum": 49}]
NEW_CONSTRAINTS = [
    {"name": "total", "directions": [0, 1, 2, 3], "minimum": 48},
    {"name": "axis", "directions": [0, 1], "minimum": 24},
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_file(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deployment", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    source = (args.deployment / "source").resolve(strict=True)
    run = args.run.resolve(strict=True)
    source_manifest_path = source / "source-manifest.json"
    source_manifest = json.loads(source_manifest_path.read_text())
    if any(digest(source / name) != expected
           for name, expected in source_manifest.items()):
        raise ValueError("parent frozen source differs")
    prepared_path = source / "prepared/manifest.json"
    prepared, prepared_sha = read_record(prepared_path)
    parent_cases = {row["name"]: row for row in prepared["cases"]}
    batch_path = run / "batch-summary.json"
    batch = json.loads(batch_path.read_text())
    lifecycles = {row["case"]: row for row in batch["results"]}
    if (parent_cases.keys() != lifecycles.keys() or not batch["all_exit_zero"]
            or not batch["all_children_reaped"] or not batch["source_unchanged"]
            or any(row["exit_code"] or row["hard_timeout"] for row in lifecycles.values())):
        raise ValueError("parent batch identity or lifecycle differs")
    args.output.mkdir(parents=True)
    cases = []
    parent_status_counts = {}
    for index, (name, row) in enumerate(sorted(parent_cases.items())):
        summary_path = run / name / "summary.json"
        if digest(summary_path) != lifecycles[name]["summary_sha256"]:
            raise ValueError("parent lifecycle summary hash differs")
        summary = json.loads(summary_path.read_text())
        parent_status_counts[summary["status"]] = (
            parent_status_counts.get(summary["status"], 0) + 1
        )
        old_problem_path = source / "prepared" / row["problem"]
        old_problem, old_problem_file_sha = read_record(
            old_problem_path, row["file_sha256"]
        )
        result_path = run / name / "result.json.gz"
        result, result_file_sha = read_record(result_path, summary["result_sha256"])
        verification, verification_sha = read_record(
            run / name / "verification.json", summary["verification_sha256"]
        )
        if (old_problem != result["problem"] or old_problem["constraints"] != OLD_CONSTRAINTS
                or old_problem_file_sha != row["file_sha256"]
                or verification_sha != summary["verification_sha256"]
                or verification["verified"] is not True
                or verification["result_sha256"] != result_file_sha
                or verification["status"] != summary["status"]):
            raise ValueError("parent result is not bound to its capacity-49 question")
        new_problem = make_constrained_problem(
            old_problem["cells"], old_problem["k"], NEW_CONSTRAINTS,
            source={
                "purpose": "capacity-48 and axis-24 joint frontier",
                "parent_case": name,
                "parent_problem_sha256": old_problem["problem_sha256"],
                "parent_result_sha256": result_file_sha,
                "parent_verification_sha256": verification_sha,
            },
        )
        new_name = f"joint-{index:04d}"
        problem_relative = Path("problems") / f"{new_name}.json.gz"
        attack_relative = Path("attack-source") / f"{new_name}.json.gz"
        (args.output / problem_relative).parent.mkdir(parents=True, exist_ok=True)
        problem_file_sha = write_record(args.output / problem_relative, new_problem)
        copy_file(result_path, args.output / attack_relative)
        cases.append({
            "name": new_name,
            "parent_case": name,
            "parent_status": summary["status"],
            "shape_class": row["shape_class"],
            "problem": str(problem_relative),
            "file_sha256": problem_file_sha,
            "problem_sha256": new_problem["problem_sha256"],
            "constraints": NEW_CONSTRAINTS,
            "physical_line_catalog_size": len(new_problem["lines"]),
            "attack_source": str(attack_relative),
            "attack_source_file_sha256": result_file_sha,
            "attack_source_records": len(result["attack_pool"]),
        })
    manifest = {
        "schema": "connectplay-constrained-capacity-manifest-v1",
        "scope_schema": "connectplay-capacity48-axis24-retarget-v1",
        "parent": {
            "source_manifest": str(source_manifest_path.relative_to(ROOT)),
            "source_manifest_sha256": digest(source_manifest_path),
            "prepared_manifest": str(prepared_path.relative_to(ROOT)),
            "prepared_manifest_sha256": prepared_sha,
            "batch_summary": str(batch_path.relative_to(ROOT)),
            "batch_summary_sha256": digest(batch_path),
            "status_counts": parent_status_counts,
        },
        "capacity_question": NEW_CONSTRAINTS,
        "cases": cases,
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({"parent_status_counts": parent_status_counts,
                      "cases": len(cases),
                      "attack_source_records": sum(
                          row["attack_source_records"] for row in cases
                      ),
                      "manifest_sha256": manifest_sha}), flush=True)


if __name__ == "__main__":
    main()
