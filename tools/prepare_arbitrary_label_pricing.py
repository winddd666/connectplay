"""Freeze eight arbitrary-bijection pricing cases and their original proof bytes."""

import argparse
import gzip
import json
from pathlib import Path

from connectplay.swap_transport import make_question, native_input, sha, source_identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--bound", nargs=2, required=True)
    parser.add_argument("--source-pricing", nargs=2, required=True)
    parser.add_argument("--source-audit", nargs=2, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    files = {}

    def save(name, raw):
        path = args.output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
        files[name] = {"sha256": sha(raw), "bytes": len(raw)}
        return {"path": name, **files[name]}

    def freeze(path, expected, name):
        raw = Path(path).read_bytes()
        if sha(raw) != expected:
            raise ValueError("input changed: " + str(path))
        return raw, save(name, raw)

    bound_raw, bound_ref = freeze(*args.bound, "inputs/bound.json")
    pricing_raw, pricing_ref = freeze(*args.source_pricing, "inputs/source-pricing.json.gz")
    audit_raw, audit_ref = freeze(*args.source_audit, "inputs/independent-source-audit.json")
    pricing, audit = json.loads(gzip.decompress(pricing_raw)), json.loads(audit_raw)
    if (
        not audit["verified"]
        or audit["source_score_file_sha256"] != sha(pricing_raw)
        or len(pricing["sources"]) != 4
        or len(audit["sources"]) != 4
    ):
        raise ValueError("four independently audited ordinary sources are required")
    mappings = [row["permutation"] for row in pricing["permutations"]]
    if len(mappings) != 1152:
        raise ValueError("the initial explanatory set must have exactly 1152 mappings")
    sources, cases = [], []
    original = Path(args.source_pricing[0]).parent
    for i, source in enumerate(audit["sources"]):
        release_raw, release_ref = freeze(
            original / f"inputs/release-{i:03d}.json",
            source["release_sha256"],
            f"inputs/source-{i:03d}-release.json",
        )
        pool_raw, pool_ref = freeze(
            original / f"inputs/policy-{i:03d}.json.gz",
            source["pool_sha256"],
            f"inputs/source-{i:03d}-pool.json.gz",
        )
        verify_sha = source["verification_basis"]["source_verification_sha256"]
        verify_raw, verify_ref = freeze(
            source["actual_full_verification_file"],
            verify_sha,
            f"inputs/source-{i:03d}-verification.json",
        )
        expected = {
            "release_sha256": source["release_sha256"],
            "pool_sha256": source["pool_sha256"],
            "verification_sha256": verify_sha,
            "certificate_semantic_sha256": source["certificate_semantic_sha256"],
        }
        identity = source_identity(release_raw, pool_raw, verify_raw, expected)
        sources.append(
            {
                "release": release_ref,
                "pool": pool_ref,
                "verification": verify_ref,
                "expected": expected,
            }
        )
        for kind in (0, 1):
            question = make_question(bound_raw, kind, identity["source_targets"], i)
            name = f"source-{i:03d}-kind-{kind}"
            question_ref = save(
                "questions/" + name + ".json", (json.dumps(question, indent=2) + "\n").encode()
            )
            input_ref = save(
                "questions/" + name + ".txt",
                native_input(24, identity["source_targets"], question["lines"], mappings),
            )
            cases.append(
                {
                    "name": name,
                    "source_index": i,
                    "kind": kind,
                    "question": question_ref,
                    "native_input": input_ref,
                    "threshold": question["threshold"],
                    "seconds": 120,
                    "max_evaluations": 100000000,
                    "random_seed": 64091 + i * 100 + kind,
                }
            )
    matrix = {
        "schema": "connectplay-arbitrary-label-pricing-matrix-v1",
        "cases": cases,
        "sources": sources,
        "bound": bound_ref,
        "source_pricing": pricing_ref,
        "independent_source_audit": audit_ref,
        "input_files": files,
        "initial_interpretable_permutations": len(mappings),
        "workers": 4,
        "max_process_seconds": 150,
        "scope": "Finite arbitrary label bijections, each inheriting an original "
        "fully replayed source game through an exact complete-board map",
    }
    save("matrix.json", (json.dumps(matrix, indent=2) + "\n").encode())
    print(
        json.dumps(
            {
                "cases": len(cases),
                "matrix_sha256": sha((args.output / "matrix.json").read_bytes()),
                "scale": question["scale"],
                "thresholds": sorted({row["threshold"] for row in cases}),
            }
        )
    )


if __name__ == "__main__":
    main()
