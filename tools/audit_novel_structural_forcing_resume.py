"""Resume a frozen 235-case novel-forcing audit from an attested prefix."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.audit_novel_structural_forcing_screen import audit_paired, audit_triple

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit_row_from_manifest(case: dict) -> dict:
    return {
        "name": case["name"],
        "domain": case["domain"],
        "status": case["status"],
        "novel_clauses": case["novel_clauses"],
        "unsat_core_clauses": case["unsat_core_clauses"],
    }


def validate_checkpoint(checkpoint_path: Path, manifest_sha: str, auditor_sha: str):
    checkpoint, checkpoint_sha = read_record(checkpoint_path)
    evidence_root = checkpoint_path.parent.resolve(strict=True)
    if (
        checkpoint.get("schema") != "connectplay-novel-full-audit-prefix-checkpoint-v1"
        or checkpoint.get("proof_manifest_sha256") != manifest_sha
        or checkpoint.get("old_auditor_sha256") != auditor_sha
        or checkpoint.get("paired_completed") != 61
        or not isinstance(checkpoint.get("triple_completed"), int)
        or not 0 <= checkpoint["triple_completed"] <= 174
        or checkpoint["triple_completed"] % 10
        or checkpoint.get("stderr_bytes") != 0
        or checkpoint.get("source_unchanged") is not True
        or checkpoint.get("direct_child_reaped") is not True
        or checkpoint.get("stop_reason") != "soft_stop"
        or checkpoint.get("audit_sha256") is not None
    ):
        raise ValueError("full-audit prefix checkpoint fields differ")
    files = checkpoint.get("evidence_files")
    if not isinstance(files, dict) or not files:
        raise ValueError("full-audit checkpoint evidence table differs")
    for relative, expected in files.items():
        path = (evidence_root / relative).resolve(strict=True)
        if not path.is_relative_to(evidence_root) or digest(path) != expected:
            raise ValueError(f"full-audit checkpoint evidence differs: {relative}")

    stdout_path = (evidence_root / checkpoint["stdout_file"]).resolve(strict=True)
    stderr_path = (evidence_root / checkpoint["stderr_file"]).resolve(strict=True)
    if stdout_path.stat().st_size == 0 or stderr_path.stat().st_size != 0:
        raise ValueError("full-audit checkpoint streams differ")
    paired_marks = []
    triple_marks = []
    for line in stdout_path.read_text().splitlines():
        row = json.loads(line)
        if set(row) == {"audited_paired"}:
            paired_marks.append(row["audited_paired"])
        elif set(row) == {"audited_triple"}:
            triple_marks.append(row["audited_triple"])
        else:
            raise ValueError("full-audit checkpoint stdout differs")
    expected_paired = list(range(10, 61, 10))
    expected_triple = list(range(10, checkpoint["triple_completed"] + 1, 10))
    if paired_marks != expected_paired or triple_marks != expected_triple:
        raise ValueError("full-audit checkpoint progress prefix differs")
    return checkpoint, checkpoint_sha


def load_scope(screen_root: Path):
    manifest, manifest_sha = read_record(screen_root / "manifest.json")
    if (
        manifest.get("schema")
        != "connectplay-novel-structural-forcing-manifest-v1"
        or manifest.get("domain_input_counts") != {"paired": 61, "triple": 174}
        or manifest.get("input_cases") != 235
        or len(manifest.get("cases", [])) != 235
    ):
        raise ValueError("cold novel screen manifest scope differs")
    parent_path = ROOT / manifest["parent_manifest"]
    parent, parent_sha = read_record(parent_path, manifest["parent_manifest_sha256"])
    parent_audit, parent_audit_sha = read_record(
        ROOT / manifest["parent_audit"], manifest["parent_audit_sha256"]
    )
    library_path = ROOT / manifest["library_manifest"]
    library, library_sha = read_record(
        library_path, manifest["library_manifest_sha256"]
    )
    library_audit, library_audit_sha = read_record(
        ROOT / manifest["library_audit"], manifest["library_audit_sha256"]
    )
    catalog, catalog_sha = read_record(
        ROOT / manifest["types_file"], manifest["types_file_sha256"]
    )
    if (
        parent_sha != manifest["parent_manifest_sha256"]
        or parent_audit_sha != manifest["parent_audit_sha256"]
        or parent_audit.get("verified") is not True
        or parent_audit.get("proof_manifest_sha256") != parent_sha
        or library_sha != manifest["library_manifest_sha256"]
        or library_audit_sha != manifest["library_audit_sha256"]
        or library_audit.get("verified") is not True
        or library_audit.get("proof_manifest_sha256") != library_sha
        or catalog_sha != manifest["types_file_sha256"]
        or library.get("forcing_types") != 267
        or len(catalog.get("types", [])) != 267
    ):
        raise ValueError("cold novel screen dependency binding differs")
    types = [
        {
            "type_id": row["type_id"],
            "target_count": row["target_count"],
            "abstract_targets": row["abstract_targets"],
        }
        for row in catalog["types"]
    ]

    p6_path = ROOT / parent["paired_parent_manifest"]
    p6, _ = read_record(p6_path, parent["paired_parent_manifest_sha256"])
    p5_path = ROOT / p6["parent_manifest"]
    p5, _ = read_record(p5_path, p6["parent_manifest_sha256"])
    v2_path = ROOT / p5["parent_manifest"]
    read_record(v2_path, p5["parent_manifest_sha256"])
    t6_path = ROOT / parent["triple_parent_manifest"]
    t6, _ = read_record(t6_path, parent["triple_parent_manifest_sha256"])
    triple_base, _ = read_record(
        ROOT / t6["parent_screen"], t6["parent_screen_sha256"]
    )
    source_screen, _ = read_record(
        ROOT / triple_base["screen"], triple_base["screen_sha256"]
    )
    source_rows = [
        row
        for row in source_screen["rows"]
        if row["skeleton"]["status"] == "pair_skeleton_sat"
    ]
    parent_cases = {case["name"]: case for case in parent["cases"]}
    if (
        len(parent_cases) != 235
        or any(case["status"] != "depth7_sat" for case in parent_cases.values())
    ):
        raise ValueError("cold novel parent survivor set differs")

    paired_tasks = []
    triple_tasks = []
    for case in manifest["cases"]:
        parent_case = parent_cases.get(case["parent_name"])
        if parent_case is None:
            raise ValueError("cold novel case parent differs")
        if case["domain"] == "paired":
            paired_tasks.append(
                (
                    case,
                    parent_case,
                    (
                        str(parent_path.parent),
                        str(p6_path.parent),
                        str(p5_path.parent),
                        str(v2_path.parent),
                    ),
                    str(screen_root),
                    types,
                )
            )
        elif case["domain"] == "triple":
            triple_tasks.append(
                (
                    case,
                    parent_case,
                    source_rows[parent_case["parent_sequence"] - 1],
                    (str(parent_path.parent), str(t6_path.parent)),
                    str(screen_root),
                    types,
                )
            )
        else:
            raise ValueError("cold novel screen domain differs")
    if len(paired_tasks) != 61 or len(triple_tasks) != 174:
        raise ValueError("cold novel domain case totals differ")
    dependencies = {
        "parent_manifest_sha256": parent_sha,
        "library_manifest_sha256": library_sha,
        "library_audit_sha256": library_audit_sha,
        "types_file_sha256": catalog_sha,
        "forcing_types": len(types),
    }
    return manifest, manifest_sha, paired_tasks, triple_tasks, dependencies


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=12)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("a new audit directory and 1..16 workers are required")
    screen_root = args.proofs.resolve(strict=True)
    manifest, manifest_sha, paired_tasks, triple_tasks, dependencies = load_scope(
        screen_root
    )
    old_auditor = ROOT / "tools/audit_novel_structural_forcing_screen.py"
    checkpoint, checkpoint_sha = validate_checkpoint(
        args.checkpoint.resolve(strict=True), manifest_sha, digest(old_auditor)
    )
    paired_prefix = checkpoint["paired_completed"]
    triple_prefix = checkpoint["triple_completed"]
    args.output.mkdir(parents=True)
    records = args.output / "case-records"
    records.mkdir()
    start = {
        "schema": "connectplay-novel-full-audit-resume-start-v1",
        "proof_manifest_sha256": manifest_sha,
        "checkpoint_sha256": checkpoint_sha,
        "paired_prefix": paired_prefix,
        "triple_prefix": triple_prefix,
        "remaining_cases": 235 - paired_prefix - triple_prefix,
        "workers": args.workers,
        "current_auditor_sha256": digest(Path(__file__)),
    }
    write_record(args.output / "resume-start.json", start)

    audited = [
        audit_row_from_manifest(task[0])
        for task in paired_tasks[:paired_prefix] + triple_tasks[:triple_prefix]
    ]
    remaining = triple_tasks[triple_prefix:]
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(audit_triple, task): absolute_index
            for absolute_index, task in enumerate(remaining, triple_prefix + 1)
        }
        for completed_count, future in enumerate(as_completed(futures), 1):
            absolute_index = futures[future]
            row = future.result()
            record = {
                "schema": "connectplay-novel-full-audit-resume-case-v1",
                "proof_manifest_sha256": manifest_sha,
                "checkpoint_sha256": checkpoint_sha,
                "triple_index": absolute_index,
                "result": row,
            }
            record_sha = write_record(
                records / f"triple-{absolute_index:03d}.json", record
            )
            audited.append(row)
            print(
                json.dumps(
                    {
                        "completed_continuation_cases": completed_count,
                        "audited_triple_index": absolute_index,
                        "case_record_sha256": record_sha,
                    }
                ),
                flush=True,
            )
    order = {case["name"]: index for index, case in enumerate(manifest["cases"])}
    audited.sort(key=lambda row: order[row["name"]])

    domain_counts = {
        domain: dict(
            sorted(
                Counter(
                    row["status"] for row in audited if row["domain"] == domain
                ).items()
            )
        )
        for domain in ("paired", "triple")
    }
    if (
        len(audited) != 235
        or domain_counts != manifest["domain_status_counts"]
        or sum(row["novel_clauses"] for row in audited)
        != manifest["novel_clauses"]
    ):
        raise ValueError("resumed cold-audit totals differ")
    audit = {
        "schema": "connectplay-novel-structural-forcing-resumed-audit-v1",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        **dependencies,
        "checkpoint_sha256": checkpoint_sha,
        "checkpoint_verified_prefix": {
            "paired": paired_prefix,
            "triple": triple_prefix,
        },
        "continuation_cases_recomputed": len(remaining),
        "case_records": len(remaining),
        "domain_status_counts": domain_counts,
        "novel_clauses": manifest["novel_clauses"],
        "cases": audited,
        "current_auditor_sha256": digest(Path(__file__)),
        "old_auditor_sha256": digest(old_auditor),
        "boundary": "The frozen original auditor returned the attested ordered prefix "
        "without error; this resume independently recomputed every remaining case. "
        "UNSAT is a strict structural exclusion. SAT is only a model of this finite "
        "forcing relaxation and is not an exact LocalGame result.",
    }
    audit_sha = write_record(args.output / "audit.json", audit)
    print(
        json.dumps(
            {
                "verified": True,
                "domain_status_counts": domain_counts,
                "audit_sha256": audit_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
