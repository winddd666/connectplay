"""Export complete real intersection candidates and capacity-88 safe seeds for synthesis."""

import hashlib
import json
from collections import defaultdict
from pathlib import Path


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    project = Path(__file__).resolve().parents[1]
    root = project / "certificates/defense-policy-capacity-v1"
    artifacts = root / "downloaded"
    independent = root / "independent-intersection-verification.json"
    proof = json.loads(independent.read_text())
    summary = json.loads((artifacts / "capacity-summary.json").read_text())
    if not proof["verified"] or proof["capacity_summary_sha256"] != (
            digest(artifacts / "capacity-summary.json")):
        raise ValueError("complete intersection universe has not passed independent verification")
    scalar = json.loads((artifacts / "policy-targets.json").read_text())
    policies = scalar["policies"]
    universes, identities, occurrences = [], {}, []
    for geometry in summary["geometries"]:
        path = artifacts / geometry["path"]
        if digest(path) != geometry["sha256"]:
            raise ValueError("verified physical geometry audit changed")
        record = json.loads(path.read_text())
        for kind in record["kinds"]:
            masks = defaultdict(list)
            for line in kind["lines"]:
                if line["intersection_mask"].bit_count() >= 2:
                    masks[line["intersection_mask"]].append(line)
            candidates = []
            for mask in sorted(masks, key=lambda value: (value.bit_count(), value)):
                lines = masks[mask]
                counts = [sum(line["direction_index"] == direction for line in lines)
                          for direction in range(4)]
                candidates.append({"mask": mask, "cell_count": mask.bit_count(),
                                   "line_multiplicity": len(lines), "by_direction": counts})
            identity = tuple((c["mask"], *c["by_direction"]) for c in candidates)
            if identity not in identities:
                number = len(universes)
                identities[identity] = number
                maximum_indices = kind["maximizing_policy_indices"]
                initial = min(maximum_indices, key=lambda i: (len(policies[i]["targets"]), i))
                universes.append({
                    "universe_index": number,
                    "identity_sha256": hashlib.sha256(json.dumps(
                        identity, separators=(",", ":")).encode()).hexdigest(),
                    "candidates": candidates,
                    "candidate_protects_intersection_indices": [
                        [j for j, line in enumerate(candidates) if (
                            candidate["mask"] & line["mask"]) == candidate["mask"]]
                        for candidate in candidates],
                    "current_maximum_capacity": kind["maximum_total"],
                    "all_maximizing_combined_policy_indices": maximum_indices,
                    "initial_policy": {"combined_policy_index": initial, **policies[initial],
                                       "physical_capacity": kind["policies"][initial]},
                    "occurrence_indices": []})
            number = identities[identity]
            universe = universes[number]
            if universe["current_maximum_capacity"] != kind["maximum_total"]:
                raise ValueError("equal candidate weights produced different policy capacity")
            occurrence = {
                "geometry_index": geometry["geometry_index"], "name": geometry["name"],
                "kind": kind["kind"], "tile": kind["tile"], "cells": kind["cells"],
                "tiling": record["tiling"], "parent_sha256": geometry["parent_sha256"],
                "parent_path": f"/home/amax/xzq/connectplay-policy-capacity-v1-20260906/"
                               f"inputs/geometries/parent-{geometry['geometry_index']:03d}.json.gz",
                "physical_audit_path": str(path.relative_to(project)),
                "physical_audit_sha256": geometry["sha256"], "universe_index": number,
                "lines_by_intersection": [{"mask": c["mask"], "real_lines": [
                    {"start": line["start"], "direction": line["direction"]}
                    for line in masks[c["mask"]]]} for c in candidates]}
            universe["occurrence_indices"].append(len(occurrences))
            occurrences.append(occurrence)
    result = {"schema": "connectplay-capacity-target-universe-v1", "size": 24, "k": 7,
              "directions": [[1, 0], [0, 1], [1, 1], [1, -1]],
              "capacity_threshold_to_beat_old_library": 89,
              "capacity_density_denominator_per_block": 96,
              "capacity_required_on_average_for_full_coverage": 96,
              "objective": "Sum over distinct full physical line intersections of multiplicity "
                           "times OR(selected target is a subset of that intersection)",
              "completeness": "All real seven-lines meeting at least two cells of one actual "
                              "block; independently reconstructed from every unordered cell pair",
              "universe_equivalence": "Exact local target masks and four-direction line "
                                      "multiplicities; every physical occurrence remains listed",
              "independent_verification_sha256": digest(independent),
              "policy_targets_sha256": digest(artifacts / "policy-targets.json"),
              "capacity_summary_sha256": digest(artifacts / "capacity-summary.json"),
              "proof_replay_bindings": scalar["proof_replay_bindings"],
              "universes": universes, "physical_occurrences": occurrences}
    output = root / "capacity-target-universes.json"
    with output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"path": str(output), "sha256": digest(output),
                      "unique_universes": len(universes), "physical_occurrences": len(occurrences),
                      "candidate_counts": [len(u["candidates"]) for u in universes]}))


if __name__ == "__main__":
    main()
