"""Combine the cold-audited partial run with independently checked resume results."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import atom_counts, verify_forcing_tree

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / "certificates/defense-four-batch-forcing-v1/deployment-v2"
RESUME = ROOT / "certificates/defense-four-batch-forcing-v1/deployment-resume-v3"
RESUME_AUDIT = ROOT / (
    "certificates/defense-four-batch-forcing-v1/"
    "independent-audit-resume-v3/audit.json"
)


def verify_result(result: dict, task: dict, task_sha: str) -> None:
    if (
        result.get("schema") != "connectplay-four-batch-forcing-result-v1"
        or result.get("status") != "proved"
        or result.get("task") != task
        or result.get("task_sha256") != task_sha
        or result.get("verified_board_sizes") != [24, 36, 48]
        or result.get("single_target_deletions_without_eight_move_tree")
        != result.get("target_count")
    ):
        raise ValueError("forcing result task or proof identity differs")
    targets = tuple(result["abstract_targets"])
    signature = tuple(result["atom_counts"])
    if (
        len(targets) != result["target_count"]
        or atom_counts(targets) != signature
        or sum(signature) != result["union_cells"]
    ):
        raise ValueError("forcing result incidence differs")
    nodes = [
        verify_forcing_tree(
            size, targets, result["maker_moves"], result["forcing_tree"]
        )
        for size in (24, 36, 48)
    ]
    if len(set(nodes)) != 1 or nodes[0] != result["forcing_tree_nodes"]:
        raise ValueError("forcing result tree replay differs")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resume_run", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--retry-result", type=Path)
    parser.add_argument("--retry-summary", type=Path)
    args = parser.parse_args()
    if (
        args.output.exists()
        or not args.output.parent.is_dir()
        or ((args.retry_result is None) != (args.retry_summary is None))
    ):
        parser.error("output must be a new file below an existing directory")
    resume_run = args.resume_run.resolve(strict=True)
    parent_prepared_path = PARENT / "source/prepared/manifest.json"
    parent_deployment, parent_deployment_sha = read_record(PARENT / "deployment.json")
    parent_prepared, parent_prepared_sha = read_record(
        parent_prepared_path, parent_deployment["prepared_manifest_sha256"]
    )
    resume_deployment, resume_deployment_sha = read_record(RESUME / "deployment.json")
    resume_audit, resume_audit_sha = read_record(RESUME_AUDIT)
    resume_prepared_path = RESUME / "source/prepared/manifest.json"
    resume_prepared, resume_prepared_sha = read_record(
        resume_prepared_path, resume_deployment["prepared_manifest_sha256"]
    )
    partial_audit_path = (
        RESUME / "source/prepared" / resume_prepared["partial_audit_file"]
    )
    partial_audit, partial_audit_sha = read_record(
        partial_audit_path, resume_prepared["partial_audit_file_sha256"]
    )
    summary_path = resume_run / "batch-summary.json"
    summary, summary_sha = read_record(summary_path)
    if (
        len(parent_prepared.get("cases", [])) != 731
        or resume_audit.get("verified") is not True
        or resume_audit.get("deployment_sha256") != resume_deployment_sha
        or resume_prepared_sha != resume_deployment["prepared_manifest_sha256"]
        or partial_audit_sha != resume_prepared["partial_audit_file_sha256"]
        or partial_audit.get("verified") is not True
        or partial_audit.get("accepted_results") != 281
        or summary.get("schema")
        != "connectplay-four-batch-forcing-resume-run-v1"
        or summary.get("boot_id") != resume_deployment["authorized_boot_id"]
        or summary.get("uid") != resume_deployment["authorized_uid"]
        or summary.get("workers") != 4
        or summary.get("nice") != 19
        or summary.get("address_limit_bytes_per_child") != 1024**3
        or summary.get("memory_floor_bytes") != 256 * 1024**3
        or summary.get("disk_floor_bytes") != 100 * 1024**3
        or summary.get("all_children_reaped") is not True
        or summary.get("source_unchanged") is not True
        or summary.get("soft_stop_utc") != "2026-09-06T11:59:00Z"
        or summary.get("hard_stop_utc") != "2026-09-06T12:00:00Z"
    ):
        raise ValueError("forcing resume source or lifecycle summary differs")
    parent_cases = {row["name"]: row for row in parent_prepared["cases"]}
    resume_cases = {row["name"]: row for row in resume_prepared["cases"]}
    lifecycles = {row["name"]: row for row in summary["lifecycles"]}
    if len(lifecycles) != len(summary["lifecycles"]) or not set(lifecycles).issubset(
        resume_cases
    ):
        raise ValueError("forcing resume lifecycle names differ")
    retry_result_path = (
        None if args.retry_result is None else args.retry_result.resolve(strict=True)
    )
    retry_summary_path = (
        None if args.retry_summary is None else args.retry_summary.resolve(strict=True)
    )
    retry_summary = retry_summary_sha = None
    if retry_summary_path is not None:
        retry_summary, retry_summary_sha = read_record(retry_summary_path)
        if (
            retry_summary.get("schema")
            != "connectplay-four-batch-forcing-single-retry-v1"
            or retry_summary.get("name") != "forcing-0729-t8"
            or retry_summary.get("cpu") != 2
            or retry_summary.get("nice") != 19
            or retry_summary.get("address_limit_bytes") != 4 * 1024**3
            or retry_summary.get("memory_floor_bytes") != 256 * 1024**3
            or retry_summary.get("disk_floor_bytes") != 100 * 1024**3
            or retry_summary.get("soft_stop_utc") != "2026-09-06T11:59:00Z"
            or retry_summary.get("hard_stop_utc") != "2026-09-06T12:00:00Z"
            or retry_summary.get("exit_code") != 0
            or retry_summary.get("source_unchanged") is not True
            or retry_summary.get("source_tree_sha256_before")
            != retry_summary.get("source_tree_sha256_after")
            or retry_summary.get("task_sha256")
            != resume_cases["forcing-0729-t8"]["task_sha256"]
        ):
            raise ValueError("single forcing retry lifecycle differs")
    accepted = []
    accepted_names = set()
    for row in partial_audit["results"]:
        name = row["name"]
        case = parent_cases[name]
        result_path = ROOT / row["result"]
        result, result_sha = read_record(result_path, row["result_sha256"])
        task, task_sha = read_record(
            parent_prepared_path.parent / case["task"], case["task_sha256"]
        )
        verify_result(result, task, task_sha)
        accepted_names.add(name)
        accepted.append(
            {
                "name": name,
                "original_sequence": case["sequence"],
                "source_run": "partial-r1",
                "result": str(result_path.relative_to(ROOT)),
                "result_sha256": result_sha,
                "lifecycle": row["lifecycle"],
                "lifecycle_sha256": row["lifecycle_sha256"],
                "final_target_count": result["target_count"],
                "maker_moves": result["maker_moves"],
                "forcing_tree_nodes": result["forcing_tree_nodes"],
            }
        )
    unresolved = []
    for name, case in sorted(
        resume_cases.items(), key=lambda item: item[1]["original_sequence"]
    ):
        lifecycle = lifecycles.get(name)
        result_path = resume_run / "results" / f"{name}.json.gz"
        if lifecycle is None or not result_path.is_file():
            if (
                name == "forcing-0729-t8"
                and lifecycle is not None
                and lifecycle.get("exit_code") == 1
                and lifecycle.get("result_sha256") is None
                and retry_result_path is not None
                and retry_summary is not None
            ):
                result, result_sha = read_record(
                    retry_result_path, retry_summary["result_sha256"]
                )
                task, task_sha = read_record(
                    resume_prepared_path.parent / case["task"],
                    case["task_sha256"],
                )
                verify_result(result, task, task_sha)
                failed_lifecycle_path = resume_run / f"{name}-lifecycle.json"
                failed_lifecycle, failed_lifecycle_sha = read_record(
                    failed_lifecycle_path
                )
                if failed_lifecycle != lifecycle:
                    raise ValueError("failed resume lifecycle file differs")
                accepted_names.add(name)
                accepted.append(
                    {
                        "name": name,
                        "original_sequence": case["original_sequence"],
                        "source_run": "single-retry-r5",
                        "result": str(retry_result_path.relative_to(ROOT)),
                        "result_sha256": result_sha,
                        "lifecycle": str(retry_summary_path.relative_to(ROOT)),
                        "lifecycle_sha256": retry_summary_sha,
                        "failed_resume_lifecycle": str(
                            failed_lifecycle_path.relative_to(ROOT)
                        ),
                        "failed_resume_lifecycle_sha256": failed_lifecycle_sha,
                        "final_target_count": result["target_count"],
                        "maker_moves": result["maker_moves"],
                        "forcing_tree_nodes": result["forcing_tree_nodes"],
                    }
                )
                continue
            unresolved.append(
                {
                    "name": name,
                    "reason": "missing_lifecycle_or_result",
                    "lifecycle": lifecycle,
                }
            )
            continue
        try:
            result, result_sha = read_record(
                result_path, lifecycle.get("result_sha256")
            )
            task, task_sha = read_record(
                resume_prepared_path.parent / case["task"], case["task_sha256"]
            )
            if lifecycle.get("exit_code") != 0:
                raise ValueError("nonzero child exit")
            verify_result(result, task, task_sha)
        except (OSError, KeyError, TypeError, ValueError) as caught:
            unresolved.append(
                {"name": name, "reason": "invalid_result", "error": repr(caught)}
            )
            continue
        lifecycle_path = resume_run / f"{name}-lifecycle.json"
        lifecycle_file, lifecycle_sha = read_record(lifecycle_path)
        if lifecycle_file != lifecycle:
            raise ValueError("resume lifecycle file and summary differ")
        accepted_names.add(name)
        accepted.append(
            {
                "name": name,
                "original_sequence": case["original_sequence"],
                "source_run": "resume-r3",
                "result": str(result_path.relative_to(ROOT)),
                "result_sha256": result_sha,
                "lifecycle": str(lifecycle_path.relative_to(ROOT)),
                "lifecycle_sha256": lifecycle_sha,
                "final_target_count": result["target_count"],
                "maker_moves": result["maker_moves"],
                "forcing_tree_nodes": result["forcing_tree_nodes"],
            }
        )
    if len(accepted_names) != len(accepted):
        raise ValueError("combined forcing result names overlap")
    accepted.sort(key=lambda row: row["original_sequence"])
    verified = len(accepted) == 731 and not unresolved
    final_counts = Counter(row["final_target_count"] for row in accepted)
    output = {
        "schema": "connectplay-four-batch-forcing-combined-results-audit-v1",
        "verified": verified,
        "parent_deployment_sha256": parent_deployment_sha,
        "parent_prepared_manifest_sha256": parent_prepared_sha,
        "resume_deployment_sha256": resume_deployment_sha,
        "resume_deployment_audit_sha256": resume_audit_sha,
        "resume_prepared_manifest_sha256": resume_prepared_sha,
        "partial_audit_sha256": partial_audit_sha,
        "resume_run": str(resume_run.relative_to(ROOT)),
        "resume_batch_summary": str(summary_path.relative_to(ROOT)),
        "resume_batch_summary_sha256": summary_sha,
        "input_cases": 731,
        "verified_results": len(accepted),
        "verified_partial_results": sum(
            row["source_run"] == "partial-r1" for row in accepted
        ),
        "verified_resume_results": sum(
            row["source_run"] == "resume-r3" for row in accepted
        ),
        "verified_retry_results": sum(
            row["source_run"] == "single-retry-r5" for row in accepted
        ),
        "retry_summary_sha256": retry_summary_sha,
        "final_target_count_histogram": {
            str(key): value for key, value in sorted(final_counts.items())
        },
        "unresolved": unresolved,
        "results": accepted,
        "current_auditor_sha256": hashlib.sha256(
            Path(__file__).read_bytes()
        ).hexdigest(),
        "boundary": "Every accepted result is bound to its original task and "
        "lifecycle, and its explicit Maker tree is replayed on 24, 36, and 48 cells.",
    }
    output_sha = write_record(args.output, output)
    print(
        json.dumps(
            {
                "verified": verified,
                "verified_results": len(accepted),
                "unresolved": len(unresolved),
                "final_target_count_histogram": output[
                    "final_target_count_histogram"
                ],
                "output_sha256": output_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
