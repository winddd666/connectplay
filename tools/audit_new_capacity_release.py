"""Independently count one released target family on the frozen physical catalog."""

import argparse
import hashlib
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path

from tools.check_policy_capacity_audit import protected_lines


def read(path):
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--previous-release", type=Path, action="append", default=[])
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[1]
    base = project / "certificates/defense-policy-capacity-v1"
    release, release_sha = read(args.release)
    if release_sha != args.expected_sha256:
        raise ValueError("new policy release bytes differ from the verified source binding")
    catalog, catalog_sha = read(base / "capacity-target-universes.json")
    if catalog_sha != "177b0ed98e197d0fdc5352a91465cbeb0ef40f6c3235704d8ccf1da6042c4245":
        raise ValueError("physical catalog changed")
    prior, prior_sha = read(base / "downloaded/capacity-summary.json")
    pilot, pilot_sha = read(
        project / "certificates/defense-capacity89-recombine-v1/pilot/geometry-000.json")
    all_releases, bindings = [release], []
    for path in args.previous_release:
        record, sha = read(path)
        all_releases.append(record)
        bindings.append({"path": str(path), "sha256": sha})
    for record in all_releases:
        checked = record["source_verification"]["full_report"]
        if (checked["verified"] is not True or checked["status"] != "safe" or
                checked["result_sha256"] != record["source_result"]["sha256"] or
                checked["capacity"] != record["capacity"]):
            raise ValueError("released target family lacks a bound full independent replay")
    if release["problem"]["cells"] not in [o["cells"] for o in catalog["physical_occurrences"]]:
        raise ValueError("new source cells do not match any declared actual block")
    direction_index = {tuple(d): i for i, d in enumerate(catalog["directions"])}
    old_maxima = {}
    for geometry in prior["geometries"]:
        witness = geometry["directional_witness"]
        if (witness["status"] != "uniform_witness" or not witness["verified"] or
                any(Fraction(w["numerator"], w["denominator"]) != Fraction(1, 4)
                    for w in witness["weights"])):
            raise ValueError("prior bound does not directly expose individual total capacities")
        for kind, maximum in enumerate(witness["kind_maxima"]):
            old_maxima[geometry["geometry_index"], kind] = int(4 * Fraction(
                maximum["numerator"], maximum["denominator"]))
    weights = [Fraction(*w) for w in pilot["result"]["certificate"]["weights"]]
    occurrences, weighted = [], []
    for occurrence in catalog["physical_occurrences"]:
        actual = {(line["start"][0], line["start"][1],
                   direction_index[tuple(line["direction"])])
                  for row in occurrence["lines_by_intersection"]
                  if any(t & row["mask"] == t for t in release["targets"])
                  for line in row["real_lines"]}
        expected = protected_lines(occurrence["cells"], release["targets"], 7)
        if actual != expected:
            raise ValueError("independent actual-line sets disagree")
        others = [len(protected_lines(occurrence["cells"], item["targets"], 7))
                  for item in all_releases[1:]]
        key = occurrence["geometry_index"], occurrence["kind"]
        row = {k: occurrence[k] for k in ("geometry_index", "name", "kind", "tile", "cells",
                                        "universe_index", "physical_audit_sha256")}
        row.update(total=len(actual), by_direction=[sum(d == line[2] for line in actual)
                                                  for d in range(4)],
                   previous_released_capacities=others, covered_real_lines=sorted(actual),
                   combined_capacity_maximum=max(old_maxima[key], len(actual), *others))
        occurrences.append(row)
        if key[0] == 0:
            width, height = pilot["period"]
            folded = Counter(4 * ((y % height) * width + x % width) + d for x, y, d in actual)
            score = sum(weights[i] * n for i, n in folded.items())
            weighted.append({"kind": key[1], "score": [score.numerator, score.denominator],
                             "weighted_real_lines": [line for line in sorted(actual)
                                 if weights[4 * ((line[1] % height) * width + line[0] % width)
                                            + line[2]]], "folded_multiplicities": dict(folded)})
    geometries = []
    for geometry in prior["geometries"]:
        rows = [o for o in occurrences if o["geometry_index"] == geometry["geometry_index"]]
        total = sum(o["combined_capacity_maximum"] for o in rows)
        denominator = 96 * len(rows)
        bound = Fraction(total, denominator)
        geometries.append({"geometry_index": geometry["geometry_index"], "name": rows[0]["name"],
                           "new_capacities": [o["total"] for o in rows], "capacity_sum": total,
                           "density_denominator": denominator,
                           "simple_density_upper_bound": [bound.numerator, bound.denominator]})
    report = {"verified_geometry": True, "release_sha256": release_sha,
              "previous_release_bindings": bindings, "catalog_sha256": catalog_sha,
              "prior_280_summary_sha256": prior_sha, "pilot_sha256": pilot_sha,
              "targets": release["targets"], "source_result": release["source_result"],
              "source_verification": release["source_verification"],
              "occurrences": occurrences, "geometries": geometries,
              "histogram": dict(sorted(Counter(o["total"] for o in occurrences).items())),
              "geometry0_old_33_line_weights": weighted,
              "all_releases_full_proof_replay_reused_from_bound_sources": True,
              "combined_declared_policy_count": prior["policy_count"] + len(all_releases),
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "scope": ("Fixed declared targets on 212 exact physical blocks; simple total bounds "
                        "retain multiplicity; no achievable finite coverage is asserted.")}
    if read(args.release)[1] != release_sha:
        raise ValueError("release changed during audit")
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"path": str(args.output), "sha256": read(args.output)[1],
                      "histogram": report["histogram"],
                      "weighted_scores": [w["score"] for w in weighted],
                      "maximum": max(o["total"] for o in occurrences)}))


if __name__ == "__main__":
    main()
