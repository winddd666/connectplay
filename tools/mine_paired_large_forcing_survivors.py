"""Mine 9/10-target retry types that hit the 16 paired survivor models.

The run is split into immutable per-candidate screen and minimization records so
an external time envelope can stop it without discarding completed work.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import permutations, product
from pathlib import Path
from time import time_ns

from connectplay.immutable_records import read_record
from connectplay.short_forcing import (
    atom_counts,
    find_forcing_tree,
    targets_from_atoms,
    verify_forcing_tree,
)

EXPECTED_RETRY_MANIFEST_SHA256 = (
    "935710b3eb810ec4a4beca6c9aed6fedb21af17e242793783eaf3104560b3b63"
)
EXPECTED_RETRY_CATALOG_SHA256 = (
    "7e7f931b7d8235e1f0628a76fecf5988aa8e41499ecb5e09a7592e3f9b23f350"
)
EXPECTED_SURVIVORS_SHA256 = (
    "4bdac43940b83120ddf8ad77d21acd688a667eba58500ea37ba01b48f849a5df"
)
EXPECTED_RAW_COUNTS = {9: 338, 10: 412}
_SCREEN_MODELS: tuple[tuple[int, ...], ...] = ()


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def value_digest(value: object) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def write_new_durable(path: Path, value: object) -> str:
    """Publish a new record with a hard link; partial files are never reused."""
    raw = (json.dumps(value, indent=2) + "\n").encode()
    if path.suffix == ".gz":
        raw = gzip.compress(raw, mtime=0)
    temporary = path.with_name(f"{path.name}.partial-{os.getpid()}-{time_ns()}")
    with temporary.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.link(temporary, path)
    return hashlib.sha256(raw).hexdigest()


def refined_incidence_key(targets: tuple[int, ...]) -> tuple[int, ...]:
    """Canonical incidence key using invariant refinement before permutation."""
    targets = tuple(targets)
    if not targets or len(targets) != len(set(targets)):
        raise ValueError("targets must be a nonempty distinct family")
    count = len(targets)
    intersections = [
        [(targets[left] & targets[right]).bit_count() for right in range(count)]
        for left in range(count)
    ]
    sizes = [mask.bit_count() for mask in targets]
    size_rank = {value: index for index, value in enumerate(sorted(set(sizes)))}
    colors = [size_rank[value] for value in sizes]
    while True:
        signatures = []
        for left in range(count):
            neighborhood = Counter(
                (colors[right], intersections[left][right])
                for right in range(count)
                if right != left
            )
            signatures.append((colors[left], tuple(sorted(neighborhood.items()))))
        ranks = {
            signature: index
            for index, signature in enumerate(sorted(set(signatures)))
        }
        new_colors = [ranks[signature] for signature in signatures]
        if new_colors == colors:
            break
        colors = new_colors
    groups = defaultdict(list)
    for index, color in enumerate(colors):
        groups[color].append(index)
    ordered_groups = [tuple(groups[color]) for color in sorted(groups)]
    best = None
    for blocks in product(*(permutations(group) for group in ordered_groups)):
        order = tuple(index for block in blocks for index in block)
        signature = atom_counts(tuple(targets[index] for index in order))
        if best is None or signature < best:
            best = signature
    if best is None:
        raise AssertionError("canonicalization produced no ordering")
    return best


def has_embedding(pool: tuple[int, ...], abstract: tuple[int, ...]) -> bool:
    """Return whether one exact incidence copy occurs, stopping at the first."""
    expected_atoms = atom_counts(abstract)
    candidates = {
        index: tuple(
            mask for mask in pool if mask.bit_count() == abstract[index].bit_count()
        )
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


def initialize_screen(models: tuple[tuple[int, ...], ...]) -> None:
    global _SCREEN_MODELS
    _SCREEN_MODELS = models


def screen_candidate(candidate: dict) -> dict:
    targets = tuple(candidate["targets"])
    hits = [
        index
        for index, model in enumerate(_SCREEN_MODELS)
        if has_embedding(model, targets)
    ]
    return {
        "schema": "connectplay-paired-large-candidate-screen-v1",
        "task_index": candidate["task_index"],
        "candidate_sha256": candidate["candidate_sha256"],
        "target_count": len(targets),
        "survivor_hit_indices": hits,
        "survivor_hits": len(hits),
        "refined_incidence_key": list(refined_incidence_key(targets)),
    }


def first_tree(targets: tuple[int, ...], maximum: int):
    for depth in range(1, maximum + 1):
        tree = find_forcing_tree(24, targets, depth)
        if tree is not None:
            return depth, tree
    return None


def minimize_candidate(task: dict) -> dict:
    original = tuple(task["targets"])
    initial = first_tree(original, task["maximum_maker_moves"])
    base = {
        "schema": "connectplay-paired-large-candidate-minimization-v1",
        "candidate_sha256": task["candidate_sha256"],
        "raw_key_sha256": task["raw_key_sha256"],
        "original_target_count": len(original),
        "original_survivor_hit_indices": task["survivor_hit_indices"],
        "maximum_maker_moves": task["maximum_maker_moves"],
    }
    if initial is None:
        return {**base, "status": "no_tree_within_bound"}
    current = list(original)
    removed = []
    for target in original:
        smaller = tuple(item for item in current if item != target)
        if first_tree(smaller, task["maximum_maker_moves"]) is not None:
            current = list(smaller)
            removed.append(target)
    final_targets = tuple(sorted(current))
    if any(
        first_tree(
            tuple(item for item in final_targets if item != target),
            task["maximum_maker_moves"],
        )
        is not None
        for target in final_targets
    ):
        raise ValueError("greedy result is not single-target inclusion minimal")
    key = refined_incidence_key(final_targets)
    abstract = targets_from_atoms(key)
    canonical = first_tree(abstract, task["maximum_maker_moves"])
    if canonical is None:
        raise ValueError("canonical minimal family lost its forcing tree")
    depth, tree = canonical
    try:
        nodes = [
            verify_forcing_tree(size, abstract, depth, tree)
            for size in (24, 36, 48)
        ]
    except ValueError as error:
        return {
            **base,
            "status": "tree_does_not_transport",
            "error": str(error),
            "removed_targets": len(removed),
            "target_count": len(abstract),
        }
    if len(set(nodes)) != 1:
        raise ValueError("transported forcing-tree node counts differ")
    hits = [
        index
        for index, model in enumerate(_SCREEN_MODELS)
        if has_embedding(model, abstract)
    ]
    if not set(task["survivor_hit_indices"]) <= set(hits):
        raise ValueError("minimization lost an original model hit")
    return {
        **base,
        "status": "proved",
        "removed_targets": len(removed),
        "target_count": len(abstract),
        "union_cells": sum(key),
        "atom_counts": list(key),
        "abstract_targets": list(abstract),
        "maker_moves": depth,
        "forcing_tree": tree,
        "forcing_tree_nodes": nodes[0],
        "single_target_deletions_without_bounded_tree": len(abstract),
        "survivor_hit_indices": hits,
        "survivor_hits": len(hits),
    }


def load_inputs(snapshot: Path, survivors_path: Path, survivor_sha: str):
    remote_layout = snapshot / "artifacts-r3/proofs-v1"
    local_layout = snapshot / (
        "certificates/defense-paired-safe-transport-v1/"
        "remote-mining-r3/artifacts-r3/proofs-v1"
    )
    if remote_layout.is_dir():
        proofs = remote_layout
    elif local_layout.is_dir():
        proofs = local_layout
    else:
        raise ValueError("snapshot has neither the remote nor local proof layout")
    manifest_path = proofs / "manifest.json"
    manifest, manifest_sha = read_record(
        manifest_path, EXPECTED_RETRY_MANIFEST_SHA256
    )
    catalog_path = proofs / manifest["types_file"]
    catalog, catalog_sha = read_record(
        catalog_path, EXPECTED_RETRY_CATALOG_SHA256
    )
    survivors, survivors_sha = read_record(survivors_path, survivor_sha)
    retry_audit_path = snapshot / catalog["source"]["retry_audit"]
    retry_audit, retry_audit_sha = read_record(
        retry_audit_path, catalog["source"]["retry_audit_sha256"]
    )
    if (
        manifest_sha != EXPECTED_RETRY_MANIFEST_SHA256
        or manifest.get("retained_types") != 404
        or catalog_sha != EXPECTED_RETRY_CATALOG_SHA256
        or catalog.get("schema")
        != "connectplay-paired-retry-minimal-forcing-types-v1"
        or len(catalog.get("types", [])) != 404
        or survivors_sha != EXPECTED_SURVIVORS_SHA256
        or survivors.get("schema")
        != "connectplay-paired-combined-survivor-models-v1"
        or survivors.get("case_count") != 16
        or retry_audit_sha != catalog["source"]["retry_audit_sha256"]
        or retry_audit.get("schema")
        != "connectplay-paired-tile-cover-retry-audit-v1"
        or retry_audit.get("verified") is not True
        or retry_audit.get("cases") != 161
    ):
        raise ValueError("retry catalog or survivor-model input differs")
    models = tuple(tuple(row["model_targets"]) for row in survivors["cases"])
    candidates = []
    observed = Counter()
    for source_row in catalog["source"]["source_rows"]:
        result_path = snapshot / source_row["result_file"]
        result, result_sha = read_record(result_path, source_row["result_sha256"])
        if (
            result_sha != source_row["result_sha256"]
            or result.get("schema") != "connectplay-paired-tile-cover-result-v1"
            or result["search"]["status"] != source_row["retry_status"]
        ):
            raise ValueError(f"retry source {result_path} differs")
        for core_index, core in enumerate(result["search"]["cores"]):
            target_count = len(core["targets"])
            if target_count not in EXPECTED_RAW_COUNTS:
                continue
            observed[target_count] += 1
            identity = {
                "result_file": source_row["result_file"],
                "result_sha256": result_sha,
                "core_index": core_index,
                "targets": core["targets"],
                "checked_states": core["checked_states"],
                "attack_sha256": value_digest(core["attack"]),
            }
            candidates.append(
                {
                    "task_index": len(candidates),
                    "candidate_sha256": value_digest(identity),
                    "attack_json_bytes": len(
                        json.dumps(core["attack"], sort_keys=True)
                    ),
                    **identity,
                }
            )
    if dict(observed) != EXPECTED_RAW_COUNTS or len(candidates) != 750:
        raise ValueError(f"raw 9/10-target core census differs: {observed}")
    return (
        manifest_sha,
        catalog,
        catalog_sha,
        retry_audit_sha,
        survivors,
        survivors_sha,
        models,
        candidates,
    )


def load_known_keys(snapshot: Path, catalog: dict) -> set[tuple[int, ...]]:
    keys = {
        refined_incidence_key(tuple(row["abstract_targets"]))
        for row in catalog["types"]
    }
    for bundle in catalog["baseline_bundles"]:
        known, known_sha = read_record(
            snapshot / bundle["catalog"], bundle["catalog_sha256"]
        )
        if known_sha != bundle["catalog_sha256"]:
            raise ValueError("baseline type catalog hash differs")
        keys.update(
            refined_incidence_key(tuple(row["abstract_targets"]))
            for row in known["types"]
        )
    return keys


def existing_screen(path: Path, candidate: dict) -> dict:
    row, _ = read_record(path)
    if (
        row.get("schema") != "connectplay-paired-large-candidate-screen-v1"
        or row.get("task_index") != candidate["task_index"]
        or row.get("candidate_sha256") != candidate["candidate_sha256"]
    ):
        raise ValueError(f"screen checkpoint {path} differs")
    return row


def existing_minimization(path: Path, task: dict) -> dict:
    row, _ = read_record(path)
    if (
        row.get("schema")
        != "connectplay-paired-large-candidate-minimization-v1"
        or row.get("candidate_sha256") != task["candidate_sha256"]
        or row.get("raw_key_sha256") != task["raw_key_sha256"]
    ):
        raise ValueError(f"minimization checkpoint {path} differs")
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("survivors", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--survivors-sha256", default=EXPECTED_SURVIVORS_SHA256
    )
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--maximum-maker-moves", type=int, default=8)
    args = parser.parse_args()
    if not 1 <= args.workers <= 12 or not 1 <= args.maximum_maker_moves <= 10:
        parser.error("workers must be 1..12 and move bound must be 1..10")
    snapshot = args.snapshot.resolve(strict=True)
    survivors_path = args.survivors.resolve(strict=True)
    output = args.output.resolve()
    output.mkdir(exist_ok=True)
    screens = output / "screens"
    minimized = output / "minimized"
    screens.mkdir(exist_ok=True)
    minimized.mkdir(exist_ok=True)

    (
        manifest_sha,
        catalog,
        catalog_sha,
        retry_audit_sha,
        _survivors,
        survivors_sha,
        models,
        candidates,
    ) = load_inputs(snapshot, survivors_path, args.survivors_sha256)
    run_identity = {
        "schema": "connectplay-paired-large-forcing-run-v1",
        "retry_manifest_sha256": manifest_sha,
        "retry_catalog_sha256": catalog_sha,
        "retry_source_audit_sha256": retry_audit_sha,
        "survivors_sha256": survivors_sha,
        "candidate_counts": {"9": 338, "10": 412},
        "maximum_maker_moves": args.maximum_maker_moves,
        "current_tool_sha256": digest(Path(__file__)),
    }
    run_path = output / "run.json"
    if run_path.exists():
        old, run_sha = read_record(run_path)
        if old != run_identity:
            raise ValueError("run identity differs")
    else:
        run_sha = write_new_durable(run_path, run_identity)

    screen_rows = {}
    pending = []
    for candidate in candidates:
        path = screens / f"screen-{candidate['task_index']:03d}.json.gz"
        if path.exists():
            screen_rows[candidate["task_index"]] = existing_screen(path, candidate)
        else:
            pending.append((candidate, path))
    if pending:
        with ProcessPoolExecutor(
            max_workers=args.workers,
            initializer=initialize_screen,
            initargs=(models,),
        ) as executor:
            futures = {
                executor.submit(screen_candidate, candidate): (candidate, path)
                for candidate, path in pending
            }
            for future in as_completed(futures):
                candidate, path = futures[future]
                row = future.result()
                row_sha = write_new_durable(path, row)
                screen_rows[candidate["task_index"]] = row
                print(
                    json.dumps(
                        {
                            "phase": "screen",
                            "completed": len(screen_rows),
                            "total": len(candidates),
                            "last_index": candidate["task_index"],
                            "last_hits": row["survivor_hits"],
                            "record_sha256": row_sha,
                        }
                    ),
                    flush=True,
                )
    if len(screen_rows) != len(candidates):
        raise ValueError("candidate screen is incomplete")

    by_key = defaultdict(list)
    for candidate in candidates:
        row = screen_rows[candidate["task_index"]]
        by_key[tuple(row["refined_incidence_key"])].append(candidate)
    tasks = []
    keys = sorted(
        by_key,
        key=lambda key: (
            not any(
                screen_rows[candidate["task_index"]]["survivor_hits"]
                for candidate in by_key[key]
            ),
            key,
        ),
    )
    for key in keys:
        representative = min(
            by_key[key],
            key=lambda row: (
                row["checked_states"],
                row["attack_json_bytes"],
                row["result_file"],
                row["core_index"],
            ),
        )
        hit_union = sorted(
            {
                hit
                for candidate in by_key[key]
                for hit in screen_rows[candidate["task_index"]][
                    "survivor_hit_indices"
                ]
            }
        )
        tasks.append(
            {
                **representative,
                "raw_key_sha256": value_digest(list(key)),
                "raw_observations": len(by_key[key]),
                "survivor_hit_indices": hit_union,
                "maximum_maker_moves": args.maximum_maker_moves,
            }
        )

    minimized_rows = {}
    pending = []
    for index, task in enumerate(tasks):
        path = minimized / f"minimize-{index:03d}.json.gz"
        if path.exists():
            minimized_rows[index] = existing_minimization(path, task)
        else:
            pending.append((index, task, path))
    if pending:
        with ProcessPoolExecutor(
            max_workers=args.workers,
            initializer=initialize_screen,
            initargs=(models,),
        ) as executor:
            futures = {
                executor.submit(minimize_candidate, task): (index, task, path)
                for index, task, path in pending
            }
            for future in as_completed(futures):
                index, task, path = futures[future]
                row = future.result()
                row_sha = write_new_durable(path, row)
                minimized_rows[index] = row
                print(
                    json.dumps(
                        {
                            "phase": "minimize",
                            "completed": len(minimized_rows),
                            "total": len(tasks),
                            "last_index": index,
                            "last_status": row["status"],
                            "record_sha256": row_sha,
                        }
                    ),
                    flush=True,
                )
    if len(minimized_rows) != len(tasks):
        raise ValueError("candidate minimization is incomplete")

    known_keys = load_known_keys(snapshot, catalog)
    final = {}
    outcomes = Counter()
    for index, task in enumerate(tasks):
        row = minimized_rows[index]
        if row["status"] != "proved":
            outcomes[row["status"]] += 1
            continue
        key = tuple(row["atom_counts"])
        if key in known_keys:
            outcomes["proved_existing_type"] += 1
            continue
        if not row["survivor_hits"]:
            outcomes["proved_without_survivor_hit"] += 1
            continue
        outcomes["proved_novel_survivor_hit"] += 1
        rank = (
            task["checked_states"],
            task["attack_json_bytes"],
            task["result_file"],
            task["core_index"],
        )
        if key not in final or rank < final[key][0]:
            final[key] = (rank, index, task, row)

    type_counts = Counter()
    types = []
    for key in sorted(final):
        _, index, task, row = final[key]
        source_result, source_sha = read_record(
            snapshot / task["result_file"], task["result_sha256"]
        )
        core = source_result["search"]["cores"][task["core_index"]]
        if (
            source_sha != task["result_sha256"]
            or value_digest(core["attack"]) != task["attack_sha256"]
            or core["targets"] != task["targets"]
            or core["checked_states"] != task["checked_states"]
        ):
            raise ValueError("representative exact LocalGame source binding differs")
        type_counts[row["target_count"]] += 1
        types.append(
            {
                "type_id": (
                    f"paired-large-minimal-{row['target_count']}-"
                    f"{type_counts[row['target_count']]:03d}"
                ),
                **{
                    name: value
                    for name, value in row.items()
                    if name
                    not in {
                        "schema",
                        "candidate_sha256",
                        "raw_key_sha256",
                        "status",
                        "maximum_maker_moves",
                    }
                },
                "raw_type_observations": task["raw_observations"],
                "representative_source": {
                    "result_file": task["result_file"],
                    "result_sha256": task["result_sha256"],
                    "core_index": task["core_index"],
                    "source_targets": task["targets"],
                    "checked_states": task["checked_states"],
                    "attack_sha256": task["attack_sha256"],
                },
                "representative_source_binding_checked": True,
                "minimization_record": f"minimized/minimize-{index:03d}.json.gz",
            }
        )

    catalog_payload = {
        "schema": "connectplay-paired-large-survivor-forcing-types-v1",
        "scope": (
            "all distinct 9/10-target retry cores greedily minimized, then "
            "screened against 16 combined survivors"
        ),
        "run_sha256": run_sha,
        "retry_manifest_sha256": manifest_sha,
        "retry_catalog_sha256": catalog_sha,
        "retry_source_audit_sha256": retry_audit_sha,
        "survivor_models_sha256": survivors_sha,
        "raw_candidate_counts": {"9": 338, "10": 412},
        "raw_candidates_hitting_survivors": sum(
            row["survivor_hits"] > 0 for row in screen_rows.values()
        ),
        "distinct_raw_types": len(tasks),
        "distinct_hitting_raw_types": sum(
            any(
                screen_rows[candidate["task_index"]]["survivor_hits"]
                for candidate in rows
            )
            for rows in by_key.values()
        ),
        "minimization_outcomes": dict(sorted(outcomes.items())),
        "retained_type_counts": dict(sorted(type_counts.items())),
        "retained_types": len(types),
        "survivors_hit": sorted(
            {index for row in types for index in row["survivor_hit_indices"]}
        ),
        "tree_nodes": sum(row["forcing_tree_nodes"] for row in types),
        "types": types,
        "boundary": (
            "The types are mined from exact LocalGame attack cores in an independently "
            "audited source batch. One deterministic greedy deletion order is used per "
            "distinct raw type, so alternative incomparable minimal subfamilies are "
            "outside this exploratory catalog. The catalog still requires a separate "
            "full cold source, attack, minimality, tree and hit audit before certified use."
        ),
    }
    catalog_path = output / "forcing-types-paired-large-survivors.json.gz"
    if catalog_path.exists():
        old, catalog_output_sha = read_record(catalog_path)
        if old != catalog_payload:
            raise ValueError("persisted final type catalog differs")
    else:
        catalog_output_sha = write_new_durable(catalog_path, catalog_payload)
    manifest_payload = {
        "schema": "connectplay-paired-large-survivor-forcing-manifest-v1",
        "types_file": catalog_path.name,
        "types_file_sha256": catalog_output_sha,
        "retained_types": len(types),
        "retained_type_counts": dict(sorted(type_counts.items())),
        "survivor_models": 16,
        "survivors_hit": len(catalog_payload["survivors_hit"]),
        "current_tool_sha256": digest(Path(__file__)),
        "boundary": catalog_payload["boundary"],
    }
    manifest_path = output / "manifest.json"
    if manifest_path.exists():
        old, manifest_output_sha = read_record(manifest_path)
        if old != manifest_payload:
            raise ValueError("persisted final manifest differs")
    else:
        manifest_output_sha = write_new_durable(manifest_path, manifest_payload)
    print(
        json.dumps(
            {
                "manifest_sha256": manifest_output_sha,
                "catalog_sha256": catalog_output_sha,
                "retained_types": len(types),
                "survivors_hit": len(catalog_payload["survivors_hit"]),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
