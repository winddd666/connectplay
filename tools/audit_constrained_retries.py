"""Cold-replay a constrained-capacity retry batch and merge parent outcomes."""

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from connectplay.constrained_capacity import verify_constrained_result
from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_retry(arguments):
    source_text, run_text, row, lifecycle, parent_row = arguments
    source, run = Path(source_text), Path(run_text)
    name = row["name"]
    case = run / name
    summary_path = case / "summary.json"
    if digest(summary_path) != lifecycle["summary_sha256"]:
        raise ValueError("retry lifecycle summary hash differs")
    summary = json.loads(summary_path.read_text())
    problem_path = source / "prepared" / row["problem"]
    problem, problem_file_sha = read_record(problem_path, row["file_sha256"])
    resume_path = source / "prepared" / row["resume"]
    resume, resume_sha = read_record(resume_path, row["resume_file_sha256"])
    resume_review = verify_constrained_result(resume, solver_seconds=90)
    result_path = case / "result.json.gz"
    result, result_sha = read_record(result_path, summary["result_sha256"])
    review = verify_constrained_result(result, solver_seconds=90)
    verification_path = case / "verification.json"
    verification, verification_sha = read_record(
        verification_path, summary["verification_sha256"]
    )
    configuration_path = case / "configuration.json"
    configuration, configuration_sha = read_record(configuration_path)
    parent_expected = {
        key: value for key, value in parent_row.items() if key in {
            "shape_class", "file_sha256", "problem_sha256", "constraints",
            "physical_line_catalog_size",
        }
    }
    if ({key: row[key] for key in parent_expected} != parent_expected
            or row["parent_case"] != parent_row["name"]
            or row["parent_status"] != resume_review["status"]
            or resume_review["status"] not in {
                "time_limit", "local_limit", "round_limit", "smt_unknown"
            }
            or problem_file_sha != parent_row["file_sha256"]
            or problem != resume["problem"] or problem != result["problem"]
            or resume_sha != row["resume_file_sha256"]
            or result["attack_pool"][:len(resume["attack_pool"])]
            != resume["attack_pool"]
            or len(resume["attack_pool"]) != row["reused_attack_records"]
            or summary["reused_attack_records"] != row["reused_attack_records"]
            or summary["status"] != review["status"]
            or summary["problem_sha256"] != problem["problem_sha256"]
            or verification.get("verified") is not True
            or verification.get("status") != review["status"]
            or verification.get("result_sha256") != result_sha
            or verification.get("problem_sha256") != problem["problem_sha256"]
            or configuration.get("problem_file_sha256") != problem_file_sha
            or configuration.get("problem_sha256") != problem["problem_sha256"]):
        raise ValueError(f"{name}: retry artifacts differ from the parent question")
    files = {
        str(path.relative_to(ROOT)): digest(path)
        for path in (problem_path, resume_path, configuration_path, summary_path,
                     result_path, verification_path)
    }
    return {
        "name": name,
        "parent_case": row["parent_case"],
        "shape_class": row["shape_class"],
        "parent_status": resume_review["status"],
        "status": review["status"],
        "reused_attack_records": row["reused_attack_records"],
        "final_attack_records": len(result["attack_pool"]),
        "attack_states": review["attack_states"],
        "defense_states": review["defense_states"],
        "best_report": summary["best_report"],
        "configuration_sha256": configuration_sha,
        "verification_sha256": verification_sha,
        "files": files,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deployment", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--parent-audit", type=Path, required=True)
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
        raise ValueError("retry frozen source differs")
    prepared_path = source / "prepared/manifest.json"
    prepared, prepared_sha = read_record(prepared_path)
    parent = prepared["parent"]
    parent_source_manifest = ROOT / parent["source_manifest"]
    parent_prepared_path = ROOT / parent["prepared_manifest"]
    parent_batch_path = ROOT / parent["batch_summary"]
    if (prepared.get("schema") != "connectplay-constrained-capacity-manifest-v1"
            or prepared.get("scope_schema")
            != "connectplay-constrained-capacity-retry-v1"
            or digest(parent_source_manifest) != parent["source_manifest_sha256"]
            or digest(parent_prepared_path) != parent["prepared_manifest_sha256"]
            or digest(parent_batch_path) != parent["batch_summary_sha256"]):
        raise ValueError("retry parent identity differs")
    parent_prepared, _ = read_record(
        parent_prepared_path, parent["prepared_manifest_sha256"]
    )
    parent_rows = {row["name"]: row for row in parent_prepared["cases"]}
    parent_audit, parent_audit_sha = read_record(args.parent_audit)
    if (parent_audit.get("verified") is not True
            or len(parent_audit.get("cases", [])) != len(parent_rows)
            or parent_audit.get("result_counts") != parent["status_counts"]):
        raise ValueError("parent cold audit differs")
    cases = prepared["cases"]
    if (len(cases) != 101 or len({row["name"] for row in cases}) != 101
            or {row["parent_case"] for row in cases}
            != {row["name"] for row in parent_audit["cases"]
                if row["status"] in set(prepared["selected_statuses"])}):
        raise ValueError("retry selection differs from parent unresolved cases")
    batch_path = run / "batch-summary.json"
    batch = json.loads(batch_path.read_text())
    lifecycles = {row["case"]: row for row in batch["results"]}
    if (set(lifecycles) != {row["name"] for row in cases}
            or not batch["all_exit_zero"] or not batch["all_children_reaped"]
            or not batch["source_unchanged"]
            or any(row["exit_code"] or row["hard_timeout"]
                   or not row["direct_child_reaped"] for row in lifecycles.values())):
        raise ValueError("retry remote lifecycle differs")
    arguments = [
        (str(source), str(run), row, lifecycles[row["name"]],
         parent_rows[row["parent_case"]])
        for row in cases
    ]
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        results = list(executor.map(verify_retry, arguments))
    results.sort(key=lambda row: row["shape_class"])
    retry_counts = Counter(row["status"] for row in results)
    replacement = {row["parent_case"]: row for row in results}
    combined = Counter(
        replacement.get(row["name"], row)["status"]
        for row in parent_audit["cases"]
    )
    prior_path = ROOT / parent_prepared["prior_capacity_audit"]["path"]
    prior, prior_sha = read_record(
        prior_path, parent_prepared["prior_capacity_audit"]["sha256"]
    )
    prior_excluded = prior["result_counts"]["constraints_infeasible"]
    if (prior.get("verified") is not True or prior_excluded != 130
            or combined != {"constraints_infeasible": 2579, "safe": 3}):
        raise ValueError("combined lattice-shape classification differs")
    files = {
        str(source_manifest_path.relative_to(ROOT)): digest(source_manifest_path),
        str(prepared_path.relative_to(ROOT)): prepared_sha,
        str(batch_path.relative_to(ROOT)): digest(batch_path),
        str(args.parent_audit.resolve().relative_to(ROOT)): parent_audit_sha,
        str(prior_path.relative_to(ROOT)): prior_sha,
    }
    for row in results:
        files.update(row.pop("files"))
    report = {
        "schema": "connectplay-constrained-capacity-retry-audit-v1",
        "verified": True,
        "retry_result_counts": dict(sorted(retry_counts.items())),
        "combined_new_shape_counts": dict(sorted(combined.items())),
        "prior_shape_classes_at_most_48": prior_excluded,
        "all_lattice_shape_classes": prior_excluded + sum(combined.values()),
        "shape_classes_at_most_48": prior_excluded
        + combined["constraints_infeasible"],
        "shape_classes_at_least_49": combined["safe"],
        "positive_shape_classes": [row["shape_class"] for row in results
                                   if row["status"] == "safe"]
                                  + [row["shape_class"]
                                     for row in parent_audit["cases"]
                                     if row["status"] == "safe"],
        "cases": results,
        "input_files": files,
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "Capacity at least 49 does not itself give a full-board defense; "
                    "the three positive shape classes require separate cover analysis.",
    }
    report["positive_shape_classes"].sort()
    args.output.mkdir(parents=True)
    report_sha = write_record(args.output / "audit.json", report)
    print(json.dumps({"verified": True, "retry_cases": len(results),
                      "retry_result_counts": dict(retry_counts),
                      "all_shape_classes": report["all_lattice_shape_classes"],
                      "at_most_48": report["shape_classes_at_most_48"],
                      "positive_shape_classes": report["positive_shape_classes"],
                      "audit_sha256": report_sha}), flush=True)


if __name__ == "__main__":
    main()
