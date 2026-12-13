"""Export the finite transported target library and audit old D4 closure."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from connectplay.label_transport import map_targets, semantic_sha256, target_family


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def minimal(targets):
    ordered = target_family(24, targets)
    kept = []
    for target in ordered:
        if not any(edge & target == edge for edge in kept):
            kept.append(target)
    return tuple(kept)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    raw = (args.prepared / "prepared.json").read_bytes()
    problem = json.loads(raw)
    permutations_raw = (args.prepared / "permutations.json").read_bytes()
    permutations = json.loads(permutations_raw)["items"]
    summary = json.loads((args.prepared / "summary.json").read_text())
    assert digest(raw) == summary["files"]["prepared.json"]
    assert digest(permutations_raw) == summary["files"]["permutations.json"]
    families = {}
    for policy in problem["policies"]:
        for item in permutations:
            targets = map_targets(24, policy["targets"], item["permutation"])
            reverse = {new: old for old, new in enumerate(item["permutation"])}
            assert {
                sum(1 << reverse[i] for i in range(24) if target & (1 << i)) for target in targets
            } == set(policy["targets"])
            alias = {
                "source_policy_index": policy["policy_index"],
                "permutation_index": item["index"],
            }
            if targets not in families:
                families[targets] = {
                    "index": len(families),
                    "targets": list(targets),
                    "targets_sha256": semantic_sha256(list(targets)),
                    "aliases": [],
                }
            families[targets]["aliases"].append(alias)
    for name, row in problem["source_bindings"].items():
        actual = (args.prepared / "inputs" / name).read_bytes()
        assert len(actual) == row["bytes"] and digest(actual) == row["sha256"]
    index = {
        "schema": "connectplay-transported-target-index-v1",
        "size": 24,
        "prepared_path": str(args.prepared.resolve()),
        "prepared_sha256": digest(raw),
        "permutations_sha256": digest(permutations_raw),
        "permutations": permutations,
        "source_policies": problem["policies"],
        "source_file_bindings": problem["source_bindings"],
        "nominal_source_permutation_pairs": len(problem["policies"]) * len(permutations),
        "unique_target_families": len(families),
        "policies": list(families.values()),
        "every_permutation_inverse_checked": True,
        "source_safety_basis": (
            "Full original proofs retained and bound to their existing independently verified "
            "releases; selected physical releases additionally have fresh "
            "full-source transport checks."
        ),
        "ordinary_same_label_checker_format": False,
        "arbitrary_24_label_optimality_claimed": False,
    }
    index_path = args.output / "transported-policy-targets.json.gz"
    with gzip.open(index_path, "xb", compresslevel=6) as stream:
        stream.write((json.dumps(index, separators=(",", ":")) + "\n").encode())
    project = Path(__file__).resolve().parents[1]
    old_path = project / "certificates/defense-policy-capacity-v1/downloaded/policy-targets.json"
    old_raw = old_path.read_bytes()
    assert digest(old_raw) == "77ec8deb1bb2712fee6536155ae7ab95494b0002258a0588f82d09df16b852cf"
    old = json.loads(old_raw)["policies"]
    assert len(old) == 280
    strict = {target_family(24, row["targets"]) for row in old}
    reduced = {minimal(row["targets"]) for row in old}
    closure_rows, all_new = [], {}
    base = [item for item in permutations if item["coordinate_or_slot_base"]]
    assert len(base) == 4
    for item in base:
        missing = []
        strict_absent = 0
        for i, row in enumerate(old):
            targets = map_targets(24, row["targets"], item["permutation"])
            strict_absent += targets not in strict
            canonical = minimal(targets)
            if canonical not in reduced:
                missing.append(i)
                all_new.setdefault(canonical, {"targets": list(canonical), "source_aliases": []})[
                    "source_aliases"
                ].append({"old_policy_index": i, "permutation_index": item["index"]})
        closure_rows.append(
            {
                "permutation_index": item["index"],
                "permutation": item["permutation"],
                "description": item["description"],
                "strict_target_rows_absent": strict_absent,
                "minimal_target_rows_absent": len(missing),
                "missing_old_policy_indices": missing,
            }
        )
    closure = {
        "schema": "connectplay-old-policy-d4-closure-v1",
        "old_library_sha256": digest(old_raw),
        "old_policy_rows": len(old),
        "old_distinct_strict_families": len(strict),
        "old_distinct_minimal_families": len(reduced),
        "permutations": closure_rows,
        "closed_under_all_four_actual_D4_label_maps": not all_new,
        "new_distinct_minimal_families": len(all_new),
        "new_families": list(all_new.values()),
        "source_full_proofs_replayed_in_this_audit": False,
        "claim": (
            "Only exact target-family closure is checked; missing mirrored capabilities need "
            "their old source-proof binding before release."
        ),
    }
    closure_path = args.output / "old-280-d4-closure.json"
    with closure_path.open("x") as stream:
        json.dump(closure, stream, indent=2)
        stream.write("\n")
    manifest = {
        "index": {
            "path": str(index_path),
            "sha256": digest(index_path.read_bytes()),
            "bytes": index_path.stat().st_size,
            "families": len(families),
            "nominal_pairs": index["nominal_source_permutation_pairs"],
        },
        "old_closure": {
            "path": str(closure_path),
            "sha256": digest(closure_path.read_bytes()),
            "closed": not all_new,
            "new_minimal_families": len(all_new),
            "rows_absent_per_map": [row["minimal_target_rows_absent"] for row in closure_rows],
        },
    }
    with (args.output / "manifest.json").open("x") as stream:
        json.dump(manifest, stream, indent=2)
        stream.write("\n")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
