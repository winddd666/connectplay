"""Freeze unresolved constrained-capacity cases with their verified attack pools."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from connectplay.constrained_capacity import verify_constrained_result
from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
UNRESOLVED = {"time_limit", "local_limit", "round_limit", "smt_unknown"}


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
            or not batch["all_children_reaped"] or not batch["source_unchanged"]):
        raise ValueError("parent batch identity or lifecycle differs")
    args.output.mkdir(parents=True)
    cases = []
    status_counts = {}
    for name, row in sorted(parent_cases.items()):
        summary_path = run / name / "summary.json"
        if digest(summary_path) != lifecycles[name]["summary_sha256"]:
            raise ValueError("parent lifecycle summary hash differs")
        summary = json.loads(summary_path.read_text())
        status = summary["status"]
        status_counts[status] = status_counts.get(status, 0) + 1
        if status not in UNRESOLVED:
            continue
        problem_path = source / "prepared" / row["problem"]
        problem, problem_file_sha = read_record(problem_path, row["file_sha256"])
        result_path = run / name / "result.json.gz"
        result, result_file_sha = read_record(result_path, summary["result_sha256"])
        review = verify_constrained_result(result, solver_seconds=90)
        if (problem != result["problem"] or review["status"] != status
                or problem_file_sha != row["file_sha256"]):
            raise ValueError("unresolved result differs from its frozen problem")
        problem_relative = Path("problems") / row["problem"]
        resume_relative = Path("resume") / f"{name}.json.gz"
        copy_file(problem_path, args.output / problem_relative)
        copy_file(result_path, args.output / resume_relative)
        cases.append({
            **{key: value for key, value in row.items()
               if key not in {"name", "problem"}},
            "name": f"retry-{name}",
            "parent_case": name,
            "parent_status": status,
            "problem": str(problem_relative),
            "file_sha256": problem_file_sha,
            "resume": str(resume_relative),
            "resume_file_sha256": result_file_sha,
            "parent_summary_sha256": digest(summary_path),
            "reused_attack_records": len(result["attack_pool"]),
        })
    manifest = {
        "schema": "connectplay-constrained-capacity-manifest-v1",
        "scope_schema": "connectplay-constrained-capacity-retry-v1",
        "parent": {
            "source_manifest": str(source_manifest_path.relative_to(ROOT)),
            "source_manifest_sha256": digest(source_manifest_path),
            "prepared_manifest": str(prepared_path.relative_to(ROOT)),
            "prepared_manifest_sha256": prepared_sha,
            "batch_summary": str(batch_path.relative_to(ROOT)),
            "batch_summary_sha256": digest(batch_path),
            "status_counts": status_counts,
        },
        "selected_statuses": sorted(UNRESOLVED),
        "cases": cases,
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({"parent_status_counts": status_counts, "retry_cases": len(cases),
                      "manifest_sha256": manifest_sha}), flush=True)


if __name__ == "__main__":
    main()
