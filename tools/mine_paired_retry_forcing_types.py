"""Mine new inclusion-minimal short Maker types from paired retry cores."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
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
from tools.prove_paired_structural_forcing import digest_value

ROOT = Path(__file__).resolve().parents[1]
DEPTH6 = ROOT / "certificates/defense-paired-structural-forcing-depth6-v1/proofs-v2"
DEPTH6_AUDIT = (
    ROOT
    / "certificates/defense-paired-structural-forcing-depth6-v1/independent-audit-v1/audit.json"
)
RETRY_AUDIT = ROOT / "certificates/defense-paired-tile-defense-v1/independent-audit-retry-r1"
RETRY_ROOT = ROOT / (
    "certificates/defense-paired-tile-defense-v1/deployment-batch-retry-v1/"
    "remote-run-r1/connectplay-paired-tile-defense-retry-v1-20260906-r1"
)
DEPTH7 = ROOT / "certificates/defense-structural-forcing-depth7-v1/proofs-v1"
DEPTH7_AUDIT = (
    ROOT / "certificates/defense-structural-forcing-depth7-v1/independent-audit-v1/audit.json"
)
NOVEL = ROOT / "certificates/defense-novel-structural-forcing-v1/proofs-v1"
NOVEL_AUDIT = (
    ROOT / "certificates/defense-novel-structural-forcing-v1/independent-audit-v1/audit.json"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_task(targets: list[int]) -> tuple[int, ...]:
    return canonical_incidence(tuple(targets))


def first_tree(targets: tuple[int, ...], maximum: int):
    for depth in range(1, maximum + 1):
        tree = find_forcing_tree(24, targets, depth)
        if tree is not None:
            return depth, tree
    return None


def minimize_tree_task(task):
    original_count, signature = task
    current = list(targets_from_atoms(signature))
    initial = first_tree(tuple(current), 8)
    if initial is None:
        return {
            "original_target_count": original_count,
            "original_signature": signature,
            "status": "no_tree_through_eight_maker_moves",
        }
    removed = []
    for target in current.copy():
        smaller = tuple(item for item in current if item != target)
        if first_tree(smaller, 8) is not None:
            current = list(smaller)
            removed.append(target)
    final_targets = tuple(sorted(current))
    final = first_tree(final_targets, 8)
    if final is None:
        raise ValueError("minimized family lost its forcing tree")
    if any(
        first_tree(tuple(item for item in final_targets if item != target), 8) is not None
        for target in final_targets
    ):
        raise ValueError("forcing family is not inclusion-minimal")
    depth, tree = final
    nodes = [
        verify_forcing_tree(size, final_targets, depth, tree)
        for size in (24, 36, 48)
    ]
    if len(set(nodes)) != 1:
        raise ValueError("retry forcing tree does not transport unchanged")
    final_signature = canonical_incidence(final_targets)
    abstract = targets_from_atoms(final_signature)
    canonical_tree = first_tree(abstract, 8)
    if canonical_tree is None:
        raise ValueError("canonicalized minimal family lost its forcing tree")
    canonical_depth, canonical_proof = canonical_tree
    canonical_nodes = [
        verify_forcing_tree(size, abstract, canonical_depth, canonical_proof)
        for size in (24, 36, 48)
    ]
    if len(set(canonical_nodes)) != 1:
        raise ValueError("canonical retry tree does not transport unchanged")
    return {
        "original_target_count": original_count,
        "original_signature": signature,
        "status": "proved",
        "removed_targets": len(removed),
        "target_count": len(abstract),
        "union_cells": sum(final_signature),
        "atom_counts": final_signature,
        "abstract_targets": abstract,
        "maker_moves": canonical_depth,
        "forcing_tree": canonical_proof,
        "forcing_tree_nodes": canonical_nodes[0],
        "single_target_deletions_without_eight_move_tree": len(abstract),
    }


def has_embedding(pool: tuple[int, ...], abstract: tuple[int, ...]) -> bool:
    """Return whether one exact incidence copy occurs, stopping at the first."""
    expected_atoms = atom_counts(abstract)
    candidates = {
        index: tuple(mask for mask in pool if mask.bit_count() == abstract[index].bit_count())
        for index in range(len(abstract))
    }
    intersections = {
        (left, right): (abstract[left] & abstract[right]).bit_count()
        for left in range(len(abstract))
        for right in range(left)
    }

    def extend(assigned: dict[int, int]) -> bool:
        if len(assigned) == len(abstract):
            actual = tuple(assigned[index] for index in range(len(abstract)))
            return atom_counts(actual) == expected_atoms
        options = []
        for index in range(len(abstract)):
            if index in assigned:
                continue
            rows = tuple(
                mask
                for mask in candidates[index]
                if mask not in assigned.values()
                and all(
                    (mask & old_mask).bit_count()
                    == intersections[max(index, old_index), min(index, old_index)]
                    for old_index, old_mask in assigned.items()
                )
            )
            options.append((len(rows), index, rows))
        _, index, rows = min(options)
        for mask in rows:
            assigned[index] = mask
            if extend(assigned):
                return True
            del assigned[index]
        return False

    return extend({})


def hit_task(task):
    type_index, abstract, models = task
    hits = [index for index, pool in enumerate(models) if has_embedding(pool, abstract)]
    return type_index, hits


def load_baseline_types():
    bundles = []
    signatures = set()
    for root, audit_path in ((DEPTH7, DEPTH7_AUDIT), (NOVEL, NOVEL_AUDIT)):
        manifest, manifest_sha = read_record(root / "manifest.json")
        audit, audit_sha = read_record(audit_path)
        types_path = root / manifest["types_file"]
        catalog, catalog_sha = read_record(types_path, manifest["types_file_sha256"])
        if (
            audit.get("verified") is not True
            or audit.get("proof_manifest_sha256") != manifest_sha
            or catalog_sha != manifest["types_file_sha256"]
        ):
            raise ValueError("existing forcing-type bundle lacks its matching cold audit")
        bundles.append(
            {
                "manifest": str((root / "manifest.json").relative_to(ROOT)),
                "manifest_sha256": manifest_sha,
                "audit": str(audit_path.relative_to(ROOT)),
                "audit_sha256": audit_sha,
                "catalog": str(types_path.relative_to(ROOT)),
                "catalog_sha256": catalog_sha,
            }
        )
        signatures.update(
            tuple(row["atom_counts"])
            for row in catalog["types"]
            if row["target_count"] == 7
        )
    if len(signatures) != 175:
        raise ValueError("expected 175 existing seven-target types")
    return bundles, signatures


def load_retry_cores():
    parent, parent_sha = read_record(DEPTH6 / "manifest.json")
    parent_audit, parent_audit_sha = read_record(DEPTH6_AUDIT)
    retry_audit, retry_audit_sha = read_record(RETRY_AUDIT)
    if (
        parent.get("status_counts") != {"depth6_sat": 61, "depth6_unsat": 37}
        or parent_audit.get("verified") is not True
        or parent_audit.get("proof_manifest_sha256") != parent_sha
        or retry_audit.get("verified") is not True
        or retry_audit.get("cases") != 161
    ):
        raise ValueError("paired survivor or retry audit identity differs")
    by_geometry = {
        (row["shape_class"], tuple(row["source_lattice"]), row["pair_axis"]): row
        for row in retry_audit["rows"]
    }
    survivors = [
        row
        for row in parent["cases"]
        if row["status"] == "depth6_sat"
        and row["screen_schema"] == "connectplay-paired-tile-defense-screen-v1"
    ]
    if len(survivors) != 43:
        raise ValueError("expected 43 axis-paired depth-six survivors")
    source_rows = []
    cores = []
    all_size_counts = Counter()
    for survivor in survivors:
        axis = int(survivor["pairing"].removeprefix("axis-"))
        key = survivor["shape_class"], tuple(survivor["source_lattice"]), axis
        audit_row = by_geometry[key]
        result_path = RETRY_ROOT / audit_row["name"] / "result.json.gz"
        result, result_sha = read_record(result_path, audit_row["result_sha256"])
        if (
            result.get("schema") != "connectplay-paired-tile-cover-result-v1"
            or result["search"]["status"] != audit_row["status"]
            or result_sha != audit_row["result_sha256"]
        ):
            raise ValueError("retry result does not match its independent audit row")
        source_rows.append(
            {
                "depth6_case": survivor["name"],
                "shape_class": survivor["shape_class"],
                "source_lattice": survivor["source_lattice"],
                "pair_axis": axis,
                "retry_name": audit_row["name"],
                "retry_status": audit_row["status"],
                "result_file": str(result_path.relative_to(ROOT)),
                "result_sha256": result_sha,
                "cores": len(result["search"]["cores"]),
            }
        )
        for core_index, core in enumerate(result["search"]["cores"]):
            target_count = len(core["targets"])
            all_size_counts[target_count] += 1
            if target_count not in (7, 8):
                continue
            cores.append(
                {
                    "targets": core["targets"],
                    "checked_states": core["checked_states"],
                    "attack": core["attack"],
                    "source": {
                        "depth6_case": survivor["name"],
                        "retry_name": audit_row["name"],
                        "result_file": str(result_path.relative_to(ROOT)),
                        "result_sha256": result_sha,
                        "core_index": core_index,
                        "source_targets": core["targets"],
                        "checked_states": core["checked_states"],
                        "attack_sha256": digest_value(core["attack"]),
                    },
                }
            )
    return {
        "depth6_manifest": str((DEPTH6 / "manifest.json").relative_to(ROOT)),
        "depth6_manifest_sha256": parent_sha,
        "depth6_audit": str(DEPTH6_AUDIT.relative_to(ROOT)),
        "depth6_audit_sha256": parent_audit_sha,
        "retry_audit": str(RETRY_AUDIT.relative_to(ROOT)),
        "retry_audit_sha256": retry_audit_sha,
        "axis_survivors": len(survivors),
        "diagonal_survivors_not_in_retry_batch": 18,
        "source_rows": source_rows,
        "all_core_target_count_histogram": dict(sorted(all_size_counts.items())),
    }, cores


def load_current_paired_models():
    manifest, manifest_sha = read_record(DEPTH7 / "manifest.json")
    audit, audit_sha = read_record(DEPTH7_AUDIT)
    if (
        audit.get("verified") is not True
        or audit.get("proof_manifest_sha256") != manifest_sha
        or manifest.get("domain_status_counts", {}).get("paired") != {"depth7_sat": 61}
    ):
        raise ValueError("current paired depth-seven survivor models are not cold audited")
    cases = [row for row in manifest["cases"] if row["domain"] == "paired"]
    if len(cases) != 61 or any(row["status"] != "depth7_sat" for row in cases):
        raise ValueError("expected 61 paired depth-seven models")
    identities = []
    models = []
    for row in cases:
        proof, proof_sha = read_record(DEPTH7 / row["proof_file"], row["proof_file_sha256"])
        if proof_sha != row["proof_file_sha256"] or proof["status"] != "depth7_sat":
            raise ValueError("paired depth-seven model binding differs")
        identities.append(row["name"])
        models.append(tuple(proof["model_targets"]))
    return {
        "manifest": str((DEPTH7 / "manifest.json").relative_to(ROOT)),
        "manifest_sha256": manifest_sha,
        "audit": str(DEPTH7_AUDIT.relative_to(ROOT)),
        "audit_sha256": audit_sha,
        "models": len(models),
        "case_order": identities,
    }, models


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 8:
        parser.error("a new output directory and 1..8 workers are required")
    baseline_bundles, known_seven = load_baseline_types()
    source, cores = load_retry_cores()
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        signatures = list(
            executor.map(canonical_task, (row["targets"] for row in cores), chunksize=1)
        )
    observed = Counter()
    representatives = {}
    for row, signature in zip(cores, signatures, strict=True):
        target_count = len(row["targets"])
        key = target_count, signature
        observed[key] += 1
        ranking = (
            row["checked_states"],
            len(json.dumps(row["attack"], sort_keys=True)),
            row["source"]["result_file"],
            row["source"]["core_index"],
        )
        if key not in representatives or ranking < representatives[key][0]:
            representatives[key] = ranking, row
    tasks = sorted(
        key
        for key in observed
        if key[0] == 8 or (key[0] == 7 and key[1] not in known_seven)
    )
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        minimized = list(executor.map(minimize_tree_task, tasks, chunksize=1))
    outcome_counts = Counter()
    final = {}
    for result in minimized:
        if result["status"] != "proved":
            outcome_counts[result["status"]] += 1
            continue
        final_count = result["target_count"]
        if final_count < 7:
            outcome_counts[f"reduced_to_{final_count}"] += 1
            continue
        signature = tuple(result["atom_counts"])
        if final_count == 7 and signature in known_seven:
            outcome_counts["reduced_to_existing_seven"] += 1
            continue
        key = final_count, signature
        outcome_counts[f"retained_minimal_{final_count}"] += 1
        source_key = result["original_target_count"], tuple(result["original_signature"])
        _, representative = representatives[source_key]
        candidate = (representative["checked_states"], source_key, result, representative)
        if key not in final or candidate[:2] < final[key][:2]:
            final[key] = candidate
    types = []
    by_count = Counter()
    for key in sorted(final):
        _, source_key, result, representative = final[key]
        checked = replay_search_certificate(
            24, representative["targets"], representative["attack"], defender=False
        )
        if checked != representative["checked_states"]:
            raise ValueError("retry representative attack does not replay")
        by_count[result["target_count"]] += 1
        types.append(
            {
                "type_id": (
                    f"paired-retry-minimal-{result['target_count']}-"
                    f"{by_count[result['target_count']]:03d}"
                ),
                **{
                    name: value
                    for name, value in result.items()
                    if name not in {"original_signature", "status"}
                },
                "observed_source_cores": observed[source_key],
                "representative_source": representative["source"],
                "representative_attack_replayed_states": checked,
            }
        )
    models_source, models = load_current_paired_models()
    hit_tasks = [
        (index, tuple(row["abstract_targets"]), models)
        for index, row in enumerate(types)
    ]
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        hits = list(executor.map(hit_task, hit_tasks, chunksize=1))
    cases_hit = set()
    for type_index, case_indices in hits:
        types[type_index]["current_depth7_model_hits"] = len(case_indices)
        types[type_index]["current_depth7_model_hit_indices"] = case_indices
        cases_hit.update(case_indices)
    args.output.mkdir(parents=True)
    catalog_sha = write_record(
        args.output / "forcing-types-paired-retry-minimal.json.gz",
        {
            "schema": "connectplay-paired-retry-minimal-forcing-types-v1",
            "scope": (
                "seven/eight-target retry cores on the 43 axis cases among "
                "61 paired survivors"
            ),
            "bounded_minimality": (
                "every single-target deletion has no forcing tree through eight Maker moves"
            ),
            "verified_board_sizes": [24, 36, 48],
            "baseline_bundles": baseline_bundles,
            "source": source,
            "raw_selected_core_counts": {
                "7": sum(1 for row in cores if len(row["targets"]) == 7),
                "8": sum(1 for row in cores if len(row["targets"]) == 8),
            },
            "raw_distinct_type_counts": {
                str(count): len({signature for kind, signature in observed if kind == count})
                for count in (7, 8)
            },
            "existing_seven_target_types": len(known_seven),
            "types_sent_to_tree_minimization": len(tasks),
            "tree_minimization_outcomes": dict(sorted(outcome_counts.items())),
            "retained_type_counts": dict(sorted(by_count.items())),
            "current_models": models_source,
            "current_models_hit_by_at_least_one_retained_type": len(cases_hit),
            "types": types,
        },
    )
    manifest = {
        "schema": "connectplay-paired-retry-minimal-forcing-manifest-v1",
        "types_file": "forcing-types-paired-retry-minimal.json.gz",
        "types_file_sha256": catalog_sha,
        "retained_types": len(types),
        "retained_type_counts": dict(sorted(by_count.items())),
        "tree_nodes": sum(row["forcing_tree_nodes"] for row in types),
        "representative_attack_states": sum(
            row["representative_attack_replayed_states"] for row in types
        ),
        "current_depth7_models": len(models),
        "current_depth7_models_hit": len(cases_hit),
        "hit_estimate_only": True,
        "current_tool_sha256": digest(Path(__file__)),
        "boundary": (
            "Trees prove universal Maker wins and bounded inclusion-minimality. Model hits are "
            "an estimate; they do not prove a structural case UNSAT. The 18 diagonal survivors "
            "have no source in the axis retry batch."
        ),
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "raw_distinct_types": {
                    str(count): len(
                        {signature for kind, signature in observed if kind == count}
                    )
                    for count in (7, 8)
                },
                "tree_minimization_outcomes": dict(sorted(outcome_counts.items())),
                "retained_type_counts": manifest["retained_type_counts"],
                "current_depth7_models_hit": len(cases_hit),
                "types_file_sha256": catalog_sha,
                "manifest_sha256": manifest_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
