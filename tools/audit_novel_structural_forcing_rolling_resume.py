"""Resume a novel-forcing audit from a prefix plus verified per-case records."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.audit_novel_structural_forcing_resume import (
    ROOT,
    audit_row_from_manifest,
    digest,
    load_scope,
    validate_checkpoint,
)
from tools.audit_novel_structural_forcing_screen import audit_triple

EXTERNAL_UNSAT_AUDIT_SHA256 = "147b02f46ddd05eb837cdaf4e25c40bf0c01c0c78504b514e31f586642cdae04"
EXTERNAL_UNSAT_ACCEPTANCE_SHA256 = "7d1f4b6e22c9b66fe1d67664b774764071a1fdefa151ca224f04645e3ca9c54f"


def validate_rolling_checkpoint(
    checkpoint_path: Path,
    manifest: dict,
    manifest_sha: str,
    triple_tasks: list,
):
    checkpoint, checkpoint_sha = read_record(checkpoint_path)
    evidence_root = checkpoint_path.parent.resolve(strict=True)
    old_auditor = ROOT / "tools/audit_novel_structural_forcing_screen.py"
    if (
        checkpoint.get("schema")
        != "connectplay-novel-full-audit-rolling-checkpoint-v1"
        or checkpoint.get("proof_manifest_sha256") != manifest_sha
        or checkpoint.get("paired_prefix") != 61
        or checkpoint.get("triple_prefix") != 90
    ):
        raise ValueError("rolling checkpoint fields differ")
    files = checkpoint.get("evidence_files")
    if not isinstance(files, dict) or not files:
        raise ValueError("rolling checkpoint evidence table differs")
    for relative, expected in files.items():
        path = (evidence_root / relative).resolve(strict=True)
        if not path.is_relative_to(evidence_root) or digest(path) != expected:
            raise ValueError(f"rolling checkpoint evidence differs: {relative}")
    base_path = (evidence_root / checkpoint["base_checkpoint_file"]).resolve(strict=True)
    if not base_path.is_relative_to(evidence_root):
        raise ValueError("base checkpoint path escapes evidence")
    base, base_sha = validate_checkpoint(
        base_path, manifest_sha, digest(old_auditor)
    )
    if (
        base_sha != checkpoint.get("base_checkpoint_sha256")
        or base.get("paired_completed") != 61
        or base.get("triple_completed") != 90
    ):
        raise ValueError("rolling base checkpoint differs")

    completed = {}
    entries = checkpoint.get("case_records")
    if not isinstance(entries, list):
        raise ValueError("rolling case-record table differs")
    for entry in entries:
        index = entry.get("triple_index")
        relative = entry.get("file")
        expected_sha = entry.get("sha256")
        if (
            type(index) is not int
            or not 91 <= index <= 174
            or not isinstance(relative, str)
            or files.get(relative) != expected_sha
            or index in completed
        ):
            raise ValueError("rolling case-record index differs")
        record, record_sha = read_record(evidence_root / relative, expected_sha)
        if record_sha != expected_sha:
            raise ValueError("rolling case-record hash differs")
        expected_result = audit_row_from_manifest(triple_tasks[index - 1][0])
        if entry.get("source") == "triple-unsat-audit-r2":
            rows = {row["name"]: row for row in record.get("cases", [])}
            result = rows.get(expected_result["name"])
            bound = (
                record_sha == EXTERNAL_UNSAT_AUDIT_SHA256
                and checkpoint.get("external_unsat_acceptance_sha256")
                == EXTERNAL_UNSAT_ACCEPTANCE_SHA256
                and files.get(checkpoint.get("external_unsat_acceptance_file"))
                == EXTERNAL_UNSAT_ACCEPTANCE_SHA256
                and record.get("schema")
                == "connectplay-novel-triple-unsat-shard-audit-v1"
                and record.get("verified") is True
                and record.get("proof_manifest_sha256") == manifest_sha
                and result == expected_result
            )
        else:
            result = record.get("result")
            if record.get("schema") == "connectplay-novel-full-audit-resume-case-v1":
                bound = record.get("checkpoint_sha256") == base_sha
            elif record.get("schema") == "connectplay-novel-full-audit-rolling-case-v1":
                bound = record.get("base_checkpoint_sha256") == base_sha
            else:
                bound = False
            bound = (
                bound
                and record.get("proof_manifest_sha256") == manifest_sha
                and record.get("triple_index") == index
                and result == expected_result
            )
        if not bound:
            raise ValueError("rolling case-record result differs")
        completed[index] = result
    if (
        sorted(completed) != checkpoint.get("completed_triple_indices")
        or len(completed) != checkpoint.get("completed_case_records")
        or 84 - len(completed) != checkpoint.get("remaining_cases")
    ):
        raise ValueError("rolling completed-set totals differ")
    return checkpoint, checkpoint_sha, base_sha, completed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("a new audit directory and 1..16 workers are required")
    screen_root = args.proofs.resolve(strict=True)
    manifest, manifest_sha, paired_tasks, triple_tasks, dependencies = load_scope(
        screen_root
    )
    checkpoint, checkpoint_sha, base_sha, completed = validate_rolling_checkpoint(
        args.checkpoint.resolve(strict=True), manifest, manifest_sha, triple_tasks
    )
    if args.validate_only:
        print(json.dumps({
            "validated": True,
            "rolling_checkpoint_sha256": checkpoint_sha,
            "completed_case_records": len(completed),
            "remaining_cases": checkpoint["remaining_cases"],
        }), flush=True)
        return
    args.output.mkdir(parents=True)
    records = args.output / "case-records"
    records.mkdir()
    missing = [
        (index, triple_tasks[index - 1])
        for index in range(91, 175)
        if index not in completed
    ]
    start = {
        "schema": "connectplay-novel-full-audit-rolling-start-v1",
        "proof_manifest_sha256": manifest_sha,
        "base_checkpoint_sha256": base_sha,
        "rolling_checkpoint_sha256": checkpoint_sha,
        "checkpoint_case_records": len(completed),
        "remaining_cases": len(missing),
        "workers": args.workers,
        "current_auditor_sha256": digest(Path(__file__)),
    }
    write_record(args.output / "resume-start.json", start)

    audited = [audit_row_from_manifest(task[0]) for task in paired_tasks]
    audited.extend(
        audit_row_from_manifest(triple_tasks[index - 1][0]) for index in range(1, 91)
    )
    audited.extend(completed.values())
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(audit_triple, task): index for index, task in missing
        }
        for completed_count, future in enumerate(as_completed(futures), 1):
            index = futures[future]
            row = future.result()
            record = {
                "schema": "connectplay-novel-full-audit-rolling-case-v1",
                "proof_manifest_sha256": manifest_sha,
                "base_checkpoint_sha256": base_sha,
                "rolling_checkpoint_sha256": checkpoint_sha,
                "triple_index": index,
                "result": row,
            }
            record_sha = write_record(records / f"triple-{index:03d}.json", record)
            audited.append(row)
            print(
                json.dumps(
                    {
                        "completed_this_run": completed_count,
                        "audited_triple_index": index,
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
        or sum(row["novel_clauses"] for row in audited) != manifest["novel_clauses"]
    ):
        raise ValueError("rolling cold-audit totals differ")
    audit = {
        "schema": "connectplay-novel-structural-forcing-rolling-audit-v1",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        **dependencies,
        "base_checkpoint_sha256": base_sha,
        "rolling_checkpoint_sha256": checkpoint_sha,
        "checkpoint_case_records": len(completed),
        "cases_recomputed_this_run": len(missing),
        "domain_status_counts": domain_counts,
        "novel_clauses": manifest["novel_clauses"],
        "cases": audited,
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "The frozen original auditor attests indices 1--90; immutable "
        "records attest later indices completed by prior resume runs; this run "
        "independently recomputed the rest. UNSAT is a finite structural exclusion, "
        "while SAT is not an exact LocalGame result.",
    }
    audit_sha = write_record(args.output / "audit.json", audit)
    print(json.dumps({"verified": True, "audit_sha256": audit_sha}), flush=True)


if __name__ == "__main__":
    main()
