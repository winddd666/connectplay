"""Prepare paired, triple, and four-tile cases for an incremental forcing screen."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
FOUR_TOP12 = ROOT / (
    "certificates/defense-four-tile-defense-v1/exact-probes-top12-v1/manifest.json"
)
FOUR_TOP12_AUDIT = ROOT / (
    "certificates/defense-four-tile-defense-v1/exact-probes-top12-v1/"
    "independent-audit-v1/audit.json"
)
FOUR_BATCH_RUN = ROOT / (
    "certificates/defense-four-tile-defense-v1/"
    "deployment-ranks13-899-v4/remote-run-r1/"
    "connectplay-four-tile-defense-v1-20260906-run-r1"
)
FOUR_BATCH_AUDIT = FOUR_BATCH_RUN.parent / "independent-audit-v1/audit.json"


def relative(path: Path) -> str:
    return str(path.resolve(strict=True).relative_to(ROOT))


def load_library(manifest_path: Path, audit_path: Path):
    manifest, manifest_sha = read_record(manifest_path)
    audit, audit_sha = read_record(audit_path)
    catalog_path = manifest_path.parent / manifest["types_file"]
    catalog, catalog_sha = read_record(catalog_path, manifest["types_file_sha256"])
    if (
        manifest.get("schema")
        != "connectplay-four-batch-minimal-forcing-library-manifest-v1"
        or audit.get("verified") is not True
        or audit.get("proof_manifest_sha256") != manifest_sha
        or catalog_sha != manifest["types_file_sha256"]
    ):
        raise ValueError("new forcing library lacks its matching cold audit")
    types = [
        {
            "type_id": row["type_id"],
            "target_count": row["target_count"],
            "atom_counts": row["atom_counts"],
            "abstract_targets": row["abstract_targets"],
        }
        for row in catalog["types"]
    ]
    return types, {
        "manifest": relative(manifest_path),
        "manifest_sha256": manifest_sha,
        "audit": relative(audit_path),
        "audit_sha256": audit_sha,
        "catalog": relative(catalog_path),
        "catalog_sha256": catalog_sha,
    }


def load_prior_screen(manifest_path: Path):
    manifest, manifest_sha = read_record(manifest_path)
    parent_path = ROOT / manifest["parent_manifest"]
    parent, parent_sha = read_record(parent_path, manifest["parent_manifest_sha256"])
    parent_audit, parent_audit_sha = read_record(
        ROOT / manifest["parent_audit"], manifest["parent_audit_sha256"]
    )
    old_library_path = ROOT / manifest["library_manifest"]
    old_library, old_library_sha = read_record(
        old_library_path, manifest["library_manifest_sha256"]
    )
    old_library_audit, old_library_audit_sha = read_record(
        ROOT / manifest["library_audit"], manifest["library_audit_sha256"]
    )
    old_catalog_path = ROOT / manifest["types_file"]
    old_catalog, old_catalog_sha = read_record(
        old_catalog_path, manifest["types_file_sha256"]
    )
    if (
        manifest.get("schema")
        != "connectplay-novel-structural-forcing-manifest-v1"
        or manifest.get("input_cases") != 235
        or parent_sha != manifest["parent_manifest_sha256"]
        or parent_audit_sha != manifest["parent_audit_sha256"]
        or parent_audit.get("verified") is not True
        or parent_audit.get("proof_manifest_sha256") != parent_sha
        or old_library_sha != manifest["library_manifest_sha256"]
        or old_library_audit_sha != manifest["library_audit_sha256"]
        or old_library_audit.get("verified") is not True
        or old_library_audit.get("proof_manifest_sha256") != old_library_sha
        or old_catalog_sha != manifest["types_file_sha256"]
        or old_library.get("forcing_types") != 267
        or len(old_catalog.get("types", [])) != 267
        or parent.get("domain_status_counts")
        != {"paired": {"depth7_sat": 61}, "triple": {"depth7_sat": 174}}
    ):
        raise ValueError("prior structural screen dependencies differ")
    p6_path = ROOT / parent["paired_parent_manifest"]
    p6, _ = read_record(p6_path, parent["paired_parent_manifest_sha256"])
    p5_path = ROOT / p6["parent_manifest"]
    p5, _ = read_record(p5_path, p6["parent_manifest_sha256"])
    v2_path = ROOT / p5["parent_manifest"]
    _v2, _ = read_record(v2_path, p5["parent_manifest_sha256"])
    t6_path = ROOT / parent["triple_parent_manifest"]
    t6, _ = read_record(t6_path, parent["triple_parent_manifest_sha256"])
    triple_base, _ = read_record(
        ROOT / t6["parent_screen"], t6["parent_screen_sha256"]
    )
    source_screen_path = ROOT / triple_base["screen"]
    source_screen, source_screen_sha = read_record(
        source_screen_path, triple_base["screen_sha256"]
    )
    source_rows = [
        row
        for row in source_screen["rows"]
        if row["skeleton"]["status"] == "pair_skeleton_sat"
    ]
    parent_cases = {row["name"]: row for row in parent["cases"]}
    tasks = []
    prior_counts = Counter()
    for baseline_case in manifest["cases"]:
        domain = baseline_case["domain"]
        prior_counts[domain, baseline_case["status"]] += 1
        if baseline_case["status"] != "novel_sat":
            continue
        parent_case = parent_cases[baseline_case["parent_name"]]
        task = {
            "domain": domain,
            "name": f"incremental-{domain}-{parent_case['name']}",
            "baseline_case": baseline_case,
            "parent_case": parent_case,
        }
        if domain == "triple":
            task["source_row"] = source_rows[parent_case["parent_sequence"] - 1]
        tasks.append(task)
    scheduled = Counter(task["domain"] for task in tasks)
    if scheduled["paired"] != 29:
        raise ValueError("expected 29 paired survivors after the prior screen")
    roots = {
        "baseline_screen_root": relative(manifest_path.parent),
        "depth7_root": relative(parent_path.parent),
        "paired_depth6_root": relative(p6_path.parent),
        "paired_depth5_root": relative(p5_path.parent),
        "paired_v2_root": relative(v2_path.parent),
        "triple_depth6_root": relative(t6_path.parent),
        "triple_source_screen": relative(source_screen_path),
        "triple_source_screen_sha256": source_screen_sha,
    }
    binding = {
        "manifest": relative(manifest_path),
        "manifest_sha256": manifest_sha,
        "parent_audit": relative(ROOT / manifest["parent_audit"]),
        "parent_audit_sha256": parent_audit_sha,
        "validation": "each scheduled SAT proof, clause, and model is cold-checked "
        "inside its incremental case",
        "prior_library": {
            "manifest": relative(old_library_path),
            "manifest_sha256": old_library_sha,
            "audit": relative(ROOT / manifest["library_audit"]),
            "audit_sha256": old_library_audit_sha,
            "catalog": relative(old_catalog_path),
            "catalog_sha256": old_catalog_sha,
        },
        "status_counts": {
            domain: dict(
                sorted(
                    (status, count)
                    for (key_domain, status), count in prior_counts.items()
                    if key_domain == domain
                )
            )
            for domain in ("paired", "triple")
        },
    }
    old_types = [
        {
            "type_id": row["type_id"],
            "target_count": row["target_count"],
            "atom_counts": row["atom_counts"],
            "abstract_targets": row["abstract_targets"],
        }
        for row in old_catalog["types"]
    ]
    return tasks, roots, binding, old_types


def load_four_tasks():
    top12, top12_sha = read_record(FOUR_TOP12)
    top12_audit, top12_audit_sha = read_record(FOUR_TOP12_AUDIT)
    batch_audit, batch_audit_sha = read_record(FOUR_BATCH_AUDIT)
    if (
        top12_audit.get("verified") is not True
        or top12_audit.get("probe_manifest_sha256") != top12_sha
        or batch_audit.get("verified") is not True
        or batch_audit.get("cases") != 887
    ):
        raise ValueError("four-tile exact sources lack matching cold audits")
    tasks = []
    status_counts = Counter()
    for case in top12["cases"]:
        status_counts[case["status"]] += 1
        if case["status"] == "excluded_local_games":
            continue
        tasks.append(
            {
                "domain": "four",
                "name": f"incremental-four-rank-{case['rank']:03d}",
                "rank": case["rank"],
                "exact_status": case["status"],
                "exact_result": relative(FOUR_TOP12.parent / case["result_file"]),
                "exact_result_sha256": case["result_sha256"],
            }
        )
    for case in batch_audit["rows"]:
        status_counts[case["status"]] += 1
        if case["status"] == "excluded_local_games":
            continue
        tasks.append(
            {
                "domain": "four",
                "name": f"incremental-four-rank-{case['rank']:03d}",
                "rank": case["rank"],
                "exact_status": case["status"],
                "exact_result": relative(
                    FOUR_BATCH_RUN / case["name"] / "result.json.gz"
                ),
                "exact_result_sha256": case["result_sha256"],
            }
        )
    tasks.sort(key=lambda row: row["rank"])
    if len(tasks) != 773 or [task["rank"] for task in tasks] != sorted(
        task["rank"] for task in tasks
    ):
        raise ValueError("expected exactly 773 four-tile exact UNKNOWN tasks")
    binding = {
        "top12_manifest": relative(FOUR_TOP12),
        "top12_manifest_sha256": top12_sha,
        "top12_audit": relative(FOUR_TOP12_AUDIT),
        "top12_audit_sha256": top12_audit_sha,
        "ranks13_899_audit": relative(FOUR_BATCH_AUDIT),
        "ranks13_899_audit_sha256": batch_audit_sha,
        "all_status_counts": dict(sorted(status_counts.items())),
        "scheduled_unknown": len(tasks),
    }
    return tasks, binding


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-manifest", type=Path, required=True)
    parser.add_argument("--library-audit", type=Path, required=True)
    parser.add_argument("--prior-screen-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("output must be a new file below an existing directory")
    types, library_binding = load_library(
        args.library_manifest.resolve(strict=True),
        args.library_audit.resolve(strict=True),
    )
    structural_tasks, roots, prior_binding, prior_types = load_prior_screen(
        args.prior_screen_manifest.resolve(strict=True)
    )
    four_tasks, four_binding = load_four_tasks()
    tasks = structural_tasks + four_tasks
    for index, task in enumerate(tasks):
        task["task_index"] = index
    scheduled = Counter(task["domain"] for task in tasks)
    payload = {
        "schema": "connectplay-four-batch-incremental-screen-job-v2",
        "scope": "SAT survivors from the 267-type paired/triple screen plus "
        "all exact-UNKNOWN four-tile cases",
        "library": library_binding,
        "types": types,
        "prior_types": prior_types,
        "type_counts": dict(sorted(Counter(row["target_count"] for row in types).items())),
        "dependencies": {
            "prior_screen": prior_binding,
            "four_exact": four_binding,
            "roots": roots,
        },
        "scheduled_counts": dict(sorted(scheduled.items())),
        "tasks": tasks,
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "Each paired/triple case cold-checks every stored prior clause "
        "as a 267-library embedding and independently verifies the prior SAT model. "
        "Only a later independently replayed UNSAT result is an exclusion.",
    }
    output_sha = write_record(args.output, payload)
    print(
        json.dumps(
            {
                "types": len(types),
                "scheduled_counts": payload["scheduled_counts"],
                "tasks": len(tasks),
                "output_sha256": output_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
