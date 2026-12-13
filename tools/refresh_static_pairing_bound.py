"""Freeze new ordinary abilities and test both unchanged extended duals."""

import argparse
import gzip
import hashlib
import json
from copy import deepcopy
from pathlib import Path

from export_static_pairing_bound import export_record
from verify_static_pairing_lp import read, verify_geometry

from connectplay.declared_policy_release import check_release_binding
from connectplay.label_transport import protected_lines, target_family
from connectplay.static_pairing_lp import check_dual, semantic_sha256


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, value, *, compressed=False):
    raw = (json.dumps(value, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(gzip.compress(raw, mtime=0) if compressed else raw)


def complete_source(path, expected_sha):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("ordinary release changed")
    release = json.loads(raw)
    check_release_binding(release)
    pool_path = path.parent / "policy.json.gz"
    pool_raw = pool_path.read_bytes()
    pool_sha = hashlib.sha256(pool_raw).hexdigest()
    if pool_sha != release["policy_file"]["sha256"]:
        raise ValueError("complete original pool changed")
    pool = json.loads(gzip.decompress(pool_raw))
    if pool["size"] != 24 or len(pool["certificates"]) != 1:
        raise ValueError("one ordinary complete source proof required")
    source = pool["certificates"][0]
    if (
        semantic_sha256(source) != release["certificate_semantic_sha256"]
        or source["targets"] != release["targets"]
        or source["checked_states"] != release["certificate_checked_states"]
        or pool["source_result_sha256"] != release["source_result"]["sha256"]
        or pool["source_verification_sha256"] != release["source_verification"]["sha256"]
    ):
        raise ValueError("complete source identity differs from prior full replay")
    if digest(path) != expected_sha or digest(pool_path) != pool_sha:
        raise ValueError("source changed during identity check")
    return (
        list(target_family(24, source["targets"])),
        {
            "release_path": str(path.resolve()),
            "release_sha256": expected_sha,
            "pool_path": str(pool_path.resolve()),
            "pool_sha256": pool_sha,
            "certificate_semantic_sha256": semantic_sha256(source),
            "prior_full_verification": release["source_verification"],
            "full_source_proof_replayed_here": False,
        },
        raw,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("deployment", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--release", nargs=2, action="append", required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    frozen = args.output / "source"
    frozen.mkdir()
    parent_source = args.deployment / "source"
    manifest = read(parent_source / "source-manifest.json")
    files = {}
    for name, row in manifest["files"].items():
        path = parent_source / name
        if digest(path) != row["sha256"]:
            raise ValueError("parent frozen input or source changed: " + name)
        if name.startswith(("src/", "tools/", "tests/")):
            files[name] = path.read_bytes()
    for name in ("refresh_static_pairing_bound.py", "export_static_pairing_bound.py"):
        files["tools/" + name] = Path(__file__).with_name(name).read_bytes()
    sources = []
    for index, (path, expected) in enumerate(args.release):
        targets, binding, raw = complete_source(Path(path), expected)
        sources.append((targets, binding))
        files[f"inputs/added-release-{index:03d}.json"] = raw
    for name, raw in files.items():
        target = frozen / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
    reports = []
    for number in (0, 1):
        directory = args.output / f"geometry-{number:03d}"
        directory.mkdir()
        parent_problem_path = parent_source / f"inputs/problem-{number:03d}.json.gz"
        parent_result_path = (
            args.deployment / f"completed/results/geometry-{number:03d}/result.json"
        )
        problem, previous = read(parent_problem_path), read(parent_result_path)
        certificate = deepcopy(previous["result"]["certificate"])
        check_dual(problem, certificate)
        if (
            problem["source_declared_policy_count"] != 294
            or problem["literal_ability_count"] != 6688
        ):
            raise ValueError("expected first 294 + 6688 frozen input")
        for targets, binding in sources:
            problem["policy_targets"].append(targets)
            problem["source_declared_policy_count"] += 1
            problem.setdefault("added_bound_source_releases", []).append(binding)
            for kind in problem["kinds"]:
                lookup = {tuple(line): i for i, line in enumerate(kind["real_lines"])}
                signature = sum(
                    1 << lookup[line] for line in protected_lines(kind["cells"], targets)
                )
                kind["policy_signatures"].append(signature)
        geometry = verify_geometry(problem)
        certificate["problem_sha256"] = semantic_sha256(problem)
        write(directory / "problem.json.gz", problem, compressed=True)
        try:
            checked = check_dual(problem, certificate)
        except ValueError as error:
            report = {
                "geometry_index": number,
                "unchanged_dual_verified": False,
                "reason": str(error),
                "failure_is_not_a_positive_defense": True,
            }
        else:
            record = {
                "geometry_index": number,
                "problem_sha256": semantic_sha256(problem),
                "parent_problem_file_sha256": digest(parent_problem_path),
                "parent_result_sha256": digest(parent_result_path),
                "geometry_replay": geometry,
                "result": {
                    "status": "bound_verified",
                    "certificate": certificate,
                    "exact_verification": checked,
                },
                "all_weights_and_local_duals_unchanged": True,
                "new_lp_solve_performed": False,
            }
            write(directory / "result.json", record)
            wrapper = export_record(directory / "problem.json.gz", directory / "result.json")
            write(directory / "periodic-bound.json", wrapper)
            report = {
                "geometry_index": number,
                "unchanged_dual_verified": True,
                "upper_bound": checked["upper_bound"],
                "periodic_bound_sha256": digest(directory / "periodic-bound.json"),
                "pricing": {k: v for k, v in wrapper["pricing"].items() if k != "integer_weights"},
            }
        report["problem_file_sha256"] = digest(directory / "problem.json.gz")
        reports.append(report)
    source_record = {
        "files": {
            name: {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
            for name, raw in sorted(files.items())
        },
        "parent_manifest_sha256": digest(parent_source / "source-manifest.json"),
        "new_problem_files": {
            str((args.output / f"geometry-{n:03d}/problem.json.gz").resolve()): digest(
                args.output / f"geometry-{n:03d}/problem.json.gz"
            )
            for n in (0, 1)
        },
    }
    write(args.output / "source-manifest.json", source_record)
    write(
        args.output / "summary.json",
        {
            "results": reports,
            "declared_policy_count": 294 + len(sources),
            "literal_ability_count": 6688,
            "all_static_pairings_included": True,
            "source_manifest_sha256": digest(args.output / "source-manifest.json"),
        },
    )
    print(json.dumps({"results": reports, "summary_sha256": digest(args.output / "summary.json")}))


if __name__ == "__main__":
    main()
