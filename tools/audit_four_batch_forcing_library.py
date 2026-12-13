"""Cold-audit the minimal forcing library mined from the 48-cell batch."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from connectplay.block_search import replay_search_certificate
from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import (
    atom_counts,
    canonical_incidence,
    find_forcing_tree,
    targets_from_atoms,
    verify_forcing_tree,
)

ROOT = Path(__file__).resolve().parents[1]
EXPLORATION = ROOT / (
    "certificates/defense-four-batch-forcing-v1/exploration-v1/"
    "canonical-types.json.gz"
)
BATCH_AUDIT = ROOT / (
    "certificates/defense-four-tile-defense-v1/"
    "deployment-ranks13-899-v4/remote-run-r1/independent-audit-v1/audit.json"
)


def first_tree(targets: tuple[int, ...], maximum: int = 8):
    for depth in range(1, maximum + 1):
        tree = find_forcing_tree(24, targets, depth)
        if tree is not None:
            return depth, tree
    return None


def check_minimal_type(row: dict) -> dict:
    """Recompute every single-target deletion independently."""
    targets = tuple(row["abstract_targets"])
    deletion_results = [
        first_tree(tuple(item for item in targets if item != target))
        for target in targets
    ]
    if any(result is not None for result in deletion_results):
        raise ValueError(f"catalog type is not inclusion-minimal: {row['type_id']}")
    return {
        "type_id": row["type_id"],
        "single_target_deletions_checked": len(targets),
    }


def load_existing(catalog: dict) -> tuple[set[tuple[int, tuple[int, ...]]], list[dict]]:
    signatures = set()
    bindings = []
    for source in catalog["existing_type_bundles"]:
        manifest_path = ROOT / source["manifest"]
        _manifest, manifest_sha = read_record(
            manifest_path, source["manifest_sha256"]
        )
        audit, audit_sha = read_record(
            ROOT / source["audit"], source["audit_sha256"]
        )
        type_catalog, type_sha = read_record(
            ROOT / source["catalog"], source["catalog_sha256"]
        )
        if (
            manifest_sha != source["manifest_sha256"]
            or audit_sha != source["audit_sha256"]
            or type_sha != source["catalog_sha256"]
            or audit.get("verified") is not True
            or audit.get("proof_manifest_sha256") != manifest_sha
        ):
            raise ValueError("existing forcing bundle lacks its matching cold audit")
        for row in type_catalog["types"]:
            signatures.add((row["target_count"], tuple(row["atom_counts"])))
        bindings.append(source)
    return signatures, bindings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    if not 1 <= args.workers <= 4:
        parser.error("1..4 workers are required")
    if args.output.exists() and (args.output / "audit.json").exists():
        parser.error("the completed audit output already exists")

    root = args.proofs.resolve(strict=True)
    manifest, manifest_sha = read_record(root / "manifest.json")
    if (
        manifest.get("schema")
        != "connectplay-four-batch-minimal-forcing-library-manifest-v1"
        or manifest.get("source_learned_cores") != 7939
        or manifest.get("input_types") != 731
        or manifest.get("source_attacks_replayed") != 731
    ):
        raise ValueError("four-batch library manifest scope differs")
    catalog, catalog_sha = read_record(
        root / manifest["types_file"], manifest["types_file_sha256"]
    )
    if (
        catalog.get("schema")
        != "connectplay-four-batch-minimal-forcing-types-v1"
        or catalog.get("verified_board_sizes") != [24, 36, 48]
    ):
        raise ValueError("four-batch type catalog identity differs")

    combined_path = ROOT / manifest["combined_results_audit"]
    combined, combined_sha = read_record(
        combined_path, manifest["combined_results_audit_sha256"]
    )
    exploration, exploration_sha = read_record(EXPLORATION)
    batch_audit, batch_audit_sha = read_record(
        BATCH_AUDIT, manifest["source_batch_audit_sha256"]
    )
    deployment, deployment_sha = read_record(ROOT / manifest["deployment"])
    deployment_audit, deployment_audit_sha = read_record(
        ROOT / manifest["deployment_audit"],
        manifest["deployment_audit_sha256"],
    )
    if (
        combined_sha != manifest["combined_results_audit_sha256"]
        or combined.get("verified") is not True
        or combined.get("verified_results") != 731
        or deployment_sha != manifest["deployment_sha256"]
        or deployment_audit_sha != manifest["deployment_audit_sha256"]
        or deployment_audit.get("verified") is not True
        or deployment_audit.get("deployment_sha256") != deployment_sha
        or exploration_sha != deployment["exploration_sha256"]
        or batch_audit_sha != manifest["source_batch_audit_sha256"]
        or batch_audit.get("verified") is not True
        or batch_audit.get("cases") != 887
        or sum(
            exploration["batch_source"]["all_core_target_count_histogram"].values()
        )
        != 7939
    ):
        raise ValueError("four-batch source bindings differ")

    existing, existing_bindings = load_existing(catalog)
    combined_rows = {row["name"]: row for row in combined["results"]}
    if len(combined_rows) != 731 or len(manifest.get("results", [])) != 731:
        raise ValueError("combined forcing results are not unique")
    occurrences = Counter()
    result_bindings = {}
    source_attacks = 0
    source_attack_states = 0
    for result_row in manifest["results"]:
        name = result_row["name"]
        combined_row = combined_rows[name]
        result_path = ROOT / result_row["result"]
        if (
            result_row["result"] != combined_row["result"]
            or result_row["result_sha256"] != combined_row["result_sha256"]
        ):
            raise ValueError("library and combined result binding differ")
        result, result_sha = read_record(result_path, result_row["result_sha256"])
        result_bindings[name] = result_path, result_sha
        targets = tuple(result["abstract_targets"])
        signature = tuple(result["atom_counts"])
        if (
            result.get("status") != "proved"
            or canonical_incidence(targets) != signature
            or atom_counts(targets) != signature
            or result["single_target_deletions_without_eight_move_tree"]
            != len(targets)
        ):
            raise ValueError("combined forcing result incidence differs")
        nodes = [
            verify_forcing_tree(
                board_size,
                targets,
                result["maker_moves"],
                result["forcing_tree"],
            )
            for board_size in (24, 36, 48)
        ]
        if len(set(nodes)) != 1 or nodes[0] != result["forcing_tree_nodes"]:
            raise ValueError("combined forcing result tree differs")
        occurrences[len(targets), signature] += 1

        representative = result["task"]["representative"]
        source_path = ROOT / representative["result"]
        source_result, source_sha = read_record(
            source_path, representative["result_sha256"]
        )
        core = source_result["search"]["cores"][representative["core_index"]]
        if (
            source_sha != representative["result_sha256"]
            or core["targets"] != representative["targets"]
            or core["checked_states"] != representative["checked_states"]
        ):
            raise ValueError("representative source attack binding differs")
        checked = replay_search_certificate(
            48, core["targets"], core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("representative source attack replay differs")
        source_attacks += 1
        source_attack_states += checked

    expected_keys = sorted(key for key in occurrences if key not in existing)
    types = catalog["types"]
    if len(types) != manifest["forcing_types"] or len(types) != len(expected_keys):
        raise ValueError("cold four-batch type census differs")
    counters = Counter()
    tree_nodes = 0
    for row, (target_count, signature) in zip(types, expected_keys, strict=True):
        counters[target_count] += 1
        abstract = targets_from_atoms(signature)
        if (
            row["type_id"]
            != f"four-batch-minimal-{target_count}-{counters[target_count]:03d}"
            or row["target_count"] != target_count
            or row["union_cells"] != sum(signature)
            or tuple(row["atom_counts"]) != signature
            or tuple(row["abstract_targets"]) != abstract
            or row["maker_moves"] not in range(1, 9)
            or row["verified_board_sizes"] != [24, 36, 48]
            or row["source_input_types"] != occurrences[target_count, signature]
        ):
            raise ValueError("cold four-batch catalog row differs")
        tree_record, tree_sha = read_record(
            root / row["tree_file"], row["tree_file_sha256"]
        )
        if (
            tree_sha != row["tree_file_sha256"]
            or tree_record.get("schema")
            != "connectplay-four-batch-minimal-forcing-tree-v1"
            or tree_record.get("type_id") != row["type_id"]
            or tree_record.get("target_count") != target_count
            or tuple(tree_record.get("atom_counts", [])) != signature
            or tuple(tree_record.get("abstract_targets", [])) != abstract
            or tree_record.get("maker_moves") != row["maker_moves"]
            or tree_record.get("forcing_tree_nodes") != row["forcing_tree_nodes"]
            or tree_record.get("verified_board_sizes") != [24, 36, 48]
            or tree_record.get("representative_remote_result")
            != row["representative_remote_result"]
            or tree_record.get("representative_remote_result_sha256")
            != row["representative_remote_result_sha256"]
        ):
            raise ValueError("cold four-batch split tree record differs")
        nodes = [
            verify_forcing_tree(
                size,
                abstract,
                row["maker_moves"],
                tree_record["forcing_tree"],
            )
            for size in (24, 36, 48)
        ]
        if len(set(nodes)) != 1 or nodes[0] != row["forcing_tree_nodes"]:
            raise ValueError("cold four-batch catalog tree differs")
        result_path, expected_result_sha = result_bindings[
            row["representative_remote_result"]
        ]
        result, result_sha = read_record(result_path, expected_result_sha)
        if (
            result_sha != row["representative_remote_result_sha256"]
            or tuple(result["atom_counts"]) != signature
        ):
            raise ValueError("cold four-batch representative result differs")
        tree_nodes += nodes[0]

    expected_counts = {str(key): value for key, value in sorted(counters.items())}
    if (
        expected_counts != manifest["new_type_counts"]
        or catalog["target_counts"] != sorted(counters)
        or tree_nodes != manifest["tree_nodes"]
        or source_attacks != manifest["source_attacks_replayed"]
        or catalog["existing_type_bundles"] != existing_bindings
    ):
        raise ValueError("cold four-batch aggregate differs")

    args.output.mkdir(parents=True, exist_ok=True)
    checkpoints = args.output / "minimality"
    checkpoints.mkdir(exist_ok=True)
    minimality_by_id = {}
    pending = []
    for row in types:
        checkpoint = checkpoints / f"{row['type_id']}.json"
        if checkpoint.exists():
            result, _sha = read_record(checkpoint)
            if (
                result.get("schema")
                != "connectplay-four-batch-minimality-checkpoint-v1"
                or result.get("type_id") != row["type_id"]
                or result.get("single_target_deletions_checked")
                != row["target_count"]
                or result.get("proof_manifest_sha256") != manifest_sha
            ):
                raise ValueError("minimality checkpoint identity differs")
            minimality_by_id[row["type_id"]] = result
        else:
            pending.append(row)
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        futures = {executor.submit(check_minimal_type, row): row for row in pending}
        for completed, future in enumerate(as_completed(futures), 1):
            result = future.result()
            result.update(
                {
                    "schema": "connectplay-four-batch-minimality-checkpoint-v1",
                    "proof_manifest_sha256": manifest_sha,
                }
            )
            write_record(checkpoints / f"{result['type_id']}.json", result)
            minimality_by_id[result["type_id"]] = result
            if completed % 10 == 0 or completed == len(pending):
                print(
                    json.dumps(
                        {
                            "minimality_completed_this_run": completed,
                            "minimality_total_completed": len(minimality_by_id),
                            "minimality_total": len(types),
                        }
                    ),
                    flush=True,
                )
    minimality_rows = [minimality_by_id[row["type_id"]] for row in types]
    audit = {
        "schema": "connectplay-four-batch-minimal-forcing-library-audit-v1",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        "types_file_sha256": catalog_sha,
        "source_batch_audit_sha256": batch_audit_sha,
        "combined_results_audit_sha256": combined_sha,
        "source_learned_cores": 7939,
        "input_types": 731,
        "forcing_types": len(types),
        "type_counts": expected_counts,
        "tree_nodes_on_each_board_size": tree_nodes,
        "source_attacks_replayed": source_attacks,
        "source_attack_states": source_attack_states,
        "single_target_deletions_checked": sum(
            row["single_target_deletions_checked"] for row in minimality_rows
        ),
        "current_auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "The cold audit independently replays all 731 source attacks and "
        "result trees, rebuilds the canonical de-duplicated census, and recomputes "
        "the absence of a <=8-move tree after every single-target deletion.",
    }
    audit_sha = write_record(args.output / "audit.json", audit)
    print(
        json.dumps(
            {
                "verified": True,
                "forcing_types": len(types),
                "type_counts": expected_counts,
                "single_target_deletions_checked": audit[
                    "single_target_deletions_checked"
                ],
                "audit_sha256": audit_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
