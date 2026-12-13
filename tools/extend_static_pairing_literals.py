"""Freeze an explicit transported capability superset for the extended LP."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from verify_static_pairing_lp import read, verify_geometry

from connectplay.label_transport import target_family


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def encoded(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent_round", type=Path)
    parser.add_argument("literal_file", type=Path)
    parser.add_argument("literal_sha256")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    raw = args.literal_file.read_bytes()
    if digest(raw) != args.literal_sha256:
        raise ValueError("explicit literal source bytes changed")
    abilities = json.loads(gzip.decompress(raw))
    if abilities["size"] != 24 or not abilities["policies"]:
        raise ValueError("complete nonempty 24-label literal abilities required")
    targets = [list(target_family(24, row["targets"])) for row in abilities["policies"]]
    if len({tuple(family) for family in targets}) != len(targets):
        raise ValueError("this explicit input promises unique target families")
    parent_manifest_path = args.parent_round / "source-manifest.json"
    parent_manifest = read(parent_manifest_path)
    files = {}
    for name, binding in parent_manifest["files"].items():
        data = (args.parent_round / "source" / name).read_bytes()
        if digest(data) != binding["sha256"]:
            raise ValueError("frozen parent source changed")
        if name.startswith(("src/", "tools/", "tests/")):
            files[name] = data
    for path, expected in parent_manifest["new_problem_files"].items():
        if digest(Path(path).read_bytes()) != expected:
            raise ValueError("parent physical problem changed")
    files["tools/extend_static_pairing_literals.py"] = Path(__file__).read_bytes()
    files["inputs/new-literal-abilities.json.gz"] = raw
    reports = []
    for number in (0, 1):
        parent_problem_path = args.parent_round / f"geometry-{number:03d}/problem.json.gz"
        parent_raw = parent_problem_path.read_bytes()
        problem = json.loads(gzip.decompress(parent_raw))
        if (
            problem["source_declared_policy_count"] != 297
            or problem["literal_ability_count"] != 6688
        ):
            raise ValueError("expected the completed 297 + 6688 physical inputs")
        original = {tuple(family) for family in problem["policy_targets"]}
        overlap = sum(tuple(family) in original for family in targets)
        for kind in problem["kinds"]:
            masks = kind["line_masks"]
            cache = {
                target: sum(1 << i for i, mask in enumerate(masks) if target & mask == target)
                for target in {t for family in targets for t in family}
            }
            for family in targets:
                signature = 0
                for target in family:
                    signature |= cache[target]
                kind["policy_signatures"].append(signature)
        problem["policy_targets"].extend(targets)
        problem["literal_ability_count"] += len(targets)
        problem.setdefault("additional_literal_source_bindings", []).append(
            {
                "path": str(args.literal_file.resolve()),
                "sha256": args.literal_sha256,
                "families": len(targets),
                "overlap_with_parent_exact_families": overlap,
                "literal_safety_assumed_by_this_upper_bound": False,
            }
        )
        geometry = verify_geometry(problem)
        name = f"geometry-{number:03d}/problem.json.gz"
        problem_raw = gzip.compress(encoded(problem), mtime=0)
        write(args.output / name, problem_raw)
        reports.append(
            {
                "geometry_index": number,
                "problem_path": name,
                "problem_sha256": digest(problem_raw),
                "parent_problem_sha256": digest(parent_raw),
                "policy_count": len(problem["policy_targets"]),
                "source_declared_policy_count": problem["source_declared_policy_count"],
                "literal_ability_count": problem["literal_ability_count"],
                "new_literal_families": len(targets),
                "new_literal_overlap_with_parent": overlap,
                "distinct_physical_abilities": [
                    len(set(kind["policy_signatures"])) for kind in problem["kinds"]
                ],
                "independent_geometry": geometry,
            }
        )
    if digest(args.literal_file.read_bytes()) != args.literal_sha256:
        raise ValueError("literal input changed during preparation")
    for name, data in files.items():
        write(args.output / "source" / name, data)
    manifest = {
        "files": {
            name: {"sha256": digest(data), "bytes": len(data)}
            for name, data in sorted(files.items())
        },
        "parent_source_manifest_sha256": digest(parent_manifest_path.read_bytes()),
        "physical_problems": reports,
        "all_static_pairings_within_each_actual_block_included": True,
    }
    write(args.output / "source-manifest.json", encoded(manifest))
    write(
        args.output / "prepared.json",
        encoded(
            {
                "cases": reports,
                "source_manifest_sha256": digest(
                    (args.output / "source-manifest.json").read_bytes()
                ),
            }
        ),
    )
    print(
        json.dumps(
            {
                "cases": reports,
                "source_manifest_sha256": digest(
                    (args.output / "source-manifest.json").read_bytes()
                ),
            }
        )
    )


if __name__ == "__main__":
    main()
