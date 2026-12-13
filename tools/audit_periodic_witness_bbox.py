"""Independently verify a geometry-zero periodic dual by bounding-box line scans."""

import argparse
import hashlib
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path


def read(path):
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pilot", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[1]
    pilot, pilot_sha = read(args.pilot / "geometry-000.json")
    inputs, inputs_sha = read(args.pilot / "inputs.json")
    catalog, catalog_sha = read(
        project / "certificates/defense-policy-capacity-v1/capacity-target-universes.json")
    library, library_sha = read(
        project / "certificates/defense-policy-capacity-v1/downloaded/policy-targets.json")
    if (pilot["geometry_index"] != 0 or pilot["period"] != [8, 6] or library_sha !=
            inputs["policy_targets_sha256"] or catalog_sha !=
            "177b0ed98e197d0fdc5352a91465cbeb0ef40f6c3235704d8ccf1da6042c4245"):
        raise ValueError("this independent explicit-coordinate audit is only for geometry zero")
    policies = [row["targets"] for row in library["policies"]]
    releases = []
    for binding in inputs["releases"]:
        release, sha = read(project / binding["path"])
        if sha != binding["sha256"]:
            raise ValueError("new policy release differs from the dual input")
        policies.append(release["targets"])
        releases.append(binding)
    if len(policies) != pilot["policy_count"]:
        raise ValueError("dual policy scope mismatch")
    directions = ((1, 0), (0, 1), (1, 1), (1, -1))
    cells_by_kind = [
        [(4 * sub + x + row, row) for sub in range(2)
         for row in range(3) for x in range(4)],
        [(4 * sub + 3 - x - row, 3 + row) for sub in range(2)
         for row in range(3) for x in range(4)],
    ]
    originals = sorted((o for o in catalog["physical_occurrences"] if o["geometry_index"] == 0),
                       key=lambda o: o["kind"])
    if cells_by_kind != [list(map(tuple, o["cells"])) for o in originals]:
        raise ValueError("explicit staircase coordinates differ from the bound physical catalog")
    residues = [(x % 8, y % 6) for cells in cells_by_kind for x, y in cells]
    if len(set(residues)) != len(residues) or len(residues) != 48:
        raise ValueError("geometric cell ownership is not a full partition")
    certificate = pilot["result"]["certificate"]
    weights = [Fraction(*w) for w in certificate["weights"]]
    if len(weights) != 192 or any(not 0 <= w <= 1 for w in weights):
        raise ValueError("invalid base-period line weights")
    counts, reports = [], []
    for kind, cells in enumerate(cells_by_kind):
        lookup = {point: i for i, point in enumerate(cells)}
        intersections = []
        for x in range(min(p[0] for p in cells) - 6, max(p[0] for p in cells) + 7):
            for y in range(min(p[1] for p in cells) - 6, max(p[1] for p in cells) + 7):
                for d, (dx, dy) in enumerate(directions):
                    mask = sum(1 << lookup[point] for i in range(7)
                               if (point := (x + i * dx, y + i * dy)) in lookup)
                    if mask.bit_count() >= 2:
                        intersections.append((x, y, d, mask))
        folded_rows, scores, actual_rows = [], [], []
        for policy in policies:
            actual = [(x, y, d) for x, y, d, mask in intersections
                      if any(target & mask == target for target in policy)]
            folded = dict(Counter(4 * ((y % 6) * 8 + x % 8) + d for x, y, d in actual))
            score = sum((weights[i] * n for i, n in folded.items()), Fraction(0))
            folded_rows.append(folded)
            scores.append(score)
            actual_rows.append([line for line in actual
                                if weights[4 * ((line[1] % 6) * 8 + line[0] % 8) + line[2]]])
        maximum = max(scores)
        maximizers = [i for i, value in enumerate(scores) if value == maximum]
        if (maximum != Fraction(*certificate["kind_maxima"][kind]) or
                maximizers != certificate["maximizing_policies"][kind]):
            raise ValueError("independent actual weighted maximum differs")
        counts.append(folded_rows)
        reports.append({"kind": kind, "maximum": [maximum.numerator, maximum.denominator],
                        "maximizing_policies": maximizers,
                        "all_policy_scores": [[s.numerator, s.denominator] for s in scores],
                        "released_policy_weighted_real_lines": actual_rows[-len(releases):],
                        "maximum_folded_multiplicity": max(n for row in folded_rows
                                                            for n in row.values())})
    counts_sha = hashlib.sha256(json.dumps(counts, sort_keys=True).encode()).hexdigest()
    if counts_sha != pilot["folded_counts_sha256"]:
        raise ValueError("complete independent multiplicity matrix differs from the dual")
    bound = 192 - sum(weights) + sum(Fraction(*r["maximum"]) for r in reports)
    if bound != Fraction(*certificate["upper_bound"]):
        raise ValueError("independent rational upper bound differs")
    report = {"verified": True, "pilot_sha256": pilot_sha, "pilot_inputs_sha256": inputs_sha,
              "catalog_sha256": catalog_sha, "library_sha256": library_sha, "releases": releases,
              "policy_count": len(policies), "folded_counts_sha256": counts_sha,
              "line_count": 192, "weights": certificate["weights"],
              "weight_sum": [sum(weights).numerator, sum(weights).denominator],
              "kind_reports": reports, "upper_bound": [bound.numerator, bound.denominator],
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "all_new_policy_full_proof_replays_reused_from_bound_releases": True,
              "method": "Explicit two staircase blocks and all real seven-lines starting in "
                        "their bounding boxes enlarged by six; no original enumeration helper",
              "scope": "Declared targets on geometry0; arbitrary periods and limsup density "
                       "of arbitrary assignments, with vanishing rectangular boundary terms"}
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"path": str(args.output), "sha256": read(args.output)[1],
                      "weights_sum": report["weight_sum"],
                      "maxima": [r["maximum"] for r in reports],
                      "released_scores": [r["all_policy_scores"][-len(releases):]
                                          for r in reports]}))


if __name__ == "__main__":
    main()
