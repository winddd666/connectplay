"""Score a frozen finite label-permutation set on all actual physical blocks."""

import argparse
import gzip
import hashlib
import json
from functools import cache
from pathlib import Path
from time import monotonic

from connectplay.label_transport import (
    make_transport,
    map_targets,
    score,
    semantic_sha256,
    verify_transport_identity,
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    started = monotonic()
    raw = (args.prepared / "prepared.json").read_bytes()
    problem = json.loads(raw)
    permutations_raw = (args.prepared / "permutations.json").read_bytes()
    permutations = json.loads(permutations_raw)["items"]
    summary = json.loads((args.prepared / "summary.json").read_text())
    assert digest(raw) == summary["files"]["prepared.json"]
    assert digest(permutations_raw) == summary["files"]["permutations.json"]
    for name, row in problem["source_bindings"].items():
        actual = (args.prepared / "inputs" / name).read_bytes()
        assert len(actual) == row["bytes"] and digest(actual) == row["sha256"]
    blocks = problem["blocks"]
    universes = {}
    for block in blocks:
        masks = tuple(block["line_masks"])
        key = block["universe_index"]
        assert key not in universes or universes[key] == masks
        universes[key] = masks
    weights = [int(block["weighted_signature"], 16) for block in blocks]

    @cache
    def target_signature(universe, target):
        return sum(1 << i for i, mask in enumerate(universes[universe]) if target & mask == target)

    rows, breakthroughs = [], []
    independent_measurements = 0
    g0 = problem["g0_occurrence_indices"]
    assert len(g0) == 2 and [blocks[i]["kind"] for i in g0] == [0, 1]
    for policy in problem["policies"]:
        raw_source = (args.prepared / policy["source_policy_file"]).read_bytes()
        assert digest(raw_source) == policy["source_policy_file_sha256"]
        source = json.loads(gzip.decompress(raw_source))["certificates"][0]
        assert semantic_sha256(source) == policy["source_certificate_sha256"]
        best_capacity, best_weighted = {}, {}
        baseline = {}
        distinct_families = set()
        for item in permutations:
            targets = map_targets(24, policy["targets"], item["permutation"])
            if targets in distinct_families:
                continue
            distinct_families.add(targets)
            reverse = {new: old for old, new in enumerate(item["permutation"])}
            assert {
                sum(1 << reverse[i] for i in range(24) if target & (1 << i)) for target in targets
            } == set(policy["targets"])
            signatures = {}
            for key in universes:
                signature = 0
                for target in targets:
                    signature |= target_signature(key, target)
                signatures[key] = signature
            for index, block in enumerate(blocks):
                signature = signatures[block["universe_index"]]
                capacity, weighted = signature.bit_count(), (signature & weights[index]).bit_count()
                row = {
                    "policy_index": policy["policy_index"],
                    "occurrence_index": index,
                    "geometry_index": block["geometry_index"],
                    "kind": block["kind"],
                    "permutation_index": item["index"],
                    "targets": list(targets),
                    "capacity": capacity,
                    "weighted_score": weighted,
                }
                if item["index"] == 0:
                    baseline[index] = row
                if index not in best_capacity or (capacity, weighted) > (
                    best_capacity[index]["capacity"],
                    best_capacity[index]["weighted_score"],
                ):
                    best_capacity[index] = row
                if index not in best_weighted or (weighted, capacity) > (
                    best_weighted[index]["weighted_score"],
                    best_weighted[index]["capacity"],
                ):
                    best_weighted[index] = row
                if index in g0 and weighted >= problem["g0_breakthrough_thresholds"][block["kind"]]:
                    breakthroughs.append(row)
        assert len(baseline) == len(blocks)
        checked = set()
        for objective, best in (("capacity", best_capacity), ("weighted", best_weighted)):
            for index, row in best.items():
                key = (index, row["permutation_index"])
                if key not in checked:
                    actual = score(
                        blocks[index]["cells"],
                        row["targets"],
                        problem["period"],
                        problem["weights"],
                    )
                    assert (
                        actual["capacity"] == row["capacity"]
                        and actual["weighted_score"] == row["weighted_score"]
                    )
                    checked.add(key)
                    independent_measurements += 1
                row = {
                    **row,
                    "objective": objective,
                    "baseline_capacity": baseline[index]["capacity"],
                    "baseline_weighted_score": baseline[index]["weighted_score"],
                }
                rows.append(row)
        write_new(
            args.output / f"completed-policy-{policy['policy_index']:02d}.json",
            {
                "policy_index": policy["policy_index"],
                "different_families": len(distinct_families),
                "source_certificate_sha256": policy["source_certificate_sha256"],
                "all_label_maps_independently_inverted": True,
                "best_capacity": list(best_capacity.values()),
                "best_weighted": list(best_weighted.values()),
                "g0_best": [best_weighted[i] for i in g0],
                "seconds": monotonic() - started,
            },
        )
        print(
            json.dumps(
                {
                    "policy_index": policy["policy_index"],
                    "different_families": len(distinct_families),
                    "max_capacity": max(row["capacity"] for row in best_capacity.values()),
                    "g0_weighted_maxima": [best_weighted[i]["weighted_score"] for i in g0],
                    "seconds": monotonic() - started,
                }
            ),
            flush=True,
        )
        del source
    # Export one best capacity and one best weighted witness per useful actual
    # occurrence. Original complete proof bytes remain once in prepared/inputs.
    useful = {
        (row["policy_index"], row["occurrence_index"], row["permutation_index"]): row
        for row in rows
        if row["capacity"] > 90
        or (
            row["occurrence_index"] in g0
            and row["weighted_score"] >= problem["g0_breakthrough_thresholds"][row["kind"]]
        )
    }
    (args.output / "transports").mkdir()
    exports = []
    sources = {}
    for row in useful.values():
        policy = problem["policies"][row["policy_index"]]
        if row["policy_index"] not in sources:
            sources[row["policy_index"]] = json.loads(
                gzip.decompress((args.prepared / policy["source_policy_file"]).read_bytes())
            )["certificates"][0]
        source = sources[row["policy_index"]]
        item = permutations[row["permutation_index"]]
        transport = make_transport(24, source, item["permutation"])
        verify_transport_identity(24, row["targets"], transport, source)
        actual = score(
            blocks[row["occurrence_index"]]["cells"],
            row["targets"],
            problem["period"],
            problem["weights"],
        )
        record = {
            "schema": "connectplay-physical-label-transport-v1",
            "transport": transport,
            "source_policy_file": str((args.prepared / policy["source_policy_file"]).resolve()),
            "source_policy_file_sha256": policy["source_policy_file_sha256"],
            "source_release_file": str((args.prepared / policy["source_release_file"]).resolve()),
            "source_release_sha256": policy["source_release_sha256"],
            "source_proof_preserved": True,
            "source_proof_replayed_for_this_record": False,
            "source_safety_basis": (
                "Exact unchanged proof in the independently replayed bound release"
            ),
            "permutation_description": item["description"],
            "score": actual,
            "block": blocks[row["occurrence_index"]],
            "period": problem["period"],
            "weights": problem["weights"],
            "weight_witness_sha256": problem["source_bindings"]["weight-witness.json"]["sha256"],
            "catalog_sha256": problem["source_bindings"]["catalog.json"]["sha256"],
            "prepared_sha256": digest(raw),
            **row,
        }
        name = (
            f"p{row['policy_index']}-o{row['occurrence_index']:03d}"
            f"-m{row['permutation_index']:04d}.json"
        )
        write_new(args.output / "transports" / name, record)
        exports.append(
            {
                "path": "transports/" + name,
                "sha256": digest((args.output / "transports" / name).read_bytes()),
                **row,
            }
        )
    result = {
        "schema": "connectplay-finite-label-embedding-search-v1",
        "prepared_sha256": digest(raw),
        "permutations_sha256": digest(permutations_raw),
        "permutations": len(permutations),
        "policies": len(problem["policies"]),
        "physical_blocks": len(blocks),
        "all_best": rows,
        "g0_breakthrough_candidates": breakthroughs,
        "useful_transports": exports,
        "best_raw_capacity": max(row["capacity"] for row in rows),
        "best_g0_weighted_scores": [
            max(row["weighted_score"] for row in rows if row["occurrence_index"] == i) for i in g0
        ],
        "independent_actual_coordinate_score_checks": independent_measurements,
        "target_signature_cache": target_signature.cache_info()._asdict(),
        "seconds": monotonic() - started,
        "arbitrary_24_label_optimality_claimed": False,
        "unknown_source_games_used": False,
        "all_exported_proofs_identity_checked": True,
        "source_files": {
            str(path): digest(path.read_bytes())
            for path in (
                Path(__file__),
                Path(__file__).resolve().parents[1] / "src/connectplay/label_transport.py",
            )
        },
    }
    write_new(args.output / "results.json", result)
    print(
        json.dumps(
            {
                k: v
                for k, v in result.items()
                if k not in ("all_best", "g0_breakthrough_candidates", "useful_transports")
            }
        )
    )


if __name__ == "__main__":
    main()
