"""Score a bounded explicit permutation set without solving the local game again."""

import argparse
import gzip
import hashlib
import json
from fractions import Fraction
from functools import cache
from math import lcm
from pathlib import Path
from time import monotonic

from connectplay.block_grouped import decode_tiling
from connectplay.declared_policy_release import check_release_binding
from connectplay.label_transport import map_targets, permutation, protected_lines, semantic_sha256
from connectplay.policy_capacity import physical_line_catalog


def read(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw), raw


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bound", type=Path, required=True)
    parser.add_argument("--bound-sha256", required=True)
    parser.add_argument("--permutation-index", type=Path, required=True)
    parser.add_argument("--release", type=Path, action="append", required=True)
    args = parser.parse_args()
    started = monotonic()
    args.output.mkdir(parents=True)
    (args.output / "inputs").mkdir()
    inputs = []

    def freeze(path, name):
        value, raw = read(path)
        with (args.output / "inputs" / name).open("xb") as stream:
            stream.write(raw)
        inputs.append(
            {"source": str(path), "frozen": "inputs/" + name, "sha256": sha(raw), "bytes": len(raw)}
        )
        return value, sha(raw)

    bound, bound_sha = freeze(args.bound, "bound.json")
    if bound_sha != args.bound_sha256:
        raise ValueError("original bound bytes changed")
    index, index_sha = freeze(args.permutation_index, "permutation-index.json.gz")
    mappings = index["permutations"]
    if not 1 <= len(mappings) <= 2000:
        raise ValueError("explicit bounded permutation list required")
    for row in mappings:
        permutation(24, row["permutation"])
    tiling = decode_tiling(bound["tiling"])
    if tiling.size != 24 or tiling.kind_count != 2 or list(tiling.period) != bound["period"]:
        raise ValueError("expected two actual 24-label kinds of the bound geometry")
    weights = [Fraction(*value) for value in bound["result"]["certificate"]["weights"]]
    maxima = [Fraction(*value) for value in bound["result"]["certificate"]["kind_maxima"]]
    scale = lcm(*(value.denominator for value in weights))
    integer_weights = [int(value * scale) for value in weights]
    cells = [[tiling.unlocate((0, 0, kind), i) for i in range(24)] for kind in range(2)]
    catalogs = [physical_line_catalog(points, 7) for points in cells]
    width, height = tiling.period
    actual_weights = [
        [
            integer_weights[
                4 * ((line["start"][1] % height) * width + line["start"][0] % width)
                + line["direction_index"]
            ]
            for line in catalog
        ]
        for catalog in catalogs
    ]

    @cache
    def target_signature(kind, target):
        indices = [
            i
            for i, line in enumerate(catalogs[kind])
            if target & line["intersection_mask"] == target
        ]
        actual = {
            (*catalogs[kind][i]["start"], catalogs[kind][i]["direction_index"]) for i in indices
        }
        if actual != protected_lines(cells[kind], [target], 7):
            raise ValueError("independent physical enumeration disagrees")
        return sum(1 << i for i in indices)

    def scores(targets):
        result = []
        for kind in range(2):
            signature = 0
            for target in targets:
                signature |= target_signature(kind, target)
            weighted = sum(
                weight for i, weight in enumerate(actual_weights[kind]) if signature >> i & 1
            )
            result.append(
                {
                    "raw": signature.bit_count(),
                    "integer_weighted": weighted,
                    "rational_weighted": [
                        Fraction(weighted, scale).numerator,
                        Fraction(weighted, scale).denominator,
                    ],
                }
            )
        return result

    policies, sources, best = {}, [], []
    for source_index, path in enumerate(args.release):
        release, release_sha = freeze(path, f"release-{source_index:03d}.json")
        basis = check_release_binding(release)
        pool, pool_sha = freeze(
            path.with_name("policy.json.gz"), f"policy-{source_index:03d}.json.gz"
        )
        cert = pool["certificates"][0]
        if (
            pool_sha != release["policy_file"]["sha256"]
            or pool["size"] != 24
            or len(pool["certificates"]) != 1
            or semantic_sha256(cert) != release["certificate_semantic_sha256"]
            or set(cert["targets"]) != set(release["targets"])
        ):
            raise ValueError("complete source proof differs from its replay-bound release")
        sources.append(
            {
                "release_sha256": release_sha,
                "pool_sha256": pool_sha,
                "certificate_semantic_sha256": semantic_sha256(cert),
                "verification_basis": basis,
            }
        )
        source_best = [None, None]
        for row in mappings:
            mapping = row["permutation"]
            targets = map_targets(24, release["targets"], mapping)
            reverse = {new: old for old, new in enumerate(mapping)}
            restored = {
                sum(1 << reverse[i] for i in range(24) if mask >> i & 1) for mask in targets
            }
            if restored != set(release["targets"]):
                raise ValueError("independent inverse transport does not recover all targets")
            key = tuple(targets)
            if key not in policies:
                policies[key] = {"targets": list(targets), "scores": scores(targets), "aliases": []}
            item = policies[key]
            item["aliases"].append(
                {"source_index": source_index, "permutation_index": row["index"]}
            )
            for kind in range(2):
                score = item["scores"][kind]
                if (
                    source_best[kind] is None
                    or score["integer_weighted"] > source_best[kind]["score"]["integer_weighted"]
                ):
                    source_best[kind] = {
                        "source_index": source_index,
                        "kind": kind,
                        "permutation_index": row["index"],
                        "permutation": mapping,
                        "targets": list(targets),
                        "score": score,
                        "exceeds_bound": Fraction(score["integer_weighted"], scale) > maxima[kind],
                    }
        best.extend(source_best)
        print(
            json.dumps(
                {
                    "source_index": source_index,
                    "best": source_best,
                    "seconds": monotonic() - started,
                }
            ),
            flush=True,
        )
    for row in inputs:
        if sha(Path(row["source"]).read_bytes()) != row["sha256"]:
            raise ValueError("original input changed during bounded scoring")
    result = {
        "schema": "connectplay-rational-label-transport-pricing-v1",
        "size": 24,
        "bound_sha256": bound_sha,
        "permutation_index_sha256": index_sha,
        "weight_scale": scale,
        "original_kind_maxima": bound["result"]["certificate"]["kind_maxima"],
        "inputs": inputs,
        "sources": sources,
        "permutations": mappings,
        "policies": list(policies.values()),
        "best": best,
        "seconds": monotonic() - started,
        "every_target_independently_projected": True,
        "every_bijection_independently_inverted": True,
        "source_proof_replayed_anew": False,
        "source_safety_basis": "Full proof bytes and semantics bound to earlier complete replay",
        "global_defense_claimed": False,
    }
    raw = (json.dumps(result, separators=(",", ":")) + "\n").encode()
    with (args.output / "scores.json.gz").open("xb") as stream:
        stream.write(gzip.compress(raw, compresslevel=1, mtime=0))
    with (args.output / "summary.json").open("x") as stream:
        json.dump(
            {
                "score_file_sha256": sha((args.output / "scores.json.gz").read_bytes()),
                "policies": len(policies),
                "best": best,
                "seconds": monotonic() - started,
            },
            stream,
            indent=2,
        )
        stream.write("\n")


if __name__ == "__main__":
    main()
