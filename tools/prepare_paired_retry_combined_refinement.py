"""Prepare the 61-case old-267 plus paired-retry-404 refinement frontier."""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.prepare_four_batch_forcing_incremental_screen import (
    load_prior_screen,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RETRY_PROOFS = ROOT / (
    "certificates/defense-paired-safe-transport-v1/remote-mining-r3/"
    "artifacts-r3/proofs-v1"
)
DEFAULT_HIT_AUDIT = ROOT / (
    "certificates/defense-paired-safe-transport-v1/remote-mining-r3/"
    "artifacts-r3/hit-only-cold-audit-v1/audit.json"
)
DEFAULT_PRIOR_SCREEN = ROOT / (
    "certificates/defense-novel-structural-forcing-v1/"
    "assembled-complete-r1/manifest.json"
)
PRIORITY_PARENT = (
    "depth7-020-paired-depth6-028-depth5-043-case-087-"
    "shape-1513-hnf-2-0-6-axis-0"
)


def relative(path: Path) -> str:
    return str(path.resolve(strict=True).relative_to(ROOT))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retry-proofs", type=Path, default=DEFAULT_RETRY_PROOFS)
    parser.add_argument("--hit-audit", type=Path, default=DEFAULT_HIT_AUDIT)
    parser.add_argument(
        "--prior-screen-manifest", type=Path, default=DEFAULT_PRIOR_SCREEN
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("output must be a new file below an existing directory")

    proofs = args.retry_proofs.resolve(strict=True)
    retry_manifest, retry_manifest_sha = read_record(proofs / "manifest.json")
    retry_catalog_path = proofs / retry_manifest["types_file"]
    retry_catalog, retry_catalog_sha = read_record(
        retry_catalog_path, retry_manifest["types_file_sha256"]
    )
    hit_audit, hit_audit_sha = read_record(args.hit_audit.resolve(strict=True))
    if (
        retry_manifest.get("schema")
        != "connectplay-paired-retry-minimal-forcing-manifest-v1"
        or retry_manifest.get("retained_types") != 404
        or retry_manifest.get("hit_estimate_only") is not True
        or retry_catalog.get("schema")
        != "connectplay-paired-retry-minimal-forcing-types-v1"
        or len(retry_catalog.get("types", [])) != 404
        or retry_catalog_sha != retry_manifest["types_file_sha256"]
        or hit_audit.get("schema") != "connectplay-paired-retry-hit-only-audit-v1"
        or hit_audit.get("verified") is not True
        or hit_audit.get("types") != 404
        or hit_audit.get("models") != 61
        or hit_audit.get("models_hit") != 60
        or hit_audit.get("proof_manifest_sha256") != retry_manifest_sha
        or hit_audit.get("types_file_sha256") != retry_catalog_sha
    ):
        raise ValueError("paired-retry library or hit-only audit identity differs")

    structural_tasks, roots, prior_binding, prior_types = load_prior_screen(
        args.prior_screen_manifest.resolve(strict=True)
    )
    paired_tasks = [task for task in structural_tasks if task["domain"] == "paired"]
    if len(paired_tasks) != 29:
        raise ValueError("expected the 29 old-267 paired SAT cases")
    paired_tasks.sort(
        key=lambda task: (
            task["parent_case"]["name"] != PRIORITY_PARENT,
            task["parent_case"]["name"],
        )
    )
    for index, task in enumerate(paired_tasks):
        task["task_index"] = index

    prior_manifest, _prior_manifest_sha = read_record(
        args.prior_screen_manifest.resolve(strict=True)
    )
    prior_paired = [row for row in prior_manifest["cases"] if row["domain"] == "paired"]
    counts = Counter(row["status"] for row in prior_paired)
    if len(prior_paired) != 61 or counts != {"novel_sat": 29, "novel_unsat": 32}:
        raise ValueError("old-267 paired frontier differs")
    cases = []
    scheduled_by_parent = {
        task["parent_case"]["name"]: task["task_index"] for task in paired_tasks
    }
    for original_index, row in enumerate(prior_paired):
        cases.append(
            {
                "original_model_index_zero_based": original_index,
                "parent_name": row["parent_name"],
                "shape_class": row["shape_class"],
                "source_lattice": row["source_lattice"],
                "pairing": row["pairing"],
                "old267_status": row["status"],
                "old267_proof": relative(
                    args.prior_screen_manifest.resolve(strict=True).parent
                    / row["proof_file"]
                ),
                "old267_proof_sha256": row["proof_file_sha256"],
                "scheduled_task_index": scheduled_by_parent.get(row["parent_name"]),
            }
        )

    types = [
        {
            "type_id": row["type_id"],
            "target_count": row["target_count"],
            "atom_counts": row["atom_counts"],
            "abstract_targets": row["abstract_targets"],
        }
        for row in retry_catalog["types"]
    ]
    payload = {
        # Reuse the already cold-validating paired case runner.  This schema is
        # its dispatch contract; the narrower scope is bound below.
        "schema": "connectplay-four-batch-incremental-screen-job-v2",
        "scope": "all 61 paired cases under a fresh-model old-267 plus new-404 refinement",
        "library": {
            "manifest": relative(proofs / "manifest.json"),
            "manifest_sha256": retry_manifest_sha,
            "catalog": relative(retry_catalog_path),
            "catalog_sha256": retry_catalog_sha,
            "hit_only_audit": relative(args.hit_audit.resolve(strict=True)),
            "hit_only_audit_sha256": hit_audit_sha,
            "full_cold_audit_status": "incomplete",
        },
        "types": types,
        "prior_types": prior_types,
        "type_counts": dict(
            sorted(Counter(row["target_count"] for row in types).items())
        ),
        "dependencies": {
            "prior_screen": prior_binding,
            "roots": roots,
        },
        "scheduled_counts": {"paired": len(paired_tasks)},
        "tasks": paired_tasks,
        "cases": cases,
        "carried_old267_unsat": 32,
        "scheduled_old267_sat": 29,
        "priority_parent": PRIORITY_PARENT,
        "fresh_model_contract": (
            "The solver contains all cold-checked old-267 clauses before each new solve; "
            "each loop calls solver.check(), extracts that fresh complete model, adds every "
            "embedding of the first violated new-404 type, and repeats."
        ),
        "current_tool_sha256": digest(Path(__file__)),
        "boundary": (
            "The old-267 baseline is independently audited.  The new-404 model-hit audit "
            "is complete, while its full independent forcing-tree/source audit is incomplete; "
            "combined outcomes are exploratory until that audit is finished."
        ),
    }
    output_sha = write_record(args.output, payload)
    print(
        {
            "cases": len(cases),
            "carried_old267_unsat": 32,
            "scheduled_old267_sat": len(paired_tasks),
            "priority_task": paired_tasks[0]["name"],
            "output_sha256": output_sha,
        }
    )


if __name__ == "__main__":
    main()
