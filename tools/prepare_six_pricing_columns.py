"""Freeze two transported and four fully replayed adaptive pricing columns."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from audit_label_column_generation import image

from connectplay.declared_policy_release import check_release_binding, target_family
from connectplay.static_pairing_lp import semantic_sha256

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    bindings = {}

    def raw_input(path, expected=None):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if expected is not None and digest != expected:
            raise ValueError("previously verified source bytes changed: " + str(path))
        bindings[str(path.resolve())] = digest
        return raw

    def read(path, expected=None):
        raw = raw_input(path, expected)
        return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)

    def link(path):
        return {"path": str(path.resolve()), "sha256": bindings[str(path.resolve())]}

    policies = []
    new = ROOT / "certificates/defense-arbitrary-label-loop-independent-v1/new-positive-releases-v1"
    for name, pool_sha, report_sha in (
        (
            "transport-a",
            "2ae420d5d9c32edf67828993613a90996f926a428bfdf7f92c7b5bfd29a9d999",
            "c8f2459d36fe5b2941d37d5501bd2c2f87981333b160270c82c8f0c8c83f69cc",
        ),
        (
            "transport-b",
            "1220512e55e92bfd93de3f19fdb16228188d1da8d2845782ba30ce10d5c04de3",
            "36ef7279fc821d38b856f1fbcc14b72e6669ee4fe69b88682aa8ebcb8d4b4e86",
        ),
    ):
        pool_path, report_path = new / name / "policy.json.gz", new / name / "verification.json"
        pool, report = read(pool_path, pool_sha), read(report_path, report_sha)
        if pool["size"] != 24 or len(pool["certificates"]) != 1:
            raise ValueError("one ordinary component proof per transport required")
        cert = pool["certificates"][0]
        parts = cert["components"]
        if (
            len(parts) != 1
            or image(parts[0]["certificate"]["targets"], parts[0]["cells"]) != cert["targets"]
            or cert["targets"] != report["transport_report"]["targets"]
            or semantic_sha256(cert) != report["certificate_semantic_sha256"]
            or report["policy_file_sha256"] != pool_sha
            or report["existing_component_checker_called"] is not True
            or report["component_checker_states"] != cert["checked_states"]
            or report["component_checker_states"] != 123630
            or report["proof_cache_before"]["entries"] != 0
            or report["proof_cache_after"]["hits"] != 0
            or report["proof_cache_after"]["misses"] != 1
        ):
            raise ValueError("full component replay or complete target transport differs")
        for path, expected in report["input_files"].items():
            raw_input(Path(path), expected)
        policies.append(
            {
                "name": name,
                "targets": target_family(cert["targets"]),
                "ordinary_pool": link(pool_path),
                "original_verification": link(report_path),
                "certificate_semantic_sha256": semantic_sha256(cert),
                "checked_states": cert["checked_states"],
                "verification_kind": "full-ordinary-component-proof-replay-with-explicit-bijection",
                "permutation": parts[0]["cells"],
                "original_child_semantic_sha256": semantic_sha256(parts[0]["certificate"]),
                "full_verification_report": report,
                "safe": True,
                "fresh_game_replay_repeated_by_manifest_writer": False,
            }
        )
    index_path = ROOT / "certificates/defense-rational-weighted-pricing-v5-release-index.json"
    index = read(index_path, "c8c4f22b39448b0d9910245ae2a8874ca30afe1f8e9975ddc80d18c600585641")
    indexed = {(entry["geometry"], entry["kind"]): entry for entry in index["entries"]}
    if set(indexed) != {(0, 0), (0, 1), (1, 0), (1, 1)}:
        raise ValueError("all four final native release identities are required")
    for geometry, kind in ((0, 0), (0, 1), (1, 0), (1, 1)):
        entry = indexed[(geometry, kind)]
        source_paths = {
            key: ROOT / entry[key]["path"]
            for key in ("release", "ordinary_pool", "original_verification")
        }
        release, pool, report = [
            read(source_paths[key], entry[key]["sha256"])
            for key in ("release", "ordinary_pool", "original_verification")
        ]
        basis = check_release_binding(release)
        if pool["size"] != 24 or len(pool["certificates"]) != 1:
            raise ValueError("one complete native proof required")
        cert = pool["certificates"][0]
        if (
            semantic_sha256(cert) != release["certificate_semantic_sha256"]
            or semantic_sha256(cert) != entry["certificate_semantic_sha256"]
            or cert["targets"] != release["targets"]
            or cert["targets"] != entry["targets"]
            or cert["checked_states"] != release["certificate_checked_states"]
            or cert["checked_states"] != report["defense_states"]
            or release["source_verification"]["full_report"] != report
            or report["result_sha256"] != pool["source_result_sha256"]
            or pool["source_result_sha256"] != release["source_result"]["sha256"]
            or pool["source_verification_sha256"] != entry["original_verification"]["sha256"]
            or pool["source_verification_sha256"] != release["source_verification"]["sha256"]
            or release["policy_file"]["sha256"] != entry["ordinary_pool"]["sha256"]
        ):
            raise ValueError("native source semantic, targets or original replay bytes differ")
        policies.append(
            {
                "name": f"g{geometry}k{kind}",
                "targets": target_family(cert["targets"]),
                **{key: link(path) for key, path in source_paths.items()},
                "certificate_semantic_sha256": semantic_sha256(cert),
                "checked_states": cert["checked_states"],
                "verification_kind": "full-local-game-proof-replay",
                "verification_basis": basis,
                "full_verification_report": report,
                "safe": True,
            "source_physical_block": release["problem"]["source"],
                "source_cells": release["problem"]["cells"],
                "original_full_result": entry["remote_full_result"],
                "fresh_game_replay_repeated_by_manifest_writer": False,
            }
        )
    for i, row in enumerate(policies):
        row["additional_column_index"] = i
        row["full_universe_policy_index"] = 11020 + i
    if len({tuple(row["targets"]) for row in policies}) != 6:
        raise ValueError("six distinct exact target families required")
    for path, expected in bindings.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError("original evidence changed during admission")
    result = {
        "schema": "connectplay-six-proved-pricing-capabilities-v1",
        "size": 24,
        "parent_policy_count": 11020,
        "resulting_policy_count": 11026,
        "policies": policies,
        "source_files": bindings,
        "all_original_complete_proofs_and_replay_bytes_matched": True,
        "ordered_names": [row["name"] for row in policies],
        "actual_intersection_projection_controls_count_as_extra_columns": False,
        "full_games_replayed_by_manifest_writer": False,
        "writer_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    encoded = gzip.compress((json.dumps(result, indent=2) + "\n").encode(), mtime=0)
    with (args.output / "extra6.json.gz").open("xb") as stream:
        stream.write(encoded)
    with (args.output / "prepare_six_pricing_columns.py").open("xb") as stream:
        stream.write(Path(__file__).read_bytes())
    print(
        json.dumps(
            {
                "path": str(args.output / "extra6.json.gz"),
                "sha256": hashlib.sha256(encoded).hexdigest(),
                "columns": result["ordered_names"],
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
