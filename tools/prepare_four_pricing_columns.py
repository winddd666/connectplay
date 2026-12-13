"""Freeze four fully replayed adaptive pricing columns from the next round."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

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
    index_path = ROOT / "certificates/defense-rational-weighted-pricing-v6-release-index.json"
    index = read(index_path, "93dfb0d4845ef929d76af39f9883e8a1f688f7e987e4ddebbebdc229291571d3")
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
        row["full_universe_policy_index"] = 11026 + i
    if len({tuple(row["targets"]) for row in policies}) != 4:
        raise ValueError("four distinct exact target families required")
    for path, expected in bindings.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError("original evidence changed during admission")
    result = {
        "schema": "connectplay-four-proved-pricing-capabilities-v1",
        "size": 24,
        "parent_policy_count": 11026,
        "resulting_policy_count": 11030,
        "policies": policies,
        "source_files": bindings,
        "all_original_complete_proofs_and_replay_bytes_matched": True,
        "ordered_names": [row["name"] for row in policies],
        "actual_intersection_projection_controls_count_as_extra_columns": False,
        "full_games_replayed_by_manifest_writer": False,
        "writer_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    encoded = gzip.compress((json.dumps(result, indent=2) + "\n").encode(), mtime=0)
    with (args.output / "extra4.json.gz").open("xb") as stream:
        stream.write(encoded)
    with (args.output / "prepare_four_pricing_columns.py").open("xb") as stream:
        stream.write(Path(__file__).read_bytes())
    print(
        json.dumps(
            {
                "path": str(args.output / "extra4.json.gz"),
                "sha256": hashlib.sha256(encoded).hexdigest(),
                "columns": result["ordered_names"],
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
