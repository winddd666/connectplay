"""Cold-audit the novel 4--7-target structural forcing library."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from connectplay.block_search import replay_search_certificate
from connectplay.immutable_records import read_record, write_record
from tools.audit_paired_structural_forcing import (
    canonical_incidence,
    digest_value,
    targets_from_atoms,
    verify_tree,
)
from tools.audit_paired_structural_forcing_depth6 import MANIFEST_SCHEMAS

ROOT = Path(__file__).resolve().parents[1]


def canonical_task(targets):
    return canonical_incidence(tuple(targets))


def load_baselines(catalog):
    signatures = {target_count: set() for target_count in range(4, 8)}
    for source in catalog["baseline_bundles"]:
        _manifest, manifest_sha = read_record(
            ROOT / source["manifest"], source["manifest_sha256"]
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
            raise ValueError("cold novel baseline bundle differs")
        for row in type_catalog["types"]:
            if row["target_count"] in signatures:
                signatures[row["target_count"]].add(tuple(row["atom_counts"]))
    if {key: len(value) for key, value in signatures.items()} != {
        4: 3,
        5: 10,
        6: 17,
        7: 12,
    }:
        raise ValueError("cold novel baseline type counts differ")
    return signatures


def load_sources(catalog):
    cores = []
    results = {}
    for source in catalog["local_source_manifests"]:
        path = ROOT / source["path"]
        manifest, manifest_sha = read_record(path, source["sha256"])
        expected = MANIFEST_SCHEMAS.get(manifest.get("schema"))
        if (
            expected is None
            or manifest_sha != source["sha256"]
            or source["schema"] != manifest["schema"]
            or source["result_schema"] != expected[0]
            or source["board_size"] != expected[1]
        ):
            raise ValueError("cold novel local manifest differs")
        for case in manifest["cases"]:
            result_path = path.parent / case["result_file"]
            result, result_sha = read_record(result_path, case["result_sha256"])
            if result.get("schema") != expected[0]:
                raise ValueError("cold novel local result differs")
            key = str(result_path.relative_to(ROOT))
            results[key] = result, result_sha, {
                "source_kind": "manifest",
                "manifest_path": source["path"],
                "manifest_sha256": source["sha256"],
                "result_schema": expected[0],
                "board_size": expected[1],
            }
            for core_index, core in enumerate(result["search"]["cores"]):
                if len(core["targets"]) in range(4, 8):
                    cores.append((key, core_index, core))

    remote = catalog["remote_source"]
    deployment_sha = hashlib.sha256((ROOT / remote["deployment"]).read_bytes()).hexdigest()
    prepared_sha = hashlib.sha256(
        (ROOT / remote["prepared_manifest"]).read_bytes()
    ).hexdigest()
    if (
        deployment_sha != remote["deployment_sha256"]
        or prepared_sha != remote["prepared_manifest_sha256"]
        or len(remote["cases"]) != 430
    ):
        raise ValueError("cold novel remote deployment binding differs")
    statuses = Counter()
    if len({case["name"] for case in remote["cases"]}) != 430:
        raise ValueError("cold novel remote case names are not unique")
    for case in remote["cases"]:
        result, result_sha = read_record(
            ROOT / case["result"], case["result_sha256"]
        )
        verification, verification_sha = read_record(
            ROOT / case["verification"], case["verification_sha256"]
        )
        status = result["search"]["status"]
        if (
            result.get("schema") != "connectplay-triple-tile-cover-result-v1"
            or result_sha != case["result_sha256"]
            or verification_sha != case["verification_sha256"]
            or verification.get("schema")
            != "connectplay-triple-tile-cover-verification-v1"
            or verification.get("verified") is not True
            or verification.get("result_sha256") != result_sha
            or verification.get("status") != status
            or case["status"] != status
        ):
            raise ValueError("cold novel remote result differs")
        statuses[status] += 1
        key = case["result"]
        results[key] = result, result_sha, {
            "source_kind": "remote",
            "verification_path": case["verification"],
            "verification_sha256": verification_sha,
            "result_schema": result["schema"],
            "board_size": 36,
        }
        for core_index, core in enumerate(result["search"]["cores"]):
            if len(core["targets"]) in range(4, 8):
                cores.append((key, core_index, core))
    if dict(sorted(statuses.items())) != remote["status_counts"]:
        raise ValueError("cold novel remote status totals differ")
    return cores, results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("a new audit directory and 1..16 workers are required")
    root = args.proofs.resolve(strict=True)
    manifest, manifest_sha = read_record(root / "manifest.json")
    if (
        manifest.get("schema")
        != "connectplay-novel-structural-forcing-library-manifest-v1"
        or manifest.get("forcing_types") != 267
        or manifest.get("type_counts") != {"4": 7, "5": 20, "6": 77, "7": 163}
    ):
        raise ValueError("cold novel library manifest scope differs")
    catalog, catalog_sha = read_record(
        root / manifest["types_file"], manifest["types_file_sha256"]
    )
    if (
        catalog.get("schema") != "connectplay-novel-structural-forcing-types-v1"
        or catalog.get("target_counts") != [4, 5, 6, 7]
        or catalog.get("verified_board_sizes") != [24, 36, 48]
    ):
        raise ValueError("cold novel type catalog identity differs")
    baseline = load_baselines(catalog)
    cores, results = load_sources(catalog)
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        signatures = list(
            executor.map(
                canonical_task,
                [core[2]["targets"] for core in cores],
                chunksize=1,
            )
        )
    observed = Counter()
    source_counts = Counter()
    source_by_core = {}
    for (result_path, core_index, core), signature in zip(
        cores, signatures, strict=True
    ):
        target_count = len(core["targets"])
        observed[target_count, signature] += 1
        metadata = results[result_path][2]
        source_counts[metadata["source_kind"], target_count] += 1
        source_by_core[result_path, core_index] = core, metadata
    novel_keys = sorted(
        key for key in observed if key[1] not in baseline[key[0]]
    )
    expected = {4: 7, 5: 20, 6: 77, 7: 163}
    if Counter(key[0] for key in novel_keys) != expected:
        raise ValueError("cold novel type census differs")
    if catalog["novel_type_counts"] != {str(k): v for k, v in expected.items()}:
        raise ValueError("cold novel stored type totals differ")
    expected_source_counts = {
        kind: {
            str(target_count): source_counts[kind, target_count]
            for target_count in range(4, 8)
        }
        for kind in ("manifest", "remote")
    }
    if catalog["source_core_counts"] != expected_source_counts:
        raise ValueError("cold novel source core counts differ")

    types = catalog["types"]
    if len(types) != 267:
        raise ValueError("cold novel stored type count differs")
    counters = Counter()
    attack_states = tree_nodes = 0
    for row, (target_count, signature) in zip(types, novel_keys, strict=True):
        counters[target_count] += 1
        abstract = targets_from_atoms(signature)
        if (
            row["type_id"]
            != f"novel-{target_count}-{counters[target_count]:03d}"
            or row["target_count"] != target_count
            or row["union_cells"] != sum(signature)
            or tuple(row["atom_counts"]) != signature
            or tuple(row["abstract_targets"]) != abstract
            or row["maker_moves"] not in range(1, 8)
            or row["verified_board_sizes"] != [24, 36, 48]
            or row["observed_source_cores"] != observed[target_count, signature]
        ):
            raise ValueError("cold novel abstract type differs")
        nodes = [
            verify_tree(
                board_size,
                abstract,
                row["maker_moves"],
                row["forcing_tree"],
            )
            for board_size in (24, 36, 48)
        ]
        if len(set(nodes)) != 1 or nodes[0] != row["forcing_tree_nodes"]:
            raise ValueError("cold novel forcing tree differs")
        tree_nodes += nodes[0]
        source = row["representative_source"]
        key = source["result_path"], source["core_index"]
        if key not in source_by_core:
            raise ValueError("cold novel representative source is absent")
        core, metadata = source_by_core[key]
        result_sha = results[source["result_path"]][1]
        if (
            source["source_kind"] != metadata["source_kind"]
            or source["result_sha256"] != result_sha
            or source["result_schema"] != metadata["result_schema"]
            or source["board_size"] != metadata["board_size"]
            or core["targets"] != source["targets"]
            or core["checked_states"] != source["checked_states"]
            or digest_value(core["attack"]) != source["attack_sha256"]
            or canonical_incidence(tuple(core["targets"])) != signature
        ):
            raise ValueError("cold novel representative attack differs")
        if source["source_kind"] == "manifest":
            if (
                source["manifest_path"] != metadata["manifest_path"]
                or source["manifest_sha256"] != metadata["manifest_sha256"]
            ):
                raise ValueError("cold novel representative manifest differs")
        elif (
            source["verification_path"] != metadata["verification_path"]
            or source["verification_sha256"] != metadata["verification_sha256"]
        ):
            raise ValueError("cold novel representative verification differs")
        checked = replay_search_certificate(
            source["board_size"], core["targets"], core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("cold novel representative attack does not replay")
        attack_states += checked
    if (
        tree_nodes != manifest["tree_nodes"]
        or attack_states != manifest["representative_attack_states"]
    ):
        raise ValueError("cold novel tree or attack totals differ")
    args.output.mkdir(parents=True)
    audit = {
        "schema": "connectplay-novel-structural-forcing-library-audit-v1",
        "verified": True,
        "proof_manifest_sha256": manifest_sha,
        "types_file_sha256": catalog_sha,
        "forcing_types": len(types),
        "type_counts": manifest["type_counts"],
        "tree_nodes_on_each_board_size": tree_nodes,
        "representative_attack_states": attack_states,
        "current_auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "The cold audit reconstructs the complete 4--7 target census, "
        "checks every SHA binding, and replays all representative attacks and "
        "trees independently on 24, 36, and 48 cells.",
    }
    audit_sha = write_record(args.output / "audit.json", audit)
    print(
        json.dumps(
            {"verified": True, "forcing_types": len(types), "audit_sha256": audit_sha}
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
