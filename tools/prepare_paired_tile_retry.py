"""Freeze continuations for every unknown result in a paired-tile batch."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.probe_paired_tile_defenses import verify_probe
from tools.run_paired_tile_case import value_digest, verify_problem

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_child(root, relative):
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root):
        raise ValueError("paired retry source path escaped its root")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--audit-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--continuation-result", type=Path, action="append", default=[])
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    source = args.source.resolve(strict=True)
    run = args.run.resolve(strict=True)
    audit_path = args.audit.resolve(strict=True)
    audit, audit_sha = read_record(audit_path, args.audit_sha256)
    if (
        audit.get("schema") != "connectplay-paired-tile-cover-batch-audit-v1"
        or audit.get("verified") is not True
        or audit.get("cases") != 233
        or audit.get("status_counts")
        != {
            "excluded_local_games": 72,
            "unknown_local_budget": 1,
            "unknown_template_time": 160,
        }
    ):
        raise ValueError("paired source audit scope differs")
    source_manifest_path = source / "source-manifest.json"
    source_manifest = json.loads(source_manifest_path.read_text())
    if (
        digest(source_manifest_path) != audit["source_manifest_sha256"]
        or any(
            digest(safe_child(source, relative)) != expected
            for relative, expected in source_manifest.items()
        )
    ):
        raise ValueError("paired frozen source differs")
    prepared_path = source / "prepared/manifest.json"
    prepared = json.loads(prepared_path.read_text())
    batch_path = run / "batch-summary.json"
    if (
        digest(prepared_path) != audit["prepared_manifest_sha256"]
        or digest(batch_path) != audit["batch_summary_sha256"]
        or prepared.get("cases_count") != 233
    ):
        raise ValueError("paired manifests differ from the cold audit")
    cases = {row["name"]: row for row in prepared["cases"]}
    audit_rows = {
        row["name"]: row
        for row in audit["rows"]
        if row["status"].startswith("unknown_")
    }
    if len(audit_rows) != 161 or set(audit_rows) - set(cases):
        raise ValueError("paired unknown rows differ")
    continuations = {}
    for path_value in args.continuation_result:
        path = path_value.resolve(strict=True)
        result, result_sha = read_record(path)
        if result.get("schema") != "connectplay-paired-tile-cover-result-v1":
            raise ValueError("invalid paired retry continuation")
        problem = result["problem"]
        key = (
            problem["shape_class"],
            tuple(problem["source_lattice"]),
            problem["pair_axis"],
        )
        if key in continuations:
            raise ValueError("duplicate paired retry continuation")
        checked = verify_probe(problem["screen_row"], result["search"])
        if not checked["status"].startswith("unknown_"):
            raise ValueError("a terminal continuation does not belong in the retry batch")
        continuations[key] = path, result, result_sha
    args.output.mkdir(parents=True)
    retry_cases = []
    status_counts = Counter()
    budget_counts = Counter()
    total_seed_cores = 0
    for retry_index, audit_row in enumerate(
        sorted(audit_rows.values(), key=lambda row: row["priority"]), 1
    ):
        source_case = cases[audit_row["name"]]
        problem, problem_file_sha = read_record(
            safe_child(source / "prepared", source_case["problem"]),
            source_case["file_sha256"],
        )
        verify_problem(problem)
        result_dir = safe_child(run, source_case["name"])
        summary = json.loads((result_dir / "summary.json").read_text())
        result, result_sha = read_record(
            result_dir / "result.json.gz", audit_row["result_sha256"]
        )
        verification_sha = digest(result_dir / "verification.json")
        search = result["search"]
        if (
            problem_file_sha != audit_row["problem_file_sha256"]
            or result_sha != summary["result_sha256"]
            or verification_sha != audit_row["verification_sha256"]
            or result.get("problem") != problem
            or result.get("problem_sha256") != problem["problem_sha256"]
            or search.get("status") != audit_row["status"]
            or len(search.get("cores", [])) != audit_row["cores"]
            or search.get("cores", [])[: search.get("seed_cores", 0)]
            != problem["seed_cores"]
        ):
            raise ValueError("paired prior result binding differs")
        checked = verify_probe(problem["screen_row"], search)
        if checked["status"] != audit_row["status"]:
            raise ValueError("paired prior result replay status differs")
        source_status = search["status"]
        source_core_count = len(search["cores"])
        key = (
            problem["shape_class"],
            tuple(problem["source_lattice"]),
            problem["pair_axis"],
        )
        continuation_source = None
        if key in continuations:
            continuation_path, continuation, continuation_sha = continuations.pop(key)
            continuation_problem = continuation["problem"]
            continuation_search = continuation["search"]
            if (
                continuation_problem.get("retry", {}).get("source_problem_sha256")
                != problem["problem_sha256"]
                or continuation_problem.get("seed_cores") != search["cores"]
                or continuation_search.get("cores", [])[
                    : continuation_search.get("seed_cores", 0)
                ]
                != search["cores"]
                or len(continuation_search.get("cores", [])) <= len(search["cores"])
            ):
                raise ValueError("paired retry continuation did not extend its source")
            search = continuation_search
            continuation_source = {
                "path": str(continuation_path.relative_to(ROOT)),
                "sha256": continuation_sha,
                "status": search["status"],
                "cores": len(search["cores"]),
            }
        max_states = (
            20_000_000
            if audit_row["status"] == "unknown_local_budget"
            else 5_000_000
        )
        retry = {
            **{key: value for key, value in problem.items() if key != "problem_sha256"},
            "seed_cores": search["cores"],
            "seed_source": {
                "prior_result": str((result_dir / "result.json.gz").relative_to(ROOT)),
                "prior_result_sha256": result_sha,
                "prior_verification": str(
                    (result_dir / "verification.json").relative_to(ROOT)
                ),
                "prior_verification_sha256": verification_sha,
                "prior_status": source_status,
                "prior_cores": source_core_count,
                "source_audit": str(audit_path.relative_to(ROOT)),
                "source_audit_sha256": audit_sha,
                "continuation": continuation_source,
            },
            "retry": {
                "retry_index": retry_index,
                "seconds": 120,
                "max_states": max_states,
                "minimize_states": 100_000,
                "source_problem_sha256": problem["problem_sha256"],
            },
        }
        retry["problem_sha256"] = value_digest(retry)
        name = f"retry-{retry_index:03d}-{source_case['name']}"
        problem_path = args.output / f"{name}.json.gz"
        file_sha = write_record(problem_path, retry)
        retry_cases.append(
            {
                "name": name,
                "source_name": source_case["name"],
                "problem": problem_path.name,
                "file_sha256": file_sha,
                "problem_sha256": retry["problem_sha256"],
                "retry_index": retry_index,
                "priority": problem["priority"],
                "shape_class": problem["shape_class"],
                "source_lattice": problem["source_lattice"],
                "pair_axis": problem["pair_axis"],
                "line_classes": 96,
                "target_variables": problem["target_variables"],
                "seed_cores": len(search["cores"]),
                "prior_status": source_status,
                "prior_result_sha256": result_sha,
                "max_states": max_states,
            }
        )
        status_counts[source_status] += 1
        budget_counts[max_states] += 1
        total_seed_cores += len(search["cores"])
    if continuations:
        raise ValueError("paired retry continuation does not match an unknown source row")
    manifest = {
        "schema": "connectplay-paired-tile-cover-retry-manifest-v1",
        "scope": "all 161 unknowns from the first frozen paired-tile batch",
        "source_audit": str(audit_path.relative_to(ROOT)),
        "source_audit_sha256": audit_sha,
        "source_manifest_sha256": digest(source_manifest_path),
        "source_prepared_manifest_sha256": digest(prepared_path),
        "source_batch_summary_sha256": digest(batch_path),
        "continuation_results": [
            str(path.resolve().relative_to(ROOT)) for path in args.continuation_result
        ],
        "cases_count": len(retry_cases),
        "prior_status_counts": dict(sorted(status_counts.items())),
        "budget_counts": {
            str(budget): count for budget, count in sorted(budget_counts.items())
        },
        "seconds_per_case": 120,
        "seed_cores": total_seed_cores,
        "cases": retry_cases,
        "current_tool_sha256": digest(Path(__file__)),
        "boundary": "Every retry begins with all cold-audited learned attack cores; "
        "unknown remains inconclusive.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "cases": len(retry_cases),
                "prior_status_counts": dict(status_counts),
                "budget_counts": manifest["budget_counts"],
                "seed_cores": total_seed_cores,
                "manifest_sha256": manifest_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
