"""Add one frozen capability manifest and exactly bound the larger universe."""

import argparse
import gzip
import hashlib
import json
from fractions import Fraction
from pathlib import Path

from export_static_pairing_bound import export_record
from verify_static_pairing_lp import verify_geometry

from connectplay.static_pairing_lp import check_dual, rational, semantic_sha256
from connectplay.static_pairing_lp_grid import propose_secondary
from connectplay.static_pairing_lp_highs import propose

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("extra", type=Path)
    parser.add_argument("extra_sha256")
    parser.add_argument("geometry", type=int, choices=(0, 1))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    bindings = {}

    def read(path, expected=None):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if expected is not None and digest != expected:
            raise ValueError("frozen input bytes differ: " + str(path))
        bindings[str(path.resolve())] = digest
        return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)

    def write(path, value):
        raw = (json.dumps(value, indent=2) + "\n").encode()
        with path.open("xb") as stream:
            stream.write(gzip.compress(raw, mtime=0) if path.suffix == ".gz" else raw)

    extra = read(args.extra, args.extra_sha256)
    if extra["size"] != 24 or len(extra["policies"]) != 4:
        raise ValueError("expected exactly four ordered new 24-cell capabilities")
    parent = args.parent / f"geometry-{args.geometry:03d}"
    parent_wrapper = read(parent / "periodic-bound.json")
    parent_problem_sha = parent_wrapper["extended_proof_binding"]["input_files"][
        str((parent / "problem.json.gz").resolve())
    ]
    problem = read(parent / "problem.json.gz", parent_problem_sha)
    if problem["geometry_index"] != args.geometry or len(problem["policy_targets"]) != 11026:
        raise ValueError("expected the locked 11026 physical parent")
    families = [row["targets"] for row in extra["policies"]]
    if len({tuple(family) for family in families}) != 4 or any(
        family in problem["policy_targets"] for family in families
    ):
        raise ValueError("four new distinct literal families required")
    for family in families:
        if any(type(t) is not int or t <= 0 or t >= 1 << 24 for t in family):
            raise ValueError("invalid extra target mask")
        problem["policy_targets"].append(family)
        for kind in problem["kinds"]:
            kind["policy_signatures"].append(
                sum(
                    1 << i
                    for i, mask in enumerate(kind["line_masks"])
                    if any(target & mask == target for target in family)
                )
            )
    problem["literal_ability_count"] += 4
    problem.setdefault("additional_pricing_capability_rounds", []).append(
        {
            "path": str(args.extra.resolve()),
            "sha256": args.extra_sha256,
            "policies": extra["policies"],
            "upper_bound_does_not_assume_literal_safety": True,
            "parent_problem_path": str((parent / "problem.json.gz").resolve()),
            "parent_problem_sha256": parent_problem_sha,
        }
    )
    source_names = (
        "tools/solve_extended_pricing_round_v2.py",
        "tools/export_static_pairing_bound.py",
        "tools/verify_static_pairing_lp.py",
        "src/connectplay/static_pairing_lp.py",
        "src/connectplay/static_pairing_lp_highs.py",
        "src/connectplay/static_pairing_lp_grid.py",
    )
    sources = {}
    for name in source_names:
        raw = (ROOT / name).read_bytes()
        destination = args.output / "source" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(raw)
        sources[name] = hashlib.sha256(raw).hexdigest()
    write(args.output / "source-manifest.json", sources)
    geometry = verify_geometry(problem)
    write(args.output / "problem.json.gz", problem)
    write(
        args.output / "input-verification.json",
        {
            "verified": True,
            "geometry": geometry,
            "source_files": bindings,
            "policy_count": len(problem["policy_targets"]),
            "new_capability_indices": list(range(11026, 11030)),
        },
    )
    secondary = propose_secondary(problem, threshold=Fraction(176), seconds=10)
    proposals = [{"method": "secondary-minimum-sum-q-on-U176", "result": secondary}]
    if secondary["certificate"] is None or rational(secondary["certificate"]["upper_bound"]) > 176:
        primary = propose(problem, seconds=10, threshold=Fraction(176))
        proposals.append({"method": "minimum-U", "result": primary})
    valid = [row for row in proposals if row["result"]["certificate"] is not None]
    write(args.output / "all-proposals.json", proposals)
    if not valid:
        write(
            args.output / "unknown.json",
            {
                "status": "no_exact_dual_recovered",
                "numerical_failure_is_not_a_positive_or_exclusion": True,
            },
        )
        print(json.dumps({"geometry": args.geometry, "status": "unknown"}), flush=True)
        return
    best = min(valid, key=lambda row: rational(row["result"]["certificate"]["upper_bound"]))
    exact = check_dual(problem, best["result"]["certificate"])
    write(
        args.output / "result.json",
        {
            "problem_sha256": semantic_sha256(problem),
            "selected_method": best["method"],
            "result": best["result"],
        },
    )
    wrapper = export_record(args.output / "problem.json.gz", args.output / "result.json")
    write(args.output / "periodic-bound.json", wrapper)
    for path, expected in bindings.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError("input changed during final proposal")
    for name, expected in sources.items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError("executed source changed during final proposal")
    write(
        args.output / "cold-verification.json",
        {"verified": True, "geometry": geometry, "exact": exact},
    )
    print(
        json.dumps(
            {
                "geometry": args.geometry,
                "policy_count": 11030,
                "upper": wrapper["result"]["certificate"]["upper_bound"],
                "wrapper_sha256": hashlib.sha256(
                    (args.output / "periodic-bound.json").read_bytes()
                ).hexdigest(),
                "weight_scale": wrapper["pricing"]["weight_scale"],
                "path": str(args.output / "periodic-bound.json"),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
