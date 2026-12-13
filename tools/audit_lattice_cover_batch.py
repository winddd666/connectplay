"""Cold-replay a frozen lattice-cover batch and bind every stored artifact."""

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_cover import (
    verify_lattice_cover_problem,
    verify_lattice_search_result,
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
        raise ValueError("frozen source differs during cold audit")
    prepared_path = source / "prepared/manifest.json"
    prepared, prepared_sha = read_record(prepared_path)
    if prepared.get("schema") != "connectplay-lattice-cover-manifest-v1":
        raise ValueError("unexpected prepared lattice-cover schema")
    cases = {row["name"]: row for row in prepared["cases"]}
    batch_path = run / "batch-summary.json"
    batch = json.loads(batch_path.read_text())
    lifecycles = {row["case"]: row for row in batch["results"]}
    if (batch.get("schema") != "connectplay-lattice-cover-batch-v1"
            or cases.keys() != lifecycles.keys()
            or not batch.get("all_exit_zero")
            or not batch.get("all_children_reaped")
            or not batch.get("no_hard_timeouts")
            or not batch.get("source_unchanged")):
        raise ValueError("batch lifecycle or identity differs")
    native_sha = digest(source / "native/local_game_residual")

    def audit(item):
        name, row = item
        case_root = run / name
        lifecycle = lifecycles[name]
        summary_path = case_root / "summary.json"
        if (lifecycle["case"] != name or lifecycle["exit_code"] != 0
                or lifecycle["hard_timeout"]
                or not lifecycle["direct_child_reaped"]
                or lifecycle["summary_sha256"] != digest(summary_path)):
            raise ValueError(f"{name}: lifecycle differs")
        summary = json.loads(summary_path.read_text())
        problem, problem_file_sha = read_record(
            source / "prepared" / row["problem"], row["file_sha256"]
        )
        tiling = verify_lattice_cover_problem(problem)
        if (problem_file_sha != row["file_sha256"]
                or problem["problem_sha256"] != row["problem_sha256"]
                or list(tiling.kind_period) != row["period"]
                or problem["line_classes"] != row["line_classes"]
                or problem["target_variables"] != row["target_variables"]
                or len(problem["seed_cores"]) != row["seed_cores"]):
            raise ValueError(f"{name}: prepared problem differs")
        result, result_sha = read_record(
            case_root / "result.json.gz", summary["result_sha256"]
        )
        if result["problem"] != problem:
            raise ValueError(f"{name}: result embeds another problem")
        review = verify_lattice_search_result(result)
        verification, verification_sha = read_record(
            case_root / "verification.json", summary["verification_sha256"]
        )
        if (not review["verified"] or not verification.get("verified")
                or result_sha != verification.get("result_sha256")
                or problem["problem_sha256"] != verification.get("problem_sha256")
                or review["status"] != verification.get("status")
                or review["status"] != summary["status"]):
            raise ValueError(f"{name}: verifier records differ")
        configuration, configuration_sha = read_record(
            case_root / "configuration.json"
        )
        if (configuration.get("problem_file_sha256") != problem_file_sha
                or configuration.get("problem_sha256") != problem["problem_sha256"]
                or configuration.get("native_sha256") != native_sha):
            raise ValueError(f"{name}: launch configuration differs")
        return {
            "name": name,
            "period": row["period"],
            "status": review["status"],
            "problem_file_sha256": problem_file_sha,
            "problem_sha256": problem["problem_sha256"],
            "configuration_sha256": configuration_sha,
            "result_sha256": result_sha,
            "verification_sha256": verification_sha,
            "summary_sha256": digest(summary_path),
            "attack_states": review["attack_states"],
            "defense_states": review["defense_states"],
        }

    # z3py contexts are process-global and are not safe to construct concurrently
    # from Python threads. Eight small quotient instances are cheap to replay here.
    audited = [audit(item) for item in sorted(cases.items())]
    status_counts = {}
    for row in audited:
        status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1
    report = {
        "schema": "connectplay-lattice-cover-batch-audit-v1",
        "verified": True,
        "source_manifest_sha256": digest(source_manifest_path),
        "prepared_manifest_sha256": prepared_sha,
        "batch_summary_sha256": digest(batch_path),
        "native_sha256": native_sha,
        "cases": audited,
        "status_counts": status_counts,
    }
    args.output.mkdir(parents=True)
    report_sha = write_record(args.output / "audit.json", report)
    print(json.dumps({"verified": True, "cases": len(audited),
                      "status_counts": status_counts,
                      "audit_sha256": report_sha}), flush=True)


if __name__ == "__main__":
    main()
