"""Recover a practical shared-grid pricing witness, with exact outward repair."""

import argparse
from fractions import Fraction
from itertools import combinations
from math import ceil
from pathlib import Path

from run_label_column_generation import read, sha, wrapper, write
from verify_static_pairing_lp import verify_geometry

from connectplay.static_pairing_lp import (
    certificate_from_values,
    rational,
    semantic_sha256,
    weighted_signature,
)
from connectplay.swap_transport import make_question, verify_question


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    problem, old = read(args.problem), read(args.result)
    if old["problem_sha256"] != semantic_sha256(problem):
        raise ValueError("source result refers to another exact problem")
    write(args.output / "problem.json.gz", args.problem.read_bytes())
    certificate = old["result"]["certificate"]
    grid = 1000000
    def rounded(value):
        return Fraction(round(rational(value) * grid), grid)

    weights = [max(Fraction(0), min(Fraction(1), rounded(q))) for q in certificate["weights"]]
    locals_ = []
    for kind, row in zip(problem["kinds"], certificate["local_duals"], strict=True):
        b = [max(Fraction(0), rounded(v)) for v in row["b"]]
        a = [max(Fraction(0), weights[r] - v) for r, v in zip(kind["residues"], b, strict=True)]
        u = [Fraction(ceil(rational(v) * grid), grid) for v in row["u"]]
        deficit = max(sum((v for m, v in zip(kind["line_masks"], b, strict=True)
                           if m >> i & 1 and m >> j & 1), Fraction(0)) - u[i] - u[j]
                      for i, j in combinations(range(24), 2))
        if deficit > 0:
            increase = Fraction(ceil(deficit * grid / 2), grid)
            u = [v + increase for v in u]
        maximum = max(sum(a) + sum(u), max(weighted_signature(s, kind["residues"], weights)
                                           for s in set(kind["policy_signatures"])))
        locals_.append((a, b, u, maximum))
    new = certificate_from_values(problem, weights, locals_)
    result = {"status": "bound_verified" if rational(new["upper_bound"]) <= 176
              else "bound_verified_above_threshold", "certificate": new}
    write(args.output / "result.json", {"problem_sha256": semantic_sha256(problem),
        "result": result, "original_inputs": {str(p.resolve()): sha(p)
                                               for p in (args.problem, args.result)},
        "shared_grid": grid, "geometry_replay": verify_geometry(problem)})
    record = wrapper(problem, result, args.output / "problem.json.gz", args.output / "result.json")
    write(args.output / "periodic-bound.json", record)
    bound_raw = (args.output / "periodic-bound.json").read_bytes()
    controls = []
    for kind in range(2):
        question = make_question(bound_raw, kind, problem["policy_targets"][0], 0)
        verify_question(question, bound_raw, problem["policy_targets"][0])
        if (max(row["weight"] for row in question["lines"]) > 2**50
                or sum(row["weight"] for row in question["lines"]) > 2**58
                or question["threshold"] >= 2**64
                or (Fraction(*question["kind_maximum"]) * question["scale"]).denominator != 1):
            raise ValueError("shared grid is not compatible with exact integer pricing")
        controls.append({"kind": kind, "scale": question["scale"],
                         "threshold": question["threshold"]})
    write(args.output / "integer-pricing-controls.json", controls)
    print({"wrapper": str(args.output / "periodic-bound.json"),
           "sha256": sha(args.output / "periodic-bound.json"), "controls": controls,
           "exact_upper_bound": result["certificate"]["upper_bound"]}, flush=True)


if __name__ == "__main__":
    main()
