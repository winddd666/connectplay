"""Build the complete novel 4--7-target forcing library from exact probes."""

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
    canonical_incidence,
    find_forcing_tree,
    targets_from_atoms,
    verify_forcing_tree,
)
from tools.prove_paired_structural_forcing import digest_value
from tools.prove_paired_structural_forcing_depth6 import (
    DEFAULT_TYPE_MANIFESTS,
    MANIFEST_SCHEMAS,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REMOTE = (
    ROOT / "certificates/defense-triple-tile-defense-v1/"
    "deployment-ranks41-470-v2/remote-run-r2/"
    "connectplay-triple-tile-defense-v1-20260906-r2"
)
DEFAULT_BASELINES = (
    (
        ROOT / "certificates/defense-paired-structural-forcing-v2/proofs-v1/"
        "manifest.json",
        ROOT / "certificates/defense-paired-structural-forcing-v2/"
        "independent-audit-v1/audit.json",
        "forcing_types_file",
        "forcing_types_sha256",
    ),
    (
        ROOT / "certificates/defense-paired-structural-forcing-depth5-v1/"
        "proofs-v1/manifest.json",
        ROOT / "certificates/defense-paired-structural-forcing-depth5-v1/"
        "independent-audit-v1/audit.json",
        "types_file",
        "types_file_sha256",
    ),
    (
        ROOT / "certificates/defense-paired-structural-forcing-depth6-v1/"
        "proofs-v2/manifest.json",
        ROOT / "certificates/defense-paired-structural-forcing-depth6-v1/"
        "independent-audit-v1/audit.json",
        "types_file",
        "types_file_sha256",
    ),
    (
        ROOT / "certificates/defense-structural-forcing-depth7-v1/"
        "proofs-v1/manifest.json",
        ROOT / "certificates/defense-structural-forcing-depth7-v1/"
        "independent-audit-v1/audit.json",
        "types_file",
        "types_file_sha256",
    ),
)


def canonical_task(targets):
    return canonical_incidence(tuple(targets))


def tree_task(task):
    target_count, signature = task
    abstract = targets_from_atoms(signature)
    for depth in range(1, 8):
        tree = find_forcing_tree(24, abstract, depth)
        if tree is not None:
            nodes = [
                verify_forcing_tree(size, abstract, depth, tree)
                for size in (24, 36, 48)
            ]
            if len(set(nodes)) != 1:
                raise ValueError("novel forcing tree does not transport unchanged")
            return target_count, signature, abstract, depth, tree, nodes[0]
    raise ValueError("novel exact core lacks a seven-move forcing tree")


def load_baselines():
    sources = []
    signatures = {target_count: set() for target_count in range(4, 8)}
    for manifest_path, audit_path, catalog_key, digest_key in DEFAULT_BASELINES:
        manifest, manifest_sha = read_record(manifest_path)
        audit, audit_sha = read_record(audit_path)
        catalog_path = manifest_path.parent / manifest[catalog_key]
        catalog, catalog_sha = read_record(catalog_path, manifest[digest_key])
        if (
            audit.get("verified") is not True
            or audit.get("proof_manifest_sha256") != manifest_sha
            or catalog_sha != manifest[digest_key]
        ):
            raise ValueError("novel library baseline lacks its matching cold audit")
        sources.append(
            {
                "manifest": str(manifest_path.relative_to(ROOT)),
                "manifest_sha256": manifest_sha,
                "audit": str(audit_path.relative_to(ROOT)),
                "audit_sha256": audit_sha,
                "catalog": str(catalog_path.relative_to(ROOT)),
                "catalog_sha256": catalog_sha,
            }
        )
        for row in catalog["types"]:
            target_count = row["target_count"]
            if target_count in signatures:
                signatures[target_count].add(tuple(row["atom_counts"]))
    expected = {4: 3, 5: 10, 6: 17, 7: 12}
    if {key: len(value) for key, value in signatures.items()} != expected:
        raise ValueError("novel library baseline type counts differ")
    return sources, signatures


def load_local_sources():
    source_rows = []
    cores = []
    for manifest_path in DEFAULT_TYPE_MANIFESTS:
        manifest, manifest_sha = read_record(manifest_path)
        identity = MANIFEST_SCHEMAS.get(manifest.get("schema"))
        if identity is None:
            raise ValueError("unsupported novel local source manifest")
        result_schema, board_size = identity
        source_rows.append(
            {
                "path": str(manifest_path.relative_to(ROOT)),
                "sha256": manifest_sha,
                "schema": manifest["schema"],
                "result_schema": result_schema,
                "board_size": board_size,
            }
        )
        for case in manifest["cases"]:
            result_path = manifest_path.parent / case["result_file"]
            result, result_sha = read_record(result_path, case["result_sha256"])
            if result.get("schema") != result_schema:
                raise ValueError("novel local source result identity differs")
            for core_index, core in enumerate(result["search"]["cores"]):
                if len(core["targets"]) in range(4, 8):
                    cores.append(
                        {
                            "source_kind": "manifest",
                            "manifest_path": str(manifest_path.relative_to(ROOT)),
                            "manifest_sha256": manifest_sha,
                            "result_path": str(result_path.relative_to(ROOT)),
                            "result_sha256": result_sha,
                            "result_schema": result_schema,
                            "board_size": board_size,
                            "core_index": core_index,
                            "core": core,
                        }
                    )
    return source_rows, cores


def load_remote_source(remote_root):
    deployment_path = remote_root.parents[1] / "deployment.json"
    prepared_path = remote_root.parents[1] / "source/prepared/manifest.json"
    deployment_sha = hashlib.sha256(deployment_path.read_bytes()).hexdigest()
    prepared_sha = hashlib.sha256(prepared_path.read_bytes()).hexdigest()
    index = []
    cores = []
    statuses = Counter()
    directories = sorted(
        path
        for path in remote_root.glob("triple-*")
        if path.is_dir()
        and (path / "result.json.gz").is_file()
        and (path / "verification.json").is_file()
    )
    if len(directories) != 430:
        raise ValueError("novel remote source does not contain 430 cases")
    for directory in directories:
        result_path = directory / "result.json.gz"
        verification_path = directory / "verification.json"
        result, result_sha = read_record(result_path)
        verification, verification_sha = read_record(verification_path)
        status = result["search"]["status"]
        if (
            result.get("schema") != "connectplay-triple-tile-cover-result-v1"
            or verification.get("schema")
            != "connectplay-triple-tile-cover-verification-v1"
            or verification.get("verified") is not True
            or verification.get("result_sha256") != result_sha
            or verification.get("status") != status
        ):
            raise ValueError("novel remote result verification differs")
        statuses[status] += 1
        index.append(
            {
                "name": directory.name,
                "result": str(result_path.relative_to(ROOT)),
                "result_sha256": result_sha,
                "verification": str(verification_path.relative_to(ROOT)),
                "verification_sha256": verification_sha,
                "status": status,
            }
        )
        for core_index, core in enumerate(result["search"]["cores"]):
            if len(core["targets"]) in range(4, 8):
                cores.append(
                    {
                        "source_kind": "remote",
                        "result_path": str(result_path.relative_to(ROOT)),
                        "result_sha256": result_sha,
                        "verification_path": str(verification_path.relative_to(ROOT)),
                        "verification_sha256": verification_sha,
                        "result_schema": result["schema"],
                        "board_size": 36,
                        "core_index": core_index,
                        "core": core,
                    }
                )
    expected = {
        "excluded_local_games": 92,
        "unknown_local_budget": 1,
        "unknown_template_time": 337,
    }
    if dict(sorted(statuses.items())) != expected:
        raise ValueError("novel remote source status counts differ")
    return {
        "root": str(remote_root.relative_to(ROOT)),
        "deployment": str(deployment_path.relative_to(ROOT)),
        "deployment_sha256": deployment_sha,
        "prepared_manifest": str(prepared_path.relative_to(ROOT)),
        "prepared_manifest_sha256": prepared_sha,
        "status_counts": expected,
        "cases": index,
    }, cores


def representative_source(core_row):
    core = core_row["core"]
    source = {key: value for key, value in core_row.items() if key != "core"}
    source.update(
        {
            "targets": core["targets"],
            "checked_states": core["checked_states"],
            "attack_sha256": digest_value(core["attack"]),
        }
    )
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--remote", type=Path, default=DEFAULT_REMOTE)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("a new output directory and 1..16 workers are required")
    remote_root = args.remote.resolve(strict=True)
    baseline_sources, baseline_signatures = load_baselines()
    local_sources, local_cores = load_local_sources()
    remote_source, remote_cores = load_remote_source(remote_root)
    cores = local_cores + remote_cores
    targets = [row["core"]["targets"] for row in cores]
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        signatures = list(executor.map(canonical_task, targets, chunksize=1))
    observed = Counter()
    representatives = {}
    source_counts = Counter()
    for row, signature in zip(cores, signatures, strict=True):
        target_count = len(row["core"]["targets"])
        key = target_count, signature
        observed[key] += 1
        source_counts[row["source_kind"], target_count] += 1
        core = row["core"]
        ranking = (
            core["checked_states"],
            len(json.dumps(core["attack"], sort_keys=True)),
            row["result_path"],
            row["core_index"],
        )
        if key not in representatives or ranking < representatives[key][0]:
            representatives[key] = ranking, row
    novel_keys = sorted(
        key
        for key in observed
        if key[1] not in baseline_signatures[key[0]]
    )
    expected_novel = {4: 7, 5: 20, 6: 77, 7: 163}
    if Counter(key[0] for key in novel_keys) != expected_novel:
        raise ValueError("novel 4--7 target type counts differ")
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        trees = list(executor.map(tree_task, novel_keys, chunksize=1))
    by_target = Counter()
    types = []
    for target_count, signature, abstract, depth, tree, nodes in trees:
        by_target[target_count] += 1
        _, row = representatives[target_count, signature]
        core = row["core"]
        checked = replay_search_certificate(
            row["board_size"], core["targets"], core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("novel representative attack does not replay")
        types.append(
            {
                "type_id": f"novel-{target_count}-{by_target[target_count]:03d}",
                "target_count": target_count,
                "union_cells": sum(signature),
                "atom_counts": list(signature),
                "abstract_targets": list(abstract),
                "maker_moves": depth,
                "forcing_tree": tree,
                "forcing_tree_nodes": nodes,
                "verified_board_sizes": [24, 36, 48],
                "observed_source_cores": observed[target_count, signature],
                "representative_source": representative_source(row),
            }
        )
    args.output.mkdir(parents=True)
    catalog_sha = write_record(
        args.output / "forcing-types-novel-4to7.json.gz",
        {
            "schema": "connectplay-novel-structural-forcing-types-v1",
            "target_counts": [4, 5, 6, 7],
            "verified_board_sizes": [24, 36, 48],
            "baseline_bundles": baseline_sources,
            "local_source_manifests": local_sources,
            "remote_source": remote_source,
            "source_core_counts": {
                kind: {
                    str(target_count): source_counts[kind, target_count]
                    for target_count in range(4, 8)
                }
                for kind in ("manifest", "remote")
            },
            "all_type_counts": {
                str(target_count): len(
                    {
                        signature
                        for count, signature in observed
                        if count == target_count
                    }
                )
                for target_count in range(4, 8)
            },
            "baseline_type_counts": {
                str(key): len(value) for key, value in baseline_signatures.items()
            },
            "novel_type_counts": {
                str(key): value for key, value in expected_novel.items()
            },
            "types": types,
        },
    )
    manifest = {
        "schema": "connectplay-novel-structural-forcing-library-manifest-v1",
        "scope": "all novel 4--7-target types in six prior exact manifests and "
        "the verified 430-case triple batch",
        "types_file": "forcing-types-novel-4to7.json.gz",
        "types_file_sha256": catalog_sha,
        "forcing_types": len(types),
        "type_counts": {str(key): value for key, value in expected_novel.items()},
        "tree_nodes": sum(row["forcing_tree_nodes"] for row in types),
        "representative_attack_states": sum(
            row["representative_source"]["checked_states"] for row in types
        ),
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "Each type is a finite Maker win on 24, 36, and 48 cells. "
        "The library itself does not assert that any coverage skeleton is UNSAT.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "forcing_types": len(types),
                "type_counts": manifest["type_counts"],
                "tree_nodes": manifest["tree_nodes"],
                "types_file_sha256": catalog_sha,
                "manifest_sha256": manifest_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
