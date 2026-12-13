"""Export an exactly checked extended dual as a periodic pricing witness."""

import argparse
import hashlib
import json
from fractions import Fraction
from math import lcm
from pathlib import Path

from verify_static_pairing_lp import read, verify_geometry

from connectplay.static_pairing_lp import (
    check_dual,
    encoded,
    rational,
    semantic_sha256,
    weighted_signature,
)


def export_record(problem_path, result_path):
    paths = [Path(problem_path), Path(result_path)]
    hashes = {str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    problem, result = map(read, paths)
    geometry = verify_geometry(problem)
    if result["problem_sha256"] != semantic_sha256(problem):
        raise ValueError("extended result refers to another physical problem")
    certificate = result["result"]["certificate"]
    exact = check_dual(problem, certificate)
    weights = list(map(rational, certificate["weights"]))
    scale = lcm(*(v.denominator for v in weights))
    maxima, maximizing = [], []
    for kind, report in zip(problem["kinds"], exact["kinds"], strict=True):
        values = [
            weighted_signature(s, kind["residues"], weights) for s in kind["policy_signatures"]
        ]
        best = max(values)
        if encoded(best) != report["declared_policy_maximum"]:
            raise ValueError("separate declared ability maximum differs")
        maxima.append(best)
        maximizing.append([i for i, value in enumerate(values) if value == best])
    upper = Fraction(problem["line_count"]) - sum(weights) + sum(maxima)
    static_bounds = [rational(row["matching_relaxation_bound"]) for row in exact["kinds"]]
    joint_maxima = [max(a, b) for a, b in zip(maxima, static_bounds, strict=True)]
    joint_upper = Fraction(problem["line_count"]) - sum(weights) + sum(joint_maxima)
    if joint_upper > rational(certificate["upper_bound"]):
        raise ValueError("combined static and declared maxima exceed the verified dual")
    for path, sha in hashes.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != sha:
            raise ValueError("extended source changed while exporting")
    return {
        "schema": "connectplay-extended-dual-periodic-pricing-wrapper-v1",
        "geometry_index": problem["geometry_index"],
        "tiling": problem["tiling"],
        "period": problem["period"],
        "line_count": problem["line_count"],
        "policy_count": len(problem["policy_targets"]),
        "verified_source_policy_count": problem["source_declared_policy_count"],
        "literal_ability_count": problem["literal_ability_count"],
        "literal_safety_assumed_by_this_upper_bound": False,
        "periodic_multiplicity_preserved": True,
        "independent_real_line_sets_checked": geometry["independent_actual_policy_sets"],
        "result": {
            "status": "bound_verified"
            if joint_upper * 12 <= 11 * problem["line_count"]
            else "bound_verified_above_threshold",
            "certificate": {
                "line_count": problem["line_count"],
                "weights": certificate["weights"],
                "kind_maxima": list(map(encoded, joint_maxima)),
                "declared_policy_maxima": list(map(encoded, maxima)),
                "all_static_pairing_upper_bounds": list(map(encoded, static_bounds)),
                "maximizing_policies": maximizing,
                "upper_bound": encoded(joint_upper),
                "density_upper_bound": encoded(joint_upper / problem["line_count"]),
                "declared_family_only_upper_bound": encoded(upper),
                "claim": "All supplied target abilities and all static disjoint pairings, "
                "with complete actual-line multiplicity on this tiling",
            },
            "meets_threshold": joint_upper * 12 <= 11 * problem["line_count"],
            "exact_extended_dual_verified": True,
        },
        "pricing": {
            "weight_scale": scale,
            "integer_weights": [int(v * scale) for v in weights],
            "strict_integer_thresholds": [int(v * scale // 1) + 1 for v in joint_maxima],
            "maxima_equal_static_relaxation_bounds": maxima == static_bounds,
            "new_safe_pricing_column_is_not_a_global_positive_construction": True,
        },
        "extended_proof_binding": {
            "input_files": hashes,
            "problem_semantic_sha256": semantic_sha256(problem),
            "certificate_semantic_sha256": semantic_sha256(certificate),
            "geometry_verification": geometry,
            "exact_verification": exact,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    record = export_record(args.problem, args.result)
    with args.output.open("x") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    print(
        json.dumps(
            {
                "path": str(args.output),
                "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                "upper_bound": record["result"]["certificate"]["upper_bound"],
                "pricing": record["pricing"],
            }
        )
    )


if __name__ == "__main__":
    main()
