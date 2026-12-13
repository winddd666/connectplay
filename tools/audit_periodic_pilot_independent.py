"""Third enumeration of the first 33-line witness, using bounded real coordinates."""

import hashlib
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path


def load(path):
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def main():
    project = Path(__file__).resolve().parents[1]
    base = project / "certificates/defense-capacity89-recombine-v1"
    pilot, pilot_sha = load(base / "pilot/geometry-000.json")
    inputs, input_sha = load(base / "pilot/inputs.json")
    catalog, catalog_sha = load(
        project / "certificates/defense-policy-capacity-v1/capacity-target-universes.json")
    library, library_sha = load(
        project / "certificates/defense-policy-capacity-v1/downloaded/policy-targets.json")
    release, release_sha = load(
        project / "certificates/defense-local-capacity-v2/releases/universe-000-v1/release.json")
    assert catalog_sha == "177b0ed98e197d0fdc5352a91465cbeb0ef40f6c3235704d8ccf1da6042c4245"
    assert library_sha == inputs["policy_targets_sha256"]
    assert release_sha == inputs["release_sha256"]
    assert pilot["period"] == [8, 6] and pilot["geometry_index"] == 0
    policies = [p["targets"] for p in library["policies"]] + [release["targets"]]
    assert len(policies) == pilot["policy_count"] == 281
    directions = ((1, 0), (0, 1), (1, 1), (1, -1))
    assert catalog["directions"] == [list(d) for d in directions]
    # Derive this particular physical tiling explicitly: two 4x3 staircase
    # subblocks per actual 24-cell block, with alternating reflected bands.
    cells_by_kind = [
        [(4 * sub + x + row, row) for sub in range(2)
         for row in range(3) for x in range(4)],
        [(4 * sub + 3 - x - row, 3 + row) for sub in range(2)
         for row in range(3) for x in range(4)],
    ]
    occurrences = sorted((o for o in catalog["physical_occurrences"]
                          if o["geometry_index"] == 0), key=lambda o: o["kind"])
    assert len(occurrences) == 2
    for cells, occurrence in zip(cells_by_kind, occurrences, strict=True):
        assert cells == list(map(tuple, occurrence["cells"]))
        assert occurrence["physical_audit_sha256"] == pilot["geometry_sha256"]
    residues = [(x % 8, y % 6) for cells in cells_by_kind for x, y in cells]
    assert len(set(residues)) == len(residues) == 48  # exactly one block owner
    witness = pilot["result"]["certificate"]
    weights = [Fraction(*w) for w in witness["weights"]]
    assert len(weights) == 192 and set(weights) == {Fraction(0), Fraction(1)}
    assert sum(weights) == 33
    counts, reports = [], []
    for kind, cells in enumerate(cells_by_kind):
        index = {point: i for i, point in enumerate(cells)}
        xmin, xmax = min(x for x, _ in cells), max(x for x, _ in cells)
        ymin, ymax = min(y for _, y in cells), max(y for _, y in cells)
        intersections = []
        # Every seven-line meeting the block starts within six units of its
        # bounding box. This scans that rectangle, not target collinearity or
        # production's cell-offset-generated list of candidate starts.
        for x in range(xmin - 6, xmax + 7):
            for y in range(ymin - 6, ymax + 7):
                for d, (dx, dy) in enumerate(directions):
                    mask = sum(1 << index[point] for step in range(7)
                               if (point := (x + step * dx, y + step * dy)) in index)
                    if mask.bit_count() >= 2:
                        intersections.append((x, y, d, mask))
        kind_counts, scores, weighted_lines = [], [], []
        for policy in policies:
            actual = [(x, y, d) for x, y, d, mask in intersections
                      if any(target & mask == target for target in policy)]
            folded = dict(Counter(4 * ((y % 6) * 8 + x % 8) + d for x, y, d in actual))
            kind_counts.append(folded)
            scores.append(sum(weights[line] * n for line, n in folded.items()))
            weighted_lines.append([list(line) for line in actual
                                   if weights[4 * ((line[1] % 6) * 8 + line[0] % 8) + line[2]]])
        maximum = max(scores)
        maximizers = [i for i, score in enumerate(scores) if score == maximum]
        assert Fraction(*witness["kind_maxima"][kind]) == maximum
        assert witness["maximizing_policies"][kind] == maximizers
        counts.append(kind_counts)
        reports.append({"kind": kind, "cells": cells, "maximum": int(maximum),
                        "maximizing_policies": maximizers,
                        "all_policy_weighted_scores": list(map(int, scores)),
                        "new_policy_weighted_real_lines": weighted_lines[-1],
                        "maximum_folded_multiplicity": max(n for p in kind_counts
                                                            for n in p.values()),
                        "new_policy_weighted_folded_counts": {
                            str(line): n for line, n in kind_counts[-1].items() if weights[line]}})
    counts_sha = hashlib.sha256(json.dumps(counts, sort_keys=True).encode()).hexdigest()
    assert counts_sha == pilot["folded_counts_sha256"]
    bound = 192 - sum(weights) + sum(Fraction(r["maximum"]) for r in reports)
    assert bound == 176 == Fraction(*witness["upper_bound"])
    output = {"schema": "connectplay-periodic-pilot-independent-geometry-v1",
              "verified": True, "pilot_sha256": pilot_sha, "pilot_inputs_sha256": input_sha,
              "catalog_sha256": catalog_sha, "policy_targets_sha256": library_sha,
              "new_release_sha256": release_sha, "folded_counts_sha256": counts_sha,
              "policy_count": 281, "period": [8, 6], "line_count": 192,
              "weights_sum": 33, "kind_reports": reports,
              "weighted_line_classes": [{"index": i,
                  "start": [(i // 4) % 8, (i // 4) // 8], "direction": directions[i % 4]}
                  for i, w in enumerate(weights) if w],
              "bound": [176, 1], "density_upper_bound": [11, 12],
              "mathematical_review": {
                  "per_real_line": "y <= 1-w+w*sum(protecting block indicators)",
                  "block_sum": "Each actual block has weighted score at most its kind maximum",
                  "arbitrary_assignments": (
                      "Growing rectangular/Folner windows give an O(perimeter) boundary term; "
                      "after division this is a limsup density bound"),
                  "scope": ("281 declared target families on this physical tiling; "
                            "no undeclared ability"),
                  "all_proof_replays_reused_from_bound_sources": True},
              "independent_enumerator_source_sha256": hashlib.sha256(
                  Path(__file__).read_bytes()).hexdigest()}
    path = base / "pilot/independent-33-line-audit.json"
    with path.open("x") as stream:
        json.dump(output, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"path": str(path), "sha256": load(path)[1], "verified": True,
                      "weights": 33, "maxima": [r["maximum"] for r in reports],
                      "maximum_multiplicities": [r["maximum_folded_multiplicity"]
                                                 for r in reports]}))


if __name__ == "__main__":
    main()
