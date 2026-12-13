"""Assemble audited remote tree results into a new minimal forcing library."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.block_search import replay_search_certificate
from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import atom_counts, verify_forcing_tree

ROOT = Path(__file__).resolve().parents[1]
DEPLOYMENT = ROOT / "certificates/defense-four-batch-forcing-v1/deployment-v2"
DEPLOYMENT_AUDIT = ROOT / (
    "certificates/defense-four-batch-forcing-v1/"
    "independent-audit-deployment-v2/audit.json"
)
EXPLORATION = ROOT / (
    "certificates/defense-four-batch-forcing-v1/exploration-v1/"
    "canonical-types.json.gz"
)
BATCH_AUDIT = ROOT / (
    "certificates/defense-four-tile-defense-v1/"
    "deployment-ranks13-899-v4/remote-run-r1/"
    "independent-audit-v1/audit.json"
)


def load_bundle(
    manifest_path: Path, audit_path: Path
) -> tuple[dict, set[tuple[int, tuple[int, ...]]]]:
    manifest, manifest_sha = read_record(manifest_path)
    audit, audit_sha = read_record(audit_path)
    catalog_key = next(
        key for key in ("types_file", "forcing_types_file") if key in manifest
    )
    digest_key = next(
        key
        for key in ("types_file_sha256", "forcing_types_sha256")
        if key in manifest
    )
    catalog_path = manifest_path.parent / manifest[catalog_key]
    catalog, catalog_sha = read_record(catalog_path, manifest[digest_key])
    if (
        audit.get("verified") is not True
        or audit.get("proof_manifest_sha256") != manifest_sha
        or catalog_sha != manifest[digest_key]
    ):
        raise ValueError(f"forcing bundle lacks its matching audit: {manifest_path}")
    signatures = {
        (row["target_count"], tuple(row["atom_counts"]))
        for row in catalog["types"]
    }
    return {
        "manifest": str(manifest_path.relative_to(ROOT)),
        "manifest_sha256": manifest_sha,
        "audit": str(audit_path.relative_to(ROOT)),
        "audit_sha256": audit_sha,
        "catalog": str(catalog_path.relative_to(ROOT)),
        "catalog_sha256": catalog_sha,
        "types": len(catalog["types"]),
    }, signatures


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("combined_audit", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--extra-bundle",
        action="append",
        nargs=2,
        metavar=("MANIFEST", "AUDIT"),
        default=[],
    )
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output directory must be new")
    combined_path = args.combined_audit.resolve(strict=True)
    combined, combined_sha = read_record(combined_path)
    deployment_path = DEPLOYMENT / "deployment.json"
    deployment, deployment_sha = read_record(deployment_path)
    deployment_audit, deployment_audit_sha = read_record(DEPLOYMENT_AUDIT)
    prepared_path = DEPLOYMENT / "source/prepared/manifest.json"
    prepared, prepared_sha = read_record(
        prepared_path, deployment["prepared_manifest_sha256"]
    )
    exploration, exploration_sha = read_record(EXPLORATION)
    batch_audit, batch_audit_sha = read_record(BATCH_AUDIT)
    batch_source = exploration["batch_source"]
    all_core_histogram = {
        int(key): value
        for key, value in batch_source["all_core_target_count_histogram"].items()
    }
    if (
        combined.get("schema")
        != "connectplay-four-batch-forcing-combined-results-audit-v1"
        or combined.get("verified") is not True
        or combined.get("input_cases") != 731
        or combined.get("verified_results") != 731
        or combined.get("parent_deployment_sha256") != deployment_sha
        or combined.get("parent_prepared_manifest_sha256") != prepared_sha
        or deployment_audit.get("verified") is not True
        or deployment_audit.get("deployment_sha256") != deployment_sha
        or prepared_sha != deployment["prepared_manifest_sha256"]
        or exploration_sha != deployment["exploration_sha256"]
        or batch_audit.get("verified") is not True
        or batch_audit.get("cases") != 887
        or batch_audit.get("batch_summary_sha256")
        != batch_source["batch_summary_sha256"]
        or sum(all_core_histogram.values()) != 7939
        or len(exploration.get("new_types", [])) != 731
    ):
        raise ValueError("combined forcing audit or deployment identity differs")
    combined_rows = {row["name"]: row for row in combined["results"]}
    if set(combined_rows) != {row["name"] for row in prepared["cases"]}:
        raise ValueError("combined forcing result set differs")
    result_rows = []
    final_occurrences = Counter()
    representatives = {}
    for case in prepared["cases"]:
        combined_row = combined_rows[case["name"]]
        result_path = ROOT / combined_row["result"]
        result, result_sha = read_record(
            result_path, combined_row["result_sha256"]
        )
        task_path = DEPLOYMENT / "source/prepared" / case["task"]
        task, task_sha = read_record(task_path, case["task_sha256"])
        if (
            result.get("schema") != "connectplay-four-batch-forcing-result-v1"
            or result.get("status") != "proved"
            or result.get("task") != task
            or result.get("task_sha256") != task_sha
            or result.get("verified_board_sizes") != [24, 36, 48]
            or result.get("single_target_deletions_without_eight_move_tree")
            != result.get("target_count")
        ):
            raise ValueError(f"remote forcing result differs: {case['name']}")
        targets = tuple(result["abstract_targets"])
        signature = tuple(result["atom_counts"])
        if (
            len(targets) != result["target_count"]
            or atom_counts(targets) != signature
            or sum(signature) != result["union_cells"]
        ):
            raise ValueError("remote forcing result incidence differs")
        nodes = [
            verify_forcing_tree(
                size, targets, result["maker_moves"], result["forcing_tree"]
            )
            for size in (24, 36, 48)
        ]
        if len(set(nodes)) != 1 or nodes[0] != result["forcing_tree_nodes"]:
            raise ValueError("remote forcing tree replay differs")
        representative = task["representative"]
        source_path = ROOT / representative["result"]
        source_result, _ = read_record(
            source_path, representative["result_sha256"]
        )
        core = source_result["search"]["cores"][representative["core_index"]]
        if (
            core["targets"] != representative["targets"]
            or core["checked_states"] != representative["checked_states"]
            or replay_search_certificate(
                48, core["targets"], core["attack"], defender=False
            )
            != core["checked_states"]
        ):
            raise ValueError("source 48-cell Maker core replay differs")
        key = result["target_count"], signature
        final_occurrences[key] += 1
        ranking = (
            result["maker_moves"],
            result["forcing_tree_nodes"],
            case["sequence"],
        )
        if key not in representatives or ranking < representatives[key][0]:
            representatives[key] = ranking, (
                case["name"],
                result_path,
                result_sha,
            )
        result_rows.append(
            {
                "name": case["name"],
                "result": str(result_path.relative_to(ROOT)),
                "result_sha256": result_sha,
                "original_target_count": result["original_target_count"],
                "final_target_count": result["target_count"],
                "maker_moves": result["maker_moves"],
                "forcing_tree_nodes": result["forcing_tree_nodes"],
            }
        )
    bundles = []
    existing = set()
    for row in exploration["existing_type_bundles"]:
        bundle, signatures = load_bundle(ROOT / row["manifest"], ROOT / row["audit"])
        bundles.append(bundle)
        existing.update(signatures)
    for manifest_text, audit_text in args.extra_bundle:
        bundle, signatures = load_bundle(
            Path(manifest_text).resolve(strict=True),
            Path(audit_text).resolve(strict=True),
        )
        bundles.append(bundle)
        existing.update(signatures)
    new_keys = sorted(key for key in final_occurrences if key not in existing)
    args.output.mkdir(parents=True)
    tree_root = args.output / "trees"
    tree_root.mkdir()
    by_count = Counter()
    types = []
    for key in new_keys:
        target_count, signature = key
        by_count[target_count] += 1
        type_id = (
            f"four-batch-minimal-{target_count}-{by_count[target_count]:03d}"
        )
        _, (case_name, result_path, result_sha) = representatives[key]
        result, checked_result_sha = read_record(result_path, result_sha)
        if checked_result_sha != result_sha or tuple(result["atom_counts"]) != signature:
            raise ValueError("representative forcing result changed during assembly")
        tree_sha = write_record(
            tree_root / f"{type_id}.json.gz",
            {
                "schema": "connectplay-four-batch-minimal-forcing-tree-v1",
                "type_id": type_id,
                "target_count": target_count,
                "atom_counts": list(signature),
                "abstract_targets": result["abstract_targets"],
                "maker_moves": result["maker_moves"],
                "forcing_tree": result["forcing_tree"],
                "forcing_tree_nodes": result["forcing_tree_nodes"],
                "verified_board_sizes": [24, 36, 48],
                "representative_remote_result": case_name,
                "representative_remote_result_sha256": result_sha,
            },
        )
        types.append(
            {
                "type_id": type_id,
                "target_count": target_count,
                "union_cells": sum(signature),
                "atom_counts": list(signature),
                "abstract_targets": result["abstract_targets"],
                "maker_moves": result["maker_moves"],
                "forcing_tree_nodes": result["forcing_tree_nodes"],
                "verified_board_sizes": [24, 36, 48],
                "source_input_types": final_occurrences[key],
                "tree_file": f"trees/{type_id}.json.gz",
                "tree_file_sha256": tree_sha,
                "representative_remote_result": case_name,
                "representative_remote_result_sha256": result_sha,
            }
        )
    catalog_sha = write_record(
        args.output / "forcing-types-four-batch-minimal.json.gz",
        {
            "schema": "connectplay-four-batch-minimal-forcing-types-v1",
            "target_counts": sorted(by_count),
            "verified_board_sizes": [24, 36, 48],
            "existing_type_bundles": bundles,
            "types": types,
        },
    )
    manifest = {
        "schema": "connectplay-four-batch-minimal-forcing-library-manifest-v1",
        "scope": "inclusion-minimized forcing types from all 731 audited-batch inputs",
        "deployment": str(deployment_path.relative_to(ROOT)),
        "deployment_sha256": deployment_sha,
        "deployment_audit": str(DEPLOYMENT_AUDIT.relative_to(ROOT)),
        "deployment_audit_sha256": deployment_audit_sha,
        "prepared_manifest_sha256": prepared_sha,
        "combined_results_audit": str(combined_path.relative_to(ROOT)),
        "combined_results_audit_sha256": combined_sha,
        "source_batch_audit": str(BATCH_AUDIT.relative_to(ROOT)),
        "source_batch_audit_sha256": batch_audit_sha,
        "source_learned_cores": sum(all_core_histogram.values()),
        "input_types": len(result_rows),
        "input_type_counts": prepared["input_type_counts"],
        "final_distinct_type_counts": {
            str(count): len(
                {signature for size, signature in final_occurrences if size == count}
            )
            for count in sorted({size for size, _ in final_occurrences})
        },
        "new_type_counts": {str(key): value for key, value in sorted(by_count.items())},
        "forcing_types": len(types),
        "types_file": "forcing-types-four-batch-minimal.json.gz",
        "types_file_sha256": catalog_sha,
        "tree_nodes": sum(row["forcing_tree_nodes"] for row in types),
        "source_attacks_replayed": len(result_rows),
        "results": result_rows,
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "Every catalog type has an explicit Maker tree replayed on "
        "24, 36, and 48 cells. Structural coverage effects require a separate screen.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "input_types": len(result_rows),
                "final_distinct_type_counts": manifest["final_distinct_type_counts"],
                "new_type_counts": manifest["new_type_counts"],
                "forcing_types": len(types),
                "types_file_sha256": catalog_sha,
                "manifest_sha256": manifest_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
