"""Checkpointed cold audit of the paired-retry forcing-type catalog."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import multiprocessing
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from connectplay.block_search import replay_search_certificate
from connectplay.immutable_records import read_record, write_record
from tools.audit_paired_retry_forcing_types import (
    ROOT,
    canonical_incidence,
    cold_has_embedding,
    cold_minimize_task,
    digest,
    digest_value,
    load_baselines,
    load_cores,
    load_models,
    targets_from_atoms,
    verify_tree,
)


def stream_digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def load_catalog_metadata(path: Path) -> dict:
    """Load the small catalog prefix without expanding the 1.6-GB tree array."""
    prefix = []
    with gzip.open(path, "rt") as stream:
        for line in stream:
            if line == '  "types": [\n':
                break
            prefix.append(line)
        else:
            raise ValueError("catalog types array was not found")
    return json.loads("".join(prefix) + '  "types": []\n}\n')


def _brace_delta(line: str) -> int:
    depth = 0
    quoted = False
    escaped = False
    for char in line:
        if escaped:
            escaped = False
        elif char == "\\" and quoted:
            escaped = True
        elif char == '"':
            quoted = not quoted
        elif not quoted and char == "{":
            depth += 1
        elif not quoted and char == "}":
            depth -= 1
    return depth


def iter_catalog_types(path: Path):
    """Yield one retained type at a time from the large compressed catalog."""
    with gzip.open(path, "rt") as stream:
        for line in stream:
            if line == '  "types": [\n':
                break
        else:
            raise ValueError("catalog types array was not found")
        parts = []
        depth = 0
        for line in stream:
            if not parts:
                stripped = line.strip()
                if stripped == "]" or stripped == "]}":
                    return
                if not stripped.startswith("{"):
                    continue
            parts.append(line)
            depth += _brace_delta(line)
            if depth == 0:
                text = "".join(parts).strip().removesuffix(",")
                yield json.loads(text)
                parts = []
        if parts:
            raise ValueError("catalog ended inside a type record")


def normalize_minimization(result: dict) -> dict:
    result = dict(result)
    key = result["source_key"]
    result["source_key"] = (int(key[0]), tuple(key[1]))
    if "atom_counts" in result:
        result["atom_counts"] = tuple(result["atom_counts"])
    if "abstract_targets" in result:
        result["abstract_targets"] = tuple(result["abstract_targets"])
    return result


def verify_retained_type(payload: dict) -> dict:
    abstract = tuple(payload["abstract_targets"])
    nodes = [
        verify_tree(size, abstract, payload["maker_moves"], payload["forcing_tree"])
        for size in (24, 36, 48)
    ]
    checked = replay_search_certificate(
        24,
        tuple(payload["source_targets"]),
        payload["source_attack"],
        defender=False,
    )
    hits = [
        index
        for index, model in enumerate(payload["models"])
        if cold_has_embedding(tuple(model), abstract)
    ]
    return {"tree_nodes": nodes, "source_attack_states": checked, "model_hits": hits}


def isolated_executor() -> ProcessPoolExecutor:
    return ProcessPoolExecutor(
        max_workers=1,
        mp_context=multiprocessing.get_context("spawn"),
        max_tasks_per_child=1,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--catalog-sha256", required=True)
    args = parser.parse_args()

    proof_root = args.proofs.resolve(strict=True)
    manifest_path = proof_root / "manifest.json"
    manifest, manifest_sha = read_record(manifest_path, args.manifest_sha256)
    catalog_path = proof_root / manifest["types_file"]
    catalog_sha = stream_digest(catalog_path)
    if catalog_sha != args.catalog_sha256 or manifest["types_file_sha256"] != catalog_sha:
        raise ValueError("catalog SHA256 differs")
    catalog = load_catalog_metadata(catalog_path)
    if (
        manifest.get("schema")
        != "connectplay-paired-retry-minimal-forcing-manifest-v1"
        or manifest.get("hit_estimate_only") is not True
        or catalog.get("schema")
        != "connectplay-paired-retry-minimal-forcing-types-v1"
        or catalog.get("verified_board_sizes") != [24, 36, 48]
        or catalog.get("source", {}).get("axis_survivors") != 43
        or catalog.get("source", {}).get("diagonal_survivors_not_in_retry_batch") != 18
    ):
        raise ValueError("catalog scope differs")

    known_seven = load_baselines(catalog)
    cores, _source = load_cores(catalog)
    models, _models_source = load_models(catalog)
    signatures = [canonical_incidence(tuple(row["targets"])) for row in cores]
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
    ):
        raise ValueError("cold source census differs")

    args.output.mkdir(parents=True, exist_ok=True)
    minimize_dir = args.output / "checkpoints" / "minimization"
    retained_dir = args.output / "checkpoints" / "retained"
    minimize_dir.mkdir(parents=True, exist_ok=True)
    retained_dir.mkdir(parents=True, exist_ok=True)
    runner_sha = digest(Path(__file__))
    base_auditor_sha = digest(ROOT / "tools/audit_paired_retry_forcing_types.py")
    run_identity = {
        "schema": "connectplay-paired-retry-full-cold-audit-run-v1",
        "proof_manifest_sha256": manifest_sha,
        "types_file_sha256": catalog_sha,
        "minimization_tasks": len(tasks),
        "retained_types": manifest["retained_types"],
        "checkpointed_auditor_sha256": runner_sha,
        "base_cold_auditor_sha256": base_auditor_sha,
        "worker_isolation": "spawned single worker recycled after every task",
    }
    run_path = args.output / "run.json"
    if run_path.exists():
        existing, _ = read_record(run_path)
        if existing != run_identity:
            raise ValueError("resume run identity differs")
    else:
        write_record(run_path, run_identity)

    replayed = []
    minimization_files = []
    with isolated_executor() as executor:
        for index, task in enumerate(tasks):
            path = minimize_dir / f"minimize-{index:03d}.json.gz"
            expected_key = [task[0], list(task[1])]
            if path.exists():
                checkpoint, checkpoint_sha = read_record(path)
                if (
                    checkpoint.get("schema")
                    != "connectplay-paired-retry-minimization-checkpoint-v1"
                    or checkpoint.get("proof_manifest_sha256") != manifest_sha
                    or checkpoint.get("types_file_sha256") != catalog_sha
                    or checkpoint.get("task_index") != index
                    or checkpoint.get("source_key") != expected_key
                ):
                    raise ValueError("minimization checkpoint identity differs")
                result = normalize_minimization(checkpoint["result"])
            else:
                result = executor.submit(cold_minimize_task, task).result()
                checkpoint = {
                    "schema": "connectplay-paired-retry-minimization-checkpoint-v1",
                    "proof_manifest_sha256": manifest_sha,
                    "types_file_sha256": catalog_sha,
                    "task_index": index,
                    "source_key": expected_key,
                    "result": result,
                }
                checkpoint_sha = write_record(path, checkpoint)
            replayed.append(result)
            minimization_files.append((str(path.relative_to(args.output)), checkpoint_sha))
            print(
                json.dumps(
                    {
                        "phase": "minimization",
                        "completed": index + 1,
                        "total": len(tasks),
                        "status": result["status"],
                    }
                ),
                flush=True,
            )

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
    if catalog["tree_minimization_outcomes"] != dict(sorted(outcomes.items())):
        raise ValueError("cold minimization outcomes differ")
    final_keys = sorted(final)
    if len(final_keys) != manifest["retained_types"]:
        raise ValueError("cold retained type count differs")

    counters = Counter()
    tree_nodes = 0
    attack_states = 0
    cases_hit = set()
    retained_files = []
    rows_seen = 0
    with isolated_executor() as executor:
        for index, row in enumerate(iter_catalog_types(catalog_path)):
            rows_seen += 1
            count, signature = final_keys[index]
            _, source_key, replay, representative = final[final_keys[index]]
            counters[count] += 1
            abstract = targets_from_atoms(signature)
            source = row["representative_source"]
            if (
                row["type_id"]
                != f"paired-retry-minimal-{count}-{counters[count]:03d}"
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
                or representative["checked_states"] != source["checked_states"]
                or digest_value(representative["attack"]) != source["attack_sha256"]
            ):
                raise ValueError("cold retained type or source binding differs")
            path = retained_dir / f"retained-{index:03d}.json.gz"
            if path.exists():
                checkpoint, checkpoint_sha = read_record(path)
                if (
                    checkpoint.get("schema")
                    != "connectplay-paired-retry-retained-checkpoint-v1"
                    or checkpoint.get("proof_manifest_sha256") != manifest_sha
                    or checkpoint.get("types_file_sha256") != catalog_sha
                    or checkpoint.get("type_index") != index
                    or checkpoint.get("type_id") != row["type_id"]
                ):
                    raise ValueError("retained checkpoint identity differs")
                checked = checkpoint["result"]
            else:
                payload = {
                    "abstract_targets": abstract,
                    "maker_moves": row["maker_moves"],
                    "forcing_tree": row["forcing_tree"],
                    "source_targets": representative["targets"],
                    "source_attack": representative["attack"],
                    "models": models,
                }
                checked = executor.submit(verify_retained_type, payload).result()
                checkpoint = {
                    "schema": "connectplay-paired-retry-retained-checkpoint-v1",
                    "proof_manifest_sha256": manifest_sha,
                    "types_file_sha256": catalog_sha,
                    "type_index": index,
                    "type_id": row["type_id"],
                    "result": checked,
                }
                checkpoint_sha = write_record(path, checkpoint)
            nodes = checked["tree_nodes"]
            if len(set(nodes)) != 1 or nodes[0] != row["forcing_tree_nodes"]:
                raise ValueError("cold forcing-tree replay differs")
            if (
                checked["source_attack_states"] != representative["checked_states"]
                or checked["source_attack_states"]
                != row["representative_attack_replayed_states"]
                or checked["model_hits"] != row["current_depth7_model_hit_indices"]
                or len(checked["model_hits"]) != row["current_depth7_model_hits"]
            ):
                raise ValueError("cold source replay or current-model hits differ")
            tree_nodes += nodes[0]
            attack_states += checked["source_attack_states"]
            cases_hit.update(checked["model_hits"])
            retained_files.append((str(path.relative_to(args.output)), checkpoint_sha))
            print(
                json.dumps(
                    {
                        "phase": "retained",
                        "completed": index + 1,
                        "total": manifest["retained_types"],
                        "type_id": row["type_id"],
                    }
                ),
                flush=True,
            )
    counts = {str(key): value for key, value in sorted(counters.items())}
    if (
        rows_seen != manifest["retained_types"]
        or catalog["retained_type_counts"] != counts
        or catalog["current_models_hit_by_at_least_one_retained_type"]
        != len(cases_hit)
        or manifest["retained_type_counts"] != counts
        or manifest["tree_nodes"] != tree_nodes
        or manifest["representative_attack_states"] != attack_states
        or manifest["current_depth7_models"] != len(models)
        or manifest["current_depth7_models_hit"] != len(cases_hit)
    ):
        raise ValueError("cold manifest totals differ")

    checkpoint_manifest = {
        "schema": "connectplay-paired-retry-full-cold-checkpoint-manifest-v1",
        "proof_manifest_sha256": manifest_sha,
        "types_file_sha256": catalog_sha,
        "minimization": [
            {"path": path, "sha256": sha} for path, sha in minimization_files
        ],
        "retained": [{"path": path, "sha256": sha} for path, sha in retained_files],
    }
    checkpoint_manifest_path = args.output / "checkpoint-manifest.json"
    checkpoint_manifest_sha = write_record(checkpoint_manifest_path, checkpoint_manifest)
    audit = {
        "schema": "connectplay-paired-retry-minimal-forcing-audit-v2",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        "types_file_sha256": catalog_sha,
        "raw_selected_cores": len(cores),
        "types_sent_to_tree_minimization": len(tasks),
        "tree_minimization_outcomes": dict(sorted(outcomes.items())),
        "retained_types": rows_seen,
        "retained_type_counts": counts,
        "tree_nodes_on_each_board_size": tree_nodes,
        "representative_attack_states": attack_states,
        "current_depth7_models": len(models),
        "current_depth7_models_hit": len(cases_hit),
        "cold_bounded_game_states": cold_states,
        "minimization_checkpoints": len(minimization_files),
        "retained_checkpoints": len(retained_files),
        "checkpoint_manifest_sha256": checkpoint_manifest_sha,
        "checkpointed_auditor_sha256": runner_sha,
        "base_cold_auditor_sha256": base_auditor_sha,
        "full_forcing_library_cold_audit_complete": True,
        "boundary": (
            "The audit independently reconstructs all selected retry-core incidence "
            "types and deterministic reductions, decides each bounded Maker game and "
            "single-target deletion, replays every stored forcing tree on 24/36/48 "
            "cells and every representative source attack, and recomputes all model "
            "hits. The 18 diagonal survivors have no retry source; current-model hits "
            "alone are estimates rather than case-level UNSAT proofs."
        ),
    }
    audit_sha = write_record(args.output / "audit.json", audit)
    print(json.dumps({"audit_sha256": audit_sha, **audit}), flush=True)


if __name__ == "__main__":
    main()
