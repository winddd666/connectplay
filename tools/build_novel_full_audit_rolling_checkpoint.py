"""Build a rolling checkpoint from the prefix evidence and resume case records."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "certificates/defense-novel-structural-forcing-v1/assembled-complete-r1/manifest.json"
RESUME_AUDITOR_SHA256 = "2c672f157102aabb03342f7f92befba161b28ccb08156a0f706eef7562eabfd2"
ROLLING_AUDITOR_SHA256 = "ed09a6056a7491f88a8bb80c3f625e8a9ba0567a1ebddbe52e77f62723fa1594"
EXTERNAL_UNSAT_AUDIT_SHA256 = "147b02f46ddd05eb837cdaf4e25c40bf0c01c0c78504b514e31f586642cdae04"
EXTERNAL_UNSAT_ACCEPTANCE_SHA256 = "7d1f4b6e22c9b66fe1d67664b774764071a1fdefa151ca224f04645e3ca9c54f"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expected_result(case: dict) -> dict:
    return {
        "name": case["name"],
        "domain": case["domain"],
        "status": case["status"],
        "novel_clauses": case["novel_clauses"],
        "unsat_core_clauses": case["unsat_core_clauses"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence_root", type=Path)
    args = parser.parse_args()
    root = args.evidence_root.resolve(strict=True)
    output = root / "rolling-checkpoint.json"
    if output.exists():
        parser.error("rolling checkpoint output must be new")
    manifest, manifest_sha = read_record(MANIFEST)
    triples = [case for case in manifest["cases"] if case["domain"] == "triple"]
    if len(triples) != 174:
        raise ValueError("novel triple manifest scope differs")
    base_path = root / "base/checkpoint.json"
    base, base_sha = read_record(base_path)
    if (
        base.get("schema") != "connectplay-novel-full-audit-prefix-checkpoint-v1"
        or base.get("proof_manifest_sha256") != manifest_sha
        or base.get("paired_completed") != 61
        or base.get("triple_completed") != 90
    ):
        raise ValueError("rolling base checkpoint differs")

    run_summaries = []
    summaries_by_root = {}
    for path in sorted(root.rglob("run-summary.json")):
        if (
            path.is_relative_to(root / "base")
            or path.is_relative_to(root / "external-unsat-audit")
        ):
            continue
        summary, summary_sha = read_record(path)
        expected_auditor = {
            "connectplay-novel-full-audit-resume-run-v3": RESUME_AUDITOR_SHA256,
            "connectplay-novel-full-audit-rolling-run-v1": ROLLING_AUDITOR_SHA256,
        }.get(summary.get("schema"))
        if (
            expected_auditor is None
            or summary.get("auditor_sha256") != expected_auditor
            or summary.get("direct_child_reaped") is not True
            or summary.get("source_unchanged") is not True
            or summary.get("successful") is not False
            or summary.get("audit_sha256") is not None
            or summary.get("stop_reason") not in {"soft_stop", "resource_floor"}
        ):
            raise ValueError("rolling stopped-run summary differs")
        summaries_by_root[path.parent] = summary
        run_summaries.append(
            {"file": str(path.relative_to(root)), "sha256": summary_sha}
        )
    if not run_summaries:
        raise ValueError("rolling checkpoint has no stopped resume run")

    selected = {}
    for path in sorted(root.rglob("case-records/triple-*.json")):
        run_root = next(
            (parent for parent in path.parents if parent in summaries_by_root), None
        )
        if run_root is None:
            raise ValueError("rolling case record has no bound run summary")
        summary = summaries_by_root[run_root]
        record, record_sha = read_record(path)
        index = record.get("triple_index")
        if type(index) is not int or not 91 <= index <= 174:
            raise ValueError("rolling input case index differs")
        if record.get("schema") == "connectplay-novel-full-audit-resume-case-v1":
            bound = (
                summary["schema"] == "connectplay-novel-full-audit-resume-run-v3"
                and summary.get("checkpoint_sha256") == base_sha
                and record.get("checkpoint_sha256") == base_sha
            )
        elif record.get("schema") == "connectplay-novel-full-audit-rolling-case-v1":
            bound = (
                summary["schema"] == "connectplay-novel-full-audit-rolling-run-v1"
                and record.get("base_checkpoint_sha256") == base_sha
                and record.get("rolling_checkpoint_sha256")
                == summary.get("checkpoint_sha256")
            )
        else:
            bound = False
        if (
            not bound
            or record.get("proof_manifest_sha256") != manifest_sha
            or record.get("result") != expected_result(triples[index - 1])
        ):
            raise ValueError("rolling input case record differs")
        relative = str(path.relative_to(root))
        entry = {"triple_index": index, "file": relative, "sha256": record_sha}
        if index in selected:
            prior, _ = read_record(root / selected[index]["file"])
            if prior["result"] != record["result"]:
                raise ValueError("duplicate rolling case results differ")
        else:
            selected[index] = entry

    external_audit_paths = [
        path for path in root.rglob("audit.json")
        if digest(path) == EXTERNAL_UNSAT_AUDIT_SHA256
    ]
    external_acceptance_paths = [
        path for path in root.rglob("acceptance-v1.json")
        if digest(path) == EXTERNAL_UNSAT_ACCEPTANCE_SHA256
    ]
    if len(external_audit_paths) != 1 or len(external_acceptance_paths) != 1:
        raise ValueError("external triple-UNSAT audit evidence differs")
    external_audit_path = external_audit_paths[0]
    external_acceptance_path = external_acceptance_paths[0]
    external_audit, external_audit_sha = read_record(external_audit_path)
    if (
        external_audit.get("schema")
        != "connectplay-novel-triple-unsat-shard-audit-v1"
        or external_audit.get("verified") is not True
        or external_audit.get("proof_manifest_sha256") != manifest_sha
        or len(external_audit.get("cases", [])) != 17
    ):
        raise ValueError("external triple-UNSAT audit result differs")
    triple_indices = {case["name"]: index for index, case in enumerate(triples, 1)}
    external_relative = str(external_audit_path.relative_to(root))
    for row in external_audit["cases"]:
        index = triple_indices.get(row.get("name"))
        if index is None or row != expected_result(triples[index - 1]):
            raise ValueError("external triple-UNSAT case differs")
        if index > 90 and index not in selected:
            selected[index] = {
                "triple_index": index,
                "file": external_relative,
                "sha256": external_audit_sha,
                "source": "triple-unsat-audit-r2",
            }

    evidence_files = {
        str(path.relative_to(root)): digest(path)
        for path in sorted(item for item in root.rglob("*") if item.is_file())
    }
    entries = [selected[index] for index in sorted(selected)]
    checkpoint = {
        "schema": "connectplay-novel-full-audit-rolling-checkpoint-v1",
        "proof_manifest_sha256": manifest_sha,
        "base_checkpoint_file": "base/checkpoint.json",
        "base_checkpoint_sha256": base_sha,
        "paired_prefix": 61,
        "triple_prefix": 90,
        "completed_case_records": len(entries),
        "completed_triple_indices": sorted(selected),
        "remaining_cases": 84 - len(entries),
        "case_records": entries,
        "stopped_run_summaries": run_summaries,
        "external_unsat_acceptance_file": str(external_acceptance_path.relative_to(root)),
        "external_unsat_acceptance_sha256": EXTERNAL_UNSAT_ACCEPTANCE_SHA256,
        "evidence_files": evidence_files,
        "boundary": "Only the original ordered prefix and individually persisted, "
        "hash-bound resume records are reused. All other indices remain pending.",
    }
    checkpoint_sha = write_record(output, checkpoint)
    print(
        json.dumps(
            {
                "completed_case_records": len(entries),
                "remaining_cases": 84 - len(entries),
                "checkpoint_sha256": checkpoint_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
