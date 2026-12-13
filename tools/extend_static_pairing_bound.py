"""Test new declared abilities against an unchanged exact extended dual."""

import argparse
import gzip
import hashlib
import json
from copy import deepcopy
from pathlib import Path
from time import monotonic

from verify_static_pairing_lp import read, verify_geometry

from connectplay.declared_policy_release import check_release_binding
from connectplay.label_transport import protected_lines, target_family
from connectplay.static_pairing_lp import check_dual, semantic_sha256


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, row, *, compressed=False):
    if compressed:
        with path.open("xb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as stream:
            stream.write((json.dumps(row, separators=(",", ":")) + "\n").encode())
    else:
        with path.open("x") as stream:
            json.dump(row, stream, indent=2)
            stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("deployment", type=Path)
    parser.add_argument("release", type=Path)
    parser.add_argument("release_sha256")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    started = monotonic()
    if digest(args.release) != args.release_sha256:
        raise ValueError("new declared release bytes differ")
    release = read(args.release)
    check_release_binding(release)
    pool_path = args.release.parent / "policy.json.gz"
    if digest(pool_path) != release["policy_file"]["sha256"]:
        raise ValueError("original complete source pool differs")
    pool = read(pool_path)
    if pool["size"] != 24 or len(pool["certificates"]) != 1:
        raise ValueError("unexpected complete proof pool")
    source = pool["certificates"][0]
    if semantic_sha256(source) != release["certificate_semantic_sha256"] or (
        source["targets"] != release["targets"]
        or source["checked_states"] != release["certificate_checked_states"]
        or pool["source_result_sha256"] != release["source_result"]["sha256"]
        or pool["source_verification_sha256"] != release["source_verification"]["sha256"]
    ):
        raise ValueError("new source's complete semantic identity differs")
    binding = {"path": str(args.release.resolve()), "sha256": args.release_sha256,
               "pool_path": str(pool_path.resolve()), "pool_sha256": digest(pool_path),
               "certificate_semantic_sha256": semantic_sha256(source),
               "prior_full_verification": release["source_verification"],
               "full_source_proof_replayed_here": False}
    targets = list(target_family(24, source["targets"]))
    del pool, source
    results = []
    for number in (0, 1):
        parent_problem_path = args.deployment / f"source/inputs/problem-{number:03d}.json.gz"
        parent_result_path = args.deployment / f"completed/results/geometry-{number:03d}/result.json"
        problem, parent = read(parent_problem_path), read(parent_result_path)
        certificate = parent["result"]["certificate"]
        before = check_dual(problem, certificate)
        problem["policy_targets"].append(targets)
        problem["source_declared_policy_count"] += 1
        problem.setdefault("added_bound_source_releases", []).append(binding)
        added = []
        for kind in problem["kinds"]:
            lookup = {tuple(line): i for i, line in enumerate(kind["real_lines"])}
            lines = protected_lines(kind["cells"], targets)
            signature = sum(1 << lookup[line] for line in lines)
            kind["policy_signatures"].append(signature)
            added.append(signature)
        geometry = verify_geometry(problem)
        proposed = deepcopy(certificate)
        proposed["problem_sha256"] = semantic_sha256(problem)
        directory = args.output / f"geometry-{number:03d}"
        directory.mkdir()
        write(directory / "problem.json.gz", problem, compressed=True)
        try:
            exact = check_dual(problem, proposed)
        except ValueError as error:
            row = {"geometry_index": number, "extended_bound_verified": False,
                   "reason": str(error), "old_bound": before["upper_bound"],
                   "failure_is_not_a_positive_defense": True}
        else:
            record = {"geometry_index": number, "problem_sha256": semantic_sha256(problem),
                      "parent_problem_sha256": digest(parent_problem_path),
                      "parent_result_sha256": digest(parent_result_path),
                      "parent_certificate_semantic_sha256": semantic_sha256(certificate),
                      "result": {"status": "bound_verified", "certificate": proposed,
                                 "exact_verification": exact},
                      "geometry_replay": geometry, "source_release_binding": binding,
                      "all_weights_and_local_dual_values_unchanged": True,
                      "new_lp_solve_performed": False}
            write(directory / "result.json", record)
            row = {"geometry_index": number, "extended_bound_verified": True,
                   "upper_bound": exact["upper_bound"],
                   "result_sha256": digest(directory / "result.json"),
                   "problem_sha256": digest(directory / "problem.json.gz")}
        results.append(row)
    if digest(args.release) != args.release_sha256 or digest(pool_path) != binding["pool_sha256"]:
        raise ValueError("original new source changed during extension checking")
    write(args.output / "summary.json", {"results": results, "release_binding": binding,
          "seconds": monotonic() - started, "new_lp_solve_performed": False,
          "all_static_pairings_included": True})
    print(json.dumps({"results": results, "seconds": monotonic() - started,
                      "summary_sha256": digest(args.output / "summary.json")}))


if __name__ == "__main__":
    main()
