"""Independently audit completed paired 9/10-target checkpoints, incrementally.

Never imports the miner. Each bounded-game decision and each completed item is
immutable, hash-bound, and reusable after interruption. A partial snapshot is
explicitly not a completed 739-class census.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from functools import partial
from itertools import permutations, product
from pathlib import Path

from connectplay.block_search import replay_search_certificate
from connectplay.immutable_records import read_record, write_record
from tools.audit_paired_retry_forcing_types import (
    atom_counts,
    cold_first_depth,
    cold_has_embedding,
    cold_has_strategy,
    digest_value,
    targets_from_atoms,
    verify_tree,
)
from tools.audit_paired_retry_forcing_types_checkpointed import (
    load_catalog_metadata,
    stream_digest,
)

ROOT = Path(__file__).resolve().parents[1]
PROOFS = ROOT / (
    "certificates/defense-paired-safe-transport-v1/remote-mining-r3/artifacts-r3/proofs-v1"
)
SURVIVORS = ROOT / (
    "certificates/defense-paired-safe-transport-v1/"
    "large-type-followup-v1/combined-survivor-models-v1.json"
)


def canonical(targets):
    """Independent color-refined canonical incidence, with exact final atoms."""
    labels = tuple(mask.bit_count() for mask in targets)
    while True:
        signatures = []
        for i in range(len(targets)):
            pairs = [
                (labels[j], (targets[i] & targets[j]).bit_count())
                for j in range(len(targets))
                if j != i
            ]
            histogram = tuple((pair, pairs.count(pair)) for pair in sorted(set(pairs)))
            signatures.append((labels[i], histogram))
        distinct = sorted(set(signatures))
        updated = tuple(distinct.index(signature) for signature in signatures)
        # Refinement stabilizes when it stops splitting color classes.
        if len(set(updated)) == len(set(labels)):
            labels = updated
            break
        labels = updated
    groups = [
        tuple(i for i, label in enumerate(labels) if label == color)
        for color in sorted(set(labels))
    ]
    return min(
        atom_counts(tuple(targets[i] for group in ordering for i in group))
        for ordering in product(*(permutations(group) for group in groups))
    )


def saved(path, identity, compute):
    if path.exists():
        row, sha = read_record(path)
        if row["identity"] != identity:
            raise ValueError(f"checkpoint identity differs: {path}")
        return row["result"], sha
    result = compute()
    sha = write_record(path, {"identity": identity, "result": result})
    print(json.dumps({"checkpoint": str(path), "sha256": sha}), flush=True)
    return result, sha


def load_source(run):
    manifest, manifest_sha = read_record(PROOFS / "manifest.json", run["retry_manifest_sha256"])
    catalog_path = PROOFS / manifest["types_file"]
    if stream_digest(catalog_path) != run["retry_catalog_sha256"]:
        raise ValueError("source catalog digest mismatch")
    catalog = load_catalog_metadata(catalog_path)
    audit, _ = read_record(
        ROOT / catalog["source"]["retry_audit"], run["retry_source_audit_sha256"]
    )
    if not audit["verified"] or audit["cases"] != 161:
        raise ValueError("source audit scope mismatch")
    survivors, _ = read_record(SURVIVORS, run["survivors_sha256"])
    # Re-bind exported models to their independently audited SAT proofs.
    survivor_audit, _ = read_record(
        ROOT / survivors["independent_audit"], survivors["independent_audit_sha256"]
    )
    if not survivor_audit["verified"]:
        raise ValueError("survivor audit failed")
    audited = {
        row["proof_sha256"] for row in survivor_audit["rows"] if row["status"] == "incremental_sat"
    }
    models = []
    for row in survivors["cases"]:
        proof, sha = read_record(ROOT / row["proof"], row["proof_sha256"])
        if sha not in audited or proof["model_targets"] != row["model_targets"]:
            raise ValueError("survivor model binding differs")
        models.append(tuple(row["model_targets"]))
    candidates = []
    for source in catalog["source"]["source_rows"]:
        result, sha = read_record(ROOT / source["result_file"], source["result_sha256"])
        if result["search"]["status"] != source["retry_status"]:
            raise ValueError("source status differs")
        for index, core in enumerate(result["search"]["cores"]):
            if len(core["targets"]) not in (9, 10):
                continue
            identity = {
                "result_file": source["result_file"],
                "result_sha256": sha,
                "core_index": index,
                "targets": core["targets"],
                "checked_states": core["checked_states"],
                "attack_sha256": digest_value(core["attack"]),
            }
            candidates.append(
                {
                    **identity,
                    "task_index": len(candidates),
                    "candidate_sha256": digest_value(identity),
                    "attack_json_bytes": len(json.dumps(core["attack"], sort_keys=True)),
                }
            )
    if Counter(len(row["targets"]) for row in candidates) != {9: 338, 10: 412}:
        raise ValueError("source census differs")
    return candidates, tuple(models), manifest_sha


def audit_item(task, row, models, directory, binding):
    directory.mkdir(exist_ok=True)
    original = tuple(task["targets"])
    maximum = row["maximum_maker_moves"]
    if maximum != 8:
        raise ValueError("unexpected bound")
    source, _ = read_record(ROOT / task["result_file"], task["result_sha256"])
    core = source["search"]["cores"][task["core_index"]]

    def replay():
        states = replay_search_certificate(24, original, core["attack"], defender=False)
        if states != core["checked_states"]:
            raise ValueError("original attack state count differs")
        return {"checked_states": states}

    saved(directory / "source-attack.json", binding, replay)

    def decision(name, family, first=False):
        identity = {**binding, "targets": list(family), "maximum": maximum, "first_depth": first}

        def compute():
            if not family:
                return {"depth": None, "winning": False, "states": 0}
            if first:
                depth, states = cold_first_depth(tuple(family), maximum)
                return {"depth": depth, "winning": depth is not None, "states": states}
            verdict, states = cold_has_strategy(tuple(family), maximum)
            return {"winning": verdict, "states": states}

        result, _ = saved(directory / f"{name}.json", identity, compute)
        return result

    initial = decision("initial", original)
    if not initial["winning"]:
        if row["status"] != "no_tree_within_bound":
            raise ValueError("initial bounded strategy differs")
        return {"status": row["status"]}
    current = list(original)
    removed = []
    for index, target in enumerate(original):
        smaller = tuple(value for value in current if value != target)
        if decision(f"greedy-{index:02d}", smaller)["winning"]:
            current = list(smaller)
            removed.append(target)
    key = canonical(tuple(current))
    abstract = tuple(targets_from_atoms(key))
    if row["status"] != "proved":
        return {"status": "needs_manual_transport_review", "record_status": row["status"]}
    if (
        key != tuple(row["atom_counts"])
        or abstract != tuple(row["abstract_targets"])
        or len(removed) != row["removed_targets"]
        or len(abstract) != row["target_count"]
        or sum(key) != row["union_cells"]
    ):
        raise ValueError("greedy terminal family differs")

    def tree_hits():
        nodes = [
            verify_tree(size, abstract, row["maker_moves"], row["forcing_tree"])
            for size in (24, 36, 48)
        ]
        hits = [i for i, pool in enumerate(models) if cold_has_embedding(pool, abstract)]
        if (
            nodes != [row["forcing_tree_nodes"]] * 3
            or hits != row["survivor_hit_indices"]
            or len(hits) != row["survivor_hits"]
        ):
            raise ValueError("terminal tree or survivor hits differ")
        return {"tree_nodes": nodes, "survivor_hits": hits}

    checked, _ = saved(directory / "tree-hits.json", binding, tree_hits)
    if decision("final-depth", abstract, True)["depth"] != row["maker_moves"]:
        raise ValueError("first forcing depth differs")
    for index, target in enumerate(abstract):
        if decision(f"minimal-{index:02d}", tuple(value for value in abstract if value != target))[
            "winning"
        ]:
            raise ValueError("terminal family is not bounded inclusion minimal")
    return {
        "status": "proved",
        "removed_target_masks": removed,
        "target_count": len(abstract),
        "bounded_minimality": maximum,
        **checked,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--screens-only", action="store_true")
    parser.add_argument("--indices", type=int, nargs="*")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    run, run_sha = read_record(args.snapshot / "run.json")
    auditor_sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    base = {
        "run_sha256": run_sha,
        "auditor_sha256": auditor_sha,
        "cold_game_sha256": stream_digest(ROOT / "tools/audit_paired_retry_forcing_types.py"),
        "cold_tree_sha256": stream_digest(ROOT / "tools/audit_paired_structural_forcing.py"),
    }
    candidates, models, _ = load_source(run)

    def screen_all():
        groups = defaultdict(list)
        records = []
        for candidate in candidates:
            path = args.snapshot / "screens" / f"screen-{candidate['task_index']:03d}.json.gz"
            screen, sha = read_record(path)
            targets = tuple(candidate["targets"])
            key = canonical(targets)
            hits = [i for i, model in enumerate(models) if cold_has_embedding(model, targets)]
            if (
                screen["candidate_sha256"] != candidate["candidate_sha256"]
                or screen["task_index"] != candidate["task_index"]
                or tuple(screen["refined_incidence_key"]) != key
                or screen["survivor_hit_indices"] != hits
                or screen["survivor_hits"] != len(hits)
                or screen["target_count"] != len(targets)
            ):
                raise ValueError(f"cold screen differs at {candidate['task_index']}")
            groups[key].append((candidate, hits))
            records.append({"index": candidate["task_index"], "sha256": sha})
        tasks = []
        keys = sorted(groups, key=lambda key: (not any(hits for _, hits in groups[key]), key))
        for key in keys:
            observations = groups[key]
            if len({tuple(hits) for _, hits in observations}) != 1:
                raise ValueError("isomorphic raw keys have different survivor hits")
            representative = min(
                (row for row, _ in observations),
                key=lambda row: (
                    row["checked_states"],
                    row["attack_json_bytes"],
                    row["result_file"],
                    row["core_index"],
                ),
            )
            tasks.append(
                {
                    **representative,
                    "raw_key_sha256": digest_value(list(key)),
                    "survivor_hit_indices": observations[0][1],
                }
            )
        if len(tasks) != 739:
            raise ValueError("raw class count differs")
        return {
            "verified": True,
            "raw_candidates": len(candidates),
            "raw_classes": len(tasks),
            "duplicate_classes": sum(len(rows) > 1 for rows in groups.values()),
            "hit_set_disagreements": 0,
            "screens": records,
            "tasks": tasks,
        }

    screens, screen_sha = saved(args.output / "screen-audit.json", base, screen_all)
    if args.screens_only:
        return
    completed = []
    for index, task in enumerate(screens["tasks"]):
        if args.indices is not None and index not in args.indices:
            continue
        path = args.snapshot / "minimized" / f"minimize-{index:03d}.json.gz"
        if not path.exists():
            continue
        row, sha = read_record(path)
        if (
            row["candidate_sha256"] != task["candidate_sha256"]
            or row["raw_key_sha256"] != task["raw_key_sha256"]
            or row["original_survivor_hit_indices"] != task["survivor_hit_indices"]
            or row["original_target_count"] != len(task["targets"])
        ):
            raise ValueError("minimization source identity differs")
        binding = {
            **base,
            "screen_audit_sha256": screen_sha,
            "index": index,
            "minimization_sha256": sha,
        }
        result, audit_sha = saved(
            args.output / f"item-{index:03d}.json",
            binding,
            partial(
                audit_item, task, row, models, args.output / f"item-{index:03d}-steps", binding
            ),
        )
        completed.append({"index": index, "result": result, "audit_sha256": audit_sha})
    print(
        json.dumps(
            {
                "completed": completed,
                "scope": "completed supplied snapshot items; not full 739-class census",
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
