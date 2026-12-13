"""Export the 16 cold-checked SAT models from the paired combined frontier."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN = ROOT / (
    "certificates/defense-paired-safe-transport-v1/"
    "combined-old267-new404-v1/run-local-r1"
)
DEFAULT_AUDIT = ROOT / (
    "certificates/defense-paired-safe-transport-v1/combined-old267-new404-v1/"
    "independent-audit-v1/audit.json"
)
EXPECTED_SUMMARY_SHA256 = (
    "3bd8cfc239dcd4e098c7a6866491012431e486db198ecde97f9746c1812a5ae3"
)
EXPECTED_AUDIT_SHA256 = (
    "ab6f170cf1a16ef79adec537306e48b58484f1b990134c10886af12e00740977"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--run", type=Path, default=DEFAULT_RUN)
    parser.add_argument("--audit", type=Path, default=DEFAULT_AUDIT)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("output must be a new file below an existing directory")

    run = args.run.resolve(strict=True)
    summary_path = run / "summary.json"
    summary, summary_sha = read_record(summary_path, EXPECTED_SUMMARY_SHA256)
    audit_path = args.audit.resolve(strict=True)
    audit, audit_sha = read_record(audit_path, EXPECTED_AUDIT_SHA256)
    if (
        summary_sha != EXPECTED_SUMMARY_SHA256
        or summary.get("schema") != "connectplay-paired-old267-new404-summary-v1"
        or summary.get("status_counts") != {"sat": 16, "unsat": 45}
        or len(summary.get("frontier", [])) != 61
        or audit_sha != EXPECTED_AUDIT_SHA256
        or audit.get("schema") != "connectplay-paired-old267-new404-audit-v1"
        or audit.get("verified") is not True
        or audit.get("run_summary_sha256") != summary_sha
        or audit.get("incremental_status_counts")
        != {"incremental_sat": 16, "incremental_unsat": 13}
    ):
        raise ValueError("combined paired frontier or independent audit differs")

    audited = {
        row["proof_sha256"]: row
        for row in audit["rows"]
        if row["status"] == "incremental_sat"
    }
    cases = []
    for row in summary["frontier"]:
        if row["combined_status"] != "sat":
            continue
        proof_path = run / row["proof"]
        proof, proof_sha = read_record(proof_path, row["proof_sha256"])
        audit_row = audited.get(proof_sha)
        targets = proof.get("model_targets")
        if (
            proof.get("schema")
            != "connectplay-four-batch-incremental-screen-proof-v2"
            or proof.get("domain") != "paired"
            or proof.get("status") != "incremental_sat"
            or audit_row is None
            or audit_row["name"] != proof["name"]
            or not isinstance(targets, list)
            or not targets
            or any(type(mask) is not int or mask <= 0 for mask in targets)
            or len(targets) != len(set(targets))
        ):
            raise ValueError(f"SAT proof {proof_path} differs")
        cases.append(
            {
                "original_model_index_zero_based": row[
                    "original_model_index_zero_based"
                ],
                "parent_name": row["parent_name"],
                "shape_class": row["shape_class"],
                "source_lattice": row["source_lattice"],
                "pairing": row["pairing"],
                "separation_rounds": row["new404_rounds"],
                "new404_clauses": row["new404_clauses"],
                "proof": str(proof_path.relative_to(ROOT)),
                "proof_sha256": proof_sha,
                "model_targets": targets,
            }
        )
    if len(cases) != 16 or len(audited) != 16:
        raise ValueError("expected exactly 16 audited SAT survivor models")

    payload = {
        "schema": "connectplay-paired-combined-survivor-models-v1",
        "cases": cases,
        "case_count": len(cases),
        "combined_summary": str(summary_path.relative_to(ROOT)),
        "combined_summary_sha256": summary_sha,
        "independent_audit": str(audit_path.relative_to(ROOT)),
        "independent_audit_sha256": audit_sha,
        "current_tool_sha256": digest(Path(__file__)),
        "boundary": (
            "These are fresh SAT models of the reconstructed combined constraints. "
            "They are search seeds, not LocalGame safety proofs."
        ),
    }
    output_sha = write_record(args.output, payload)
    print({"cases": len(cases), "output_sha256": output_sha})


if __name__ == "__main__":
    main()
