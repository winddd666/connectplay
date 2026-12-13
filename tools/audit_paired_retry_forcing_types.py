"""Cold-audit minimal short Maker types mined from paired retry cores."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path

from connectplay.block_search import replay_search_certificate
from connectplay.immutable_records import read_record, write_record
from tools.audit_paired_structural_forcing import (
    atom_counts,
    canonical_incidence,
    digest_value,
    targets_from_atoms,
    verify_tree,
)

ROOT = Path(__file__).resolve().parents[1]
DEPTH6 = ROOT / "certificates/defense-paired-structural-forcing-depth6-v1/proofs-v2"
DEPTH6_AUDIT = ROOT / (
    "certificates/defense-paired-structural-forcing-depth6-v1/"
    "independent-audit-v1/audit.json"
)
RETRY_AUDIT = ROOT / (
    "certificates/defense-paired-tile-defense-v1/independent-audit-retry-r1"
)
RETRY_ROOT = ROOT / (
    "certificates/defense-paired-tile-defense-v1/deployment-batch-retry-v1/"
    "remote-run-r1/connectplay-paired-tile-defense-retry-v1-20260906-r1"
)
DEPTH7 = ROOT / "certificates/defense-structural-forcing-depth7-v1/proofs-v1"
DEPTH7_AUDIT = ROOT / (
    "certificates/defense-structural-forcing-depth7-v1/independent-audit-v1/audit.json"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cold_has_strategy(
    targets: tuple[int, ...], maximum: int, board_size: int = 24
) -> tuple[bool, int]:
    """Independently decide the bounded game and return cached states visited."""
    targets = tuple(sorted(set(targets)))
    if (
        not targets
        or maximum < 1
        or any(type(target) is not int or target <= 0 or target >> board_size for target in targets)
    ):
        raise ValueError("invalid cold bounded-game instance")
    union = 0
    for target in targets:
        union |= target
    neutral_available = board_size - union.bit_count() >= maximum

    @cache
    def solve(maker: int, breaker: int, left: int) -> bool:
        if any(target & ~maker == 0 for target in targets):
            return True
        if left == 0 or all(target & breaker for target in targets):
            return False
        available = union & ~(maker | breaker)
        while available:
            point = available & -available
            available -= point
            maker_after = maker | point
            if any(target & ~maker_after == 0 for target in targets):
                return True
            responses = []
            free = union & ~(maker_after | breaker)
            while free:
                response = free & -free
                free -= response
                responses.append(response)
            if neutral_available:
                responses.append(0)
            if all(solve(maker_after, breaker | response, left - 1) for response in responses):
                return True
        return False

    verdict = solve(0, 0, maximum)
    return verdict, solve.cache_info().misses


def cold_first_depth(targets: tuple[int, ...], maximum: int = 8) -> tuple[int | None, int]:
    states = 0
    for depth in range(1, maximum + 1):
        verdict, checked = cold_has_strategy(targets, depth)
        states += checked
        if verdict:
            return depth, states
    return None, states


def cold_minimize_task(task: tuple[int, tuple[int, ...]]) -> dict:
    _original_count, signature = task
    current = list(targets_from_atoms(signature))
    initial_depth, states = cold_first_depth(tuple(current))
    if initial_depth is None:
        return {
            "source_key": task,
            "status": "no_tree_through_eight_maker_moves",
            "states": states,
        }
    removed = 0
    for target in current.copy():
        smaller = tuple(item for item in current if item != target)
        depth, checked = cold_first_depth(smaller)
        states += checked
        if depth is not None:
            current = list(smaller)
            removed += 1
    final_signature = canonical_incidence(tuple(sorted(current)))
    abstract = targets_from_atoms(final_signature)
    final_depth, checked = cold_first_depth(abstract)
    states += checked
    if final_depth is None:
        raise ValueError("cold minimized family lost its bounded strategy")
    deletion_depths = []
    for target in abstract:
        depth, checked = cold_first_depth(
            tuple(item for item in abstract if item != target)
        )
        states += checked
        deletion_depths.append(depth)
    if any(depth is not None for depth in deletion_depths):
        raise ValueError("cold minimized family is not bounded inclusion-minimal")
    return {
        "source_key": task,
        "status": "proved",
        "removed_targets": removed,
        "target_count": len(abstract),
        "atom_counts": final_signature,
        "abstract_targets": abstract,
        "maker_moves": final_depth,
        "states": states,
    }


def cold_has_embedding(pool: tuple[int, ...], abstract: tuple[int, ...]) -> bool:
    # The backtracking assigns every labelled abstract target to an actual
    # target.  It therefore already enumerates target permutations; doing a
    # second canonicalization at each complete assignment repeats up to 8!
    # equivalent checks.  The independent atom-count implementation retains
    # the complete higher-order incidence check in one labelled comparison.
    expected = atom_counts(abstract)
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
            return atom_counts(actual) == expected
        choices = []
        for index in range(len(abstract)):
            if index in assigned:
                continue
            viable = tuple(
                mask
                for mask in candidates[index]
                if mask not in assigned.values()
                and all(
                    (mask & old_mask).bit_count()
                    == intersections[max(index, old_index), min(index, old_index)]
                    for old_index, old_mask in assigned.items()
                )
            )
            choices.append((len(viable), index, viable))
        _, index, viable = min(choices)
        for mask in viable:
            assigned[index] = mask
            if extend(assigned):
                return True
            del assigned[index]
        return False

    return extend({})


def cold_hit_task(task):
    index, abstract, models = task
    return index, [
        model_index
        for model_index, pool in enumerate(models)
        if cold_has_embedding(pool, abstract)
    ]


def load_baselines(catalog: dict) -> set[tuple[int, ...]]:
    known = set()
    checked_sources = []
    for source in catalog["baseline_bundles"]:
        _manifest, manifest_sha = read_record(
            ROOT / source["manifest"], source["manifest_sha256"]
        )
        audit, audit_sha = read_record(ROOT / source["audit"], source["audit_sha256"])
        types, types_sha = read_record(
            ROOT / source["catalog"], source["catalog_sha256"]
        )
        if (
            manifest_sha != source["manifest_sha256"]
            or audit_sha != source["audit_sha256"]
            or types_sha != source["catalog_sha256"]
            or audit.get("verified") is not True
            or audit.get("proof_manifest_sha256") != manifest_sha
        ):
            raise ValueError("cold baseline binding differs")
        checked_sources.append(source)
        known.update(
            tuple(row["atom_counts"])
            for row in types["types"]
            if row["target_count"] == 7
        )
    if len(known) != 175 or checked_sources != catalog["baseline_bundles"]:
        raise ValueError("cold seven-target baseline differs")
    return known


def load_cores(catalog: dict) -> tuple[list[dict], dict]:
    source = catalog["source"]
    parent, parent_sha = read_record(
        ROOT / source["depth6_manifest"], source["depth6_manifest_sha256"]
    )
    parent_audit, parent_audit_sha = read_record(
        ROOT / source["depth6_audit"], source["depth6_audit_sha256"]
    )
    retry_audit, retry_audit_sha = read_record(
        ROOT / source["retry_audit"], source["retry_audit_sha256"]
    )
    if (
        parent_sha != source["depth6_manifest_sha256"]
        or parent_audit_sha != source["depth6_audit_sha256"]
        or retry_audit_sha != source["retry_audit_sha256"]
        or parent.get("status_counts") != {"depth6_sat": 61, "depth6_unsat": 37}
        or parent_audit.get("verified") is not True
        or parent_audit.get("proof_manifest_sha256") != parent_sha
        or retry_audit.get("verified") is not True
        or retry_audit.get("cases") != 161
    ):
        raise ValueError("cold paired retry source identity differs")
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
        raise ValueError("cold source lacks the 43 axis survivors")
    cores = []
    source_rows = []
    histogram = Counter()
    for survivor in survivors:
        axis = int(survivor["pairing"].removeprefix("axis-"))
        audit_row = by_geometry[
            survivor["shape_class"], tuple(survivor["source_lattice"]), axis
        ]
        result_path = RETRY_ROOT / audit_row["name"] / "result.json.gz"
        result, result_sha = read_record(result_path, audit_row["result_sha256"])
        if (
            result.get("schema") != "connectplay-paired-tile-cover-result-v1"
            or result_sha != audit_row["result_sha256"]
            or result["search"]["status"] != audit_row["status"]
        ):
            raise ValueError("cold retry result differs from its audit")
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
            histogram[len(core["targets"])] += 1
            if len(core["targets"]) not in (7, 8):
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
    rebuilt = {
        "depth6_manifest": source["depth6_manifest"],
        "depth6_manifest_sha256": parent_sha,
        "depth6_audit": source["depth6_audit"],
        "depth6_audit_sha256": parent_audit_sha,
        "retry_audit": source["retry_audit"],
        "retry_audit_sha256": retry_audit_sha,
        "axis_survivors": len(survivors),
        "diagonal_survivors_not_in_retry_batch": 18,
        "source_rows": source_rows,
        # JSON object keys are strings after the mined catalog is reloaded.
        # Normalize the independently rebuilt Counter before comparing it with
        # the frozen source metadata.
        "all_core_target_count_histogram": {
            str(count): value for count, value in sorted(histogram.items())
        },
    }
    if rebuilt != source:
        raise ValueError("cold reconstructed retry source metadata differs")
    return cores, rebuilt


def load_models(catalog: dict) -> tuple[list[tuple[int, ...]], dict]:
    source = catalog["current_models"]
    manifest, manifest_sha = read_record(
        ROOT / source["manifest"], source["manifest_sha256"]
    )
    audit, audit_sha = read_record(ROOT / source["audit"], source["audit_sha256"])
    if (
        manifest_sha != source["manifest_sha256"]
        or audit_sha != source["audit_sha256"]
        or audit.get("verified") is not True
        or audit.get("proof_manifest_sha256") != manifest_sha
        or manifest.get("domain_status_counts", {}).get("paired") != {"depth7_sat": 61}
    ):
        raise ValueError("cold paired model bundle differs")
    cases = [row for row in manifest["cases"] if row["domain"] == "paired"]
    identities = []
    models = []
    for case in cases:
        proof, proof_sha = read_record(
            DEPTH7 / case["proof_file"], case["proof_file_sha256"]
        )
        if proof_sha != case["proof_file_sha256"] or proof["status"] != "depth7_sat":
            raise ValueError("cold paired model proof differs")
        identities.append(case["name"])
        models.append(tuple(proof["model_targets"]))
    rebuilt = {
        "manifest": source["manifest"],
        "manifest_sha256": manifest_sha,
        "audit": source["audit"],
        "audit_sha256": audit_sha,
        "models": len(models),
        "case_order": identities,
    }
    if len(models) != 61 or rebuilt != source:
        raise ValueError("cold paired model metadata differs")
    return models, rebuilt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error(
            "an existing proof directory, new audit directory, and "
            "1..16 workers are required"
        )
    root = args.proofs.resolve(strict=True)
    manifest, manifest_sha = read_record(root / "manifest.json")
    if (
        manifest.get("schema")
        != "connectplay-paired-retry-minimal-forcing-manifest-v1"
        or manifest.get("hit_estimate_only") is not True
    ):
        raise ValueError("cold paired retry manifest scope differs")
    catalog, catalog_sha = read_record(
        root / manifest["types_file"], manifest["types_file_sha256"]
    )
    if (
        catalog.get("schema")
        != "connectplay-paired-retry-minimal-forcing-types-v1"
        or catalog.get("verified_board_sizes") != [24, 36, 48]
        or catalog.get("source", {}).get("axis_survivors") != 43
        or catalog.get("source", {}).get("diagonal_survivors_not_in_retry_batch") != 18
    ):
        raise ValueError("cold paired retry catalog scope differs")
    known_seven = load_baselines(catalog)
    cores, _source = load_cores(catalog)
    models, _models_source = load_models(catalog)

    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        signatures = list(
            executor.map(
                canonical_incidence,
                (tuple(row["targets"]) for row in cores),
                chunksize=1,
            )
        )
    observed = Counter()
    representatives = {}
    for core, signature in zip(cores, signatures, strict=True):
        key = len(core["targets"]), signature
        observed[key] += 1
        ranking = (
            core["checked_states"],
            len(json.dumps(core["attack"], sort_keys=True)),
            core["source"]["result_file"],
            core["source"]["core_index"],
        )
        if key not in representatives or ranking < representatives[key][0]:
            representatives[key] = ranking, core
    tasks = sorted(
        key
        for key in observed
        if key[0] == 8 or (key[0] == 7 and key[1] not in known_seven)
    )
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        replayed = list(executor.map(cold_minimize_task, tasks, chunksize=1))

    outcomes = Counter()
    final = {}
    cold_states = 0
    for result in replayed:
        cold_states += result["states"]
        if result["status"] != "proved":
            outcomes[result["status"]] += 1
            continue
        count = result["target_count"]
        if count < 7:
            outcomes[f"reduced_to_{count}"] += 1
            continue
        signature = tuple(result["atom_counts"])
        if count == 7 and signature in known_seven:
            outcomes["reduced_to_existing_seven"] += 1
            continue
        outcomes[f"retained_minimal_{count}"] += 1
        final_key = count, signature
        source_key = result["source_key"]
        ranking, representative = representatives[source_key]
        candidate = ranking[0], source_key, result, representative
        if final_key not in final or candidate[:2] < final[final_key][:2]:
            final[final_key] = candidate

    expected_raw = {
        str(count): len({signature for kind, signature in observed if kind == count})
        for count in (7, 8)
    }
    if (
        catalog["raw_selected_core_counts"]
        != {
            "7": sum(len(row["targets"]) == 7 for row in cores),
            "8": sum(len(row["targets"]) == 8 for row in cores),
        }
        or catalog["raw_distinct_type_counts"] != expected_raw
        or catalog["existing_seven_target_types"] != len(known_seven)
        or catalog["types_sent_to_tree_minimization"] != len(tasks)
        or catalog["tree_minimization_outcomes"] != dict(sorted(outcomes.items()))
    ):
        raise ValueError("cold paired retry census differs")

    rows = catalog["types"]
    if len(rows) != len(final) or len({row["type_id"] for row in rows}) != len(rows):
        raise ValueError("cold retained type count differs")
    counters = Counter()
    tree_nodes = attack_states = 0
    for row, final_key in zip(rows, sorted(final), strict=True):
        count, signature = final_key
        _, source_key, replay, representative = final[final_key]
        counters[count] += 1
        abstract = targets_from_atoms(signature)
        source = row["representative_source"]
        if (
            row["type_id"] != f"paired-retry-minimal-{count}-{counters[count]:03d}"
            or row["original_target_count"] != source_key[0]
            or row["removed_targets"] != replay["removed_targets"]
            or row["target_count"] != count
            or row["union_cells"] != sum(signature)
            or tuple(row["atom_counts"]) != signature
            or tuple(row["abstract_targets"]) != abstract
            or row["maker_moves"] != replay["maker_moves"]
            or row["single_target_deletions_without_eight_move_tree"] != count
            or row["observed_source_cores"] != observed[source_key]
            or source != representative["source"]
            or canonical_incidence(tuple(source["source_targets"])) != source_key[1]
        ):
            raise ValueError("cold retained type or deterministic reduction differs")
        nodes = [
            verify_tree(size, abstract, row["maker_moves"], row["forcing_tree"])
            for size in (24, 36, 48)
        ]
        if len(set(nodes)) != 1 or nodes[0] != row["forcing_tree_nodes"]:
            raise ValueError("cold forcing-tree replay differs")
        tree_nodes += nodes[0]
        if (
            representative["checked_states"] != source["checked_states"]
            or digest_value(representative["attack"]) != source["attack_sha256"]
        ):
            raise ValueError("cold representative source attack binding differs")
        checked = replay_search_certificate(
            24, representative["targets"], representative["attack"], defender=False
        )
        if (
            checked != representative["checked_states"]
            or checked != row["representative_attack_replayed_states"]
        ):
            raise ValueError("cold representative attack replay differs")
        attack_states += checked

    hit_tasks = [
        (index, tuple(row["abstract_targets"]), models)
        for index, row in enumerate(rows)
    ]
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        hits = list(executor.map(cold_hit_task, hit_tasks, chunksize=1))
    cases_hit = set()
    for index, case_indices in hits:
        if (
            rows[index]["current_depth7_model_hits"] != len(case_indices)
            or rows[index]["current_depth7_model_hit_indices"] != case_indices
        ):
            raise ValueError("cold current-model hit estimate differs")
        cases_hit.update(case_indices)

    counts = dict(sorted(counters.items()))
    if (
        catalog["retained_type_counts"] != counts
        or catalog["current_models_hit_by_at_least_one_retained_type"] != len(cases_hit)
        or manifest["retained_types"] != len(rows)
        or manifest["retained_type_counts"] != counts
        or manifest["tree_nodes"] != tree_nodes
        or manifest["representative_attack_states"] != attack_states
        or manifest["current_depth7_models"] != len(models)
        or manifest["current_depth7_models_hit"] != len(cases_hit)
    ):
        raise ValueError("cold paired retry manifest totals differ")
    args.output.mkdir(parents=True)
    audit = {
        "schema": "connectplay-paired-retry-minimal-forcing-audit-v1",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        "types_file_sha256": catalog_sha,
        "raw_selected_cores": len(cores),
        "types_sent_to_tree_minimization": len(tasks),
        "tree_minimization_outcomes": dict(sorted(outcomes.items())),
        "retained_types": len(rows),
        "retained_type_counts": counts,
        "tree_nodes_on_each_board_size": tree_nodes,
        "representative_attack_states": attack_states,
        "current_depth7_models": len(models),
        "current_depth7_models_hit": len(cases_hit),
        "cold_bounded_game_states": cold_states,
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": (
            "The cold audit independently reconstructs all selected retry-core incidence "
            "types and their deterministic reductions, decides each bounded Maker game and "
            "single-target deletion, replays stored trees on 24/36/48 cells and source "
            "attacks, and recomputes current-model hits. Model hits remain estimates rather "
            "than structural UNSAT proofs; the 18 diagonal survivors have no retry source."
        ),
    }
    audit_sha = write_record(args.output / "audit.json", audit)
    print(json.dumps({"verified": True, "audit_sha256": audit_sha, **audit}), flush=True)


if __name__ == "__main__":
    main()
