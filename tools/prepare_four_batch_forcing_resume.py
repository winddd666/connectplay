"""Audit a partial forcing run and prepare only its unfinished tasks."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import atom_counts, verify_forcing_tree

ROOT = Path(__file__).resolve().parents[1]
DEPLOYMENT = ROOT / "certificates/defense-four-batch-forcing-v1/deployment-v2"
DEPLOYMENT_AUDIT = ROOT / (
    "certificates/defense-four-batch-forcing-v1/"
    "independent-audit-deployment-v2/audit.json"
)
DEFAULT_PARTIAL = ROOT / (
    "certificates/defense-four-batch-forcing-v1/remote-partial-run-r1/"
    "connectplay-four-batch-forcing-v1-20260906-run-r1"
)
DEFAULT_ARCHIVE = DEFAULT_PARTIAL.parent / "remote-partial-run-r1.tar.gz"
ARCHIVE_SHA256 = "b69e612015f0767ef618b86f99394dd62d737b41116d616407300a520d06ae23"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--partial", type=Path, default=DEFAULT_PARTIAL)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output directory must be new")
    partial = args.partial.resolve(strict=True)
    archive = args.archive.resolve(strict=True)
    if digest(archive) != ARCHIVE_SHA256:
        raise ValueError("partial-run archive digest differs")
    deployment, deployment_sha = read_record(DEPLOYMENT / "deployment.json")
    deployment_audit, deployment_audit_sha = read_record(DEPLOYMENT_AUDIT)
    prepared_root = DEPLOYMENT / "source/prepared"
    prepared, prepared_sha = read_record(
        prepared_root / "manifest.json", deployment["prepared_manifest_sha256"]
    )
    summary_path = partial / "batch-summary.json"
    summary, summary_sha = read_record(summary_path)
    if (
        deployment_audit.get("verified") is not True
        or deployment_audit.get("deployment_sha256") != deployment_sha
        or prepared_sha != deployment["prepared_manifest_sha256"]
        or summary.get("schema") != "connectplay-four-batch-forcing-run-v1"
        or summary.get("boot_id") != deployment["authorized_boot_id"]
        or summary.get("uid") != deployment["authorized_uid"]
        or summary.get("workers") != 8
        or summary.get("address_limit_bytes_per_child") != 1024**3
        or summary.get("memory_floor_bytes") != 256 * 1024**3
        or summary.get("disk_floor_bytes") != 100 * 1024**3
        or summary.get("all_children_reaped") is not True
        or summary.get("no_hard_timeouts") is not True
        or summary.get("no_resource_stops") is not True
        or summary.get("no_signal_stops") is not True
        or summary.get("source_unchanged") is not True
    ):
        raise ValueError("partial forcing run identity differs")
    cases_by_name = {row["name"]: row for row in prepared["cases"]}
    accepted = []
    accepted_names = set()
    for result_path in sorted((partial / "results").glob("*.json.gz")):
        name = result_path.name.removesuffix(".json.gz")
        case = cases_by_name.get(name)
        if case is None or name in accepted_names:
            raise ValueError(f"unknown or duplicate partial result: {name}")
        result, result_sha = read_record(result_path)
        task, task_sha = read_record(
            prepared_root / case["task"], case["task_sha256"]
        )
        lifecycle_path = partial / f"{name}-lifecycle.json"
        lifecycle, lifecycle_sha = read_record(lifecycle_path)
        if (
            lifecycle.get("name") != name
            or lifecycle.get("exit_code") != 0
            or lifecycle.get("direct_child_reaped") is not True
            or lifecycle.get("result_sha256") != result_sha
            or result.get("schema")
            != "connectplay-four-batch-forcing-result-v1"
            or result.get("status") != "proved"
            or result.get("task") != task
            or result.get("task_sha256") != task_sha
            or result.get("verified_board_sizes") != [24, 36, 48]
        ):
            raise ValueError(f"invalid partial forcing result: {name}")
        targets = tuple(result["abstract_targets"])
        signature = tuple(result["atom_counts"])
        if atom_counts(targets) != signature:
            raise ValueError(f"partial forcing incidence differs: {name}")
        nodes = [
            verify_forcing_tree(
                size, targets, result["maker_moves"], result["forcing_tree"]
            )
            for size in (24, 36, 48)
        ]
        if len(set(nodes)) != 1 or nodes[0] != result["forcing_tree_nodes"]:
            raise ValueError(f"partial forcing tree replay differs: {name}")
        accepted_names.add(name)
        accepted.append(
            {
                "name": name,
                "original_sequence": case["sequence"],
                "task_sha256": task_sha,
                "result": str(result_path.relative_to(ROOT)),
                "result_sha256": result_sha,
                "lifecycle": str(lifecycle_path.relative_to(ROOT)),
                "lifecycle_sha256": lifecycle_sha,
                "final_target_count": result["target_count"],
                "maker_moves": result["maker_moves"],
                "forcing_tree_nodes": result["forcing_tree_nodes"],
            }
        )
    if len(accepted) != 281:
        raise ValueError(f"expected 281 independently valid results, got {len(accepted)}")
    pending = [row for row in prepared["cases"] if row["name"] not in accepted_names]
    if len(pending) != 450:
        raise ValueError("partial forcing pending count differs")
    args.output.mkdir(parents=True)
    resume_cases = []
    for row in pending:
        source = prepared_root / row["task"]
        destination = args.output / row["task"]
        shutil.copy2(source, destination)
        if digest(destination) != row["task_sha256"]:
            raise ValueError("copied resume task digest differs")
        resume_cases.append(
            {
                "resume_sequence": len(resume_cases) + 1,
                "original_sequence": row["sequence"],
                "name": row["name"],
                "target_count": row["target_count"],
                "task": row["task"],
                "task_sha256": row["task_sha256"],
            }
        )
    resume_counts = Counter(row["target_count"] for row in resume_cases)
    accepted_counts = Counter(
        cases_by_name[row["name"]]["target_count"] for row in accepted
    )
    accepted_sha = write_record(
        args.output / "accepted-partial-results.json.gz",
        {
            "schema": "connectplay-four-batch-forcing-partial-audit-v1",
            "verified": True,
            "partial_archive": str(archive.relative_to(ROOT)),
            "partial_archive_sha256": ARCHIVE_SHA256,
            "partial_run": str(partial.relative_to(ROOT)),
            "partial_batch_summary": str(summary_path.relative_to(ROOT)),
            "partial_batch_summary_sha256": summary_sha,
            "deployment_sha256": deployment_sha,
            "deployment_audit_sha256": deployment_audit_sha,
            "prepared_manifest_sha256": prepared_sha,
            "accepted_results": len(accepted),
            "accepted_input_type_counts": {
                str(key): value for key, value in sorted(accepted_counts.items())
            },
            "results": accepted,
        },
    )
    manifest = {
        "schema": "connectplay-four-batch-forcing-resume-manifest-v1",
        "scope": "the 450 tasks without an independently valid result in partial r1",
        "parent_prepared_manifest": str(
            (prepared_root / "manifest.json").relative_to(ROOT)
        ),
        "parent_prepared_manifest_sha256": prepared_sha,
        "partial_audit_file": "accepted-partial-results.json.gz",
        "partial_audit_file_sha256": accepted_sha,
        "completed_cases": len(accepted),
        "remaining_cases": len(resume_cases),
        "remaining_input_type_counts": {
            str(key): value for key, value in sorted(resume_counts.items())
        },
        "maximum_maker_moves": 8,
        "verified_board_sizes": [24, 36, 48],
        "cases": resume_cases,
        "required_tool_sha256": {
            "tools/run_four_batch_forcing_type.py": digest(
                ROOT / "tools/run_four_batch_forcing_type.py"
            )
        },
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "Only result files whose task identity and explicit tree were "
        "independently replayed are excluded from the resume set.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "accepted_results": len(accepted),
                "remaining_cases": len(resume_cases),
                "remaining_input_type_counts": manifest[
                    "remaining_input_type_counts"
                ],
                "partial_audit_sha256": accepted_sha,
                "manifest_sha256": manifest_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
