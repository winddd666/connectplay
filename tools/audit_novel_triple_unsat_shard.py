"""Cold-audit exactly the 17 triple novel-UNSAT exclusions."""

from __future__ import annotations

import argparse
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.audit_novel_structural_forcing_screen import audit_triple

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=12)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 12:
        parser.error("a new audit directory and 1..12 workers are required")
    screen_root = args.proofs.resolve(strict=True)
    manifest, manifest_sha = read_record(screen_root / "manifest.json")
    if (
        manifest.get("schema") != "connectplay-novel-structural-forcing-manifest-v1"
        or manifest.get("input_cases") != 235
        or manifest.get("domain_status_counts", {}).get("triple")
        != {"novel_sat": 157, "novel_unsat": 17}
    ):
        raise ValueError("cold novel manifest scope differs")

    parent_path = ROOT / manifest["parent_manifest"]
    parent, parent_sha = read_record(parent_path, manifest["parent_manifest_sha256"])
    parent_audit, parent_audit_sha = read_record(
        ROOT / manifest["parent_audit"], manifest["parent_audit_sha256"]
    )
    library_path = ROOT / manifest["library_manifest"]
    library, library_sha = read_record(library_path, manifest["library_manifest_sha256"])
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
        raise ValueError("cold novel dependency binding differs")
    types = [
        {
            "type_id": row["type_id"],
            "target_count": row["target_count"],
            "abstract_targets": row["abstract_targets"],
        }
        for row in catalog["types"]
    ]

    t6_path = ROOT / parent["triple_parent_manifest"]
    t6, _ = read_record(t6_path, parent["triple_parent_manifest_sha256"])
    triple_base, _ = read_record(ROOT / t6["parent_screen"], t6["parent_screen_sha256"])
    source_screen, _ = read_record(ROOT / triple_base["screen"], triple_base["screen_sha256"])
    source_rows = [
        row for row in source_screen["rows"]
        if row["skeleton"]["status"] == "pair_skeleton_sat"
    ]
    parent_cases = {case["name"]: case for case in parent["cases"]}
    selected = [
        case for case in manifest["cases"]
        if case["domain"] == "triple" and case["status"] == "novel_unsat"
    ]
    if len(selected) != 17 or len(parent_cases) != 235:
        raise ValueError("triple UNSAT shard cardinality differs")
    tasks = []
    for case in selected:
        parent_case = parent_cases[case["parent_name"]]
        tasks.append(
            (
                case,
                parent_case,
                source_rows[parent_case["parent_sequence"] - 1],
                (str(parent_path.parent), str(t6_path.parent)),
                str(screen_root),
                types,
            )
        )
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        audited = list(executor.map(audit_triple, tasks, chunksize=1))
    if (
        len(audited) != 17
        or any(row["domain"] != "triple" or row["status"] != "novel_unsat" for row in audited)
        or [row["name"] for row in audited] != [case["name"] for case in selected]
    ):
        raise ValueError("triple UNSAT shard result differs")
    args.output.mkdir(parents=True)
    record = {
        "schema": "connectplay-novel-triple-unsat-shard-audit-v1",
        "verified": True,
        "scope": "all 17 triple novel_unsat cases from the frozen 235-case manifest",
        "proof_manifest_sha256": manifest_sha,
        "parent_manifest_sha256": parent_sha,
        "parent_audit_sha256": parent_audit_sha,
        "library_manifest_sha256": library_sha,
        "library_audit_sha256": library_audit_sha,
        "types_file_sha256": catalog_sha,
        "forcing_types": len(types),
        "triple_novel_unsat": len(audited),
        "cases": audited,
        "current_auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "base_auditor_sha256": hashlib.sha256(
            (ROOT / "tools/audit_novel_structural_forcing_screen.py").read_bytes()
        ).hexdigest(),
        "boundary": "Each audited UNSAT is a strict structural exclusion under the frozen finite forcing system.",
    }
    audit_sha = write_record(args.output / "audit.json", record)
    print(json.dumps({"verified": True, "cases": 17, "audit_sha256": audit_sha}), flush=True)


if __name__ == "__main__":
    main()
