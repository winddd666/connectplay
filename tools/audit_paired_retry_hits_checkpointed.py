"""Checkpointed cold audit of paired-retry forcing-type model hits."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.audit_paired_retry_forcing_types import cold_has_embedding, load_models


def digest_value(value) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--equivalence-audit", type=Path, required=True)
    parser.add_argument("--equivalence-sha256", required=True)
    args = parser.parse_args()
    root = args.proofs.resolve(strict=True)
    manifest, manifest_sha = read_record(root / "manifest.json")
    catalog, catalog_sha = read_record(
        root / manifest["types_file"], manifest["types_file_sha256"]
    )
    equivalence, equivalence_sha = read_record(
        args.equivalence_audit.resolve(strict=True), args.equivalence_sha256
    )
    if (
        manifest.get("schema")
        != "connectplay-paired-retry-minimal-forcing-manifest-v1"
        or catalog.get("schema")
        != "connectplay-paired-retry-minimal-forcing-types-v1"
        or len(catalog.get("types", ())) != 404
        or equivalence_sha != args.equivalence_sha256
        or equivalence.get("verified") is not True
        or equivalence.get("trials") != 700
    ):
        raise ValueError("hit-only audit inputs or equivalence evidence differ")
    models, models_source = load_models(catalog)
    output = args.output
    checkpoints = output / "checkpoints"
    output.mkdir(parents=True, exist_ok=True)
    checkpoints.mkdir(parents=True, exist_ok=True)
    if (output / "audit.json").exists():
        raise ValueError("completed hit audit already exists")

    cases_hit = set()
    checkpoint_bindings = []
    for index, row in enumerate(catalog["types"]):
        abstract = tuple(row["abstract_targets"])
        expected = {
            "schema": "connectplay-paired-retry-hit-checkpoint-v1",
            "type_index": index,
            "type_id": row["type_id"],
            "abstract_targets_sha256": digest_value(row["abstract_targets"]),
            "models_manifest_sha256": models_source["manifest_sha256"],
            "model_hit_indices": None,
        }
        path = checkpoints / f"hit-{index:03d}.json"
        if path.exists():
            checkpoint, checkpoint_sha = read_record(path)
            if {**checkpoint, "model_hit_indices": None} != expected:
                raise ValueError(f"checkpoint {index} does not match its frozen input")
            hits = checkpoint["model_hit_indices"]
        else:
            hits = [
                model_index
                for model_index, pool in enumerate(models)
                if cold_has_embedding(pool, abstract)
            ]
            checkpoint = {**expected, "model_hit_indices": hits}
            checkpoint_sha = write_record(path, checkpoint)
        if (
            hits != row["current_depth7_model_hit_indices"]
            or len(hits) != row["current_depth7_model_hits"]
        ):
            raise ValueError(f"cold model hits differ for type {index}")
        cases_hit.update(hits)
        checkpoint_bindings.append(
            {"file": path.name, "sha256": checkpoint_sha, "hits": len(hits)}
        )

    if (
        len(cases_hit) != catalog["current_models_hit_by_at_least_one_retained_type"]
        or len(cases_hit) != manifest["current_depth7_models_hit"]
    ):
        raise ValueError("cold model-hit union differs")
    report = {
        "schema": "connectplay-paired-retry-hit-only-audit-v1",
        "verified": True,
        "scope": (
            "Independent model-hit recomputation only; this is not the full "
            "forcing-tree audit."
        ),
        "proof_manifest_sha256": manifest_sha,
        "types_file_sha256": catalog_sha,
        "equivalence_audit_sha256": equivalence_sha,
        "types": len(catalog["types"]),
        "models": len(models),
        "models_hit": len(cases_hit),
        "checkpoint_count": len(checkpoint_bindings),
        "checkpoints": checkpoint_bindings,
        "current_auditor_sha256": digest(Path(__file__)),
    }
    audit_sha = write_record(output / "audit.json", report)
    print(json.dumps({"verified": True, "audit_sha256": audit_sha, **report}), flush=True)


if __name__ == "__main__":
    main()
