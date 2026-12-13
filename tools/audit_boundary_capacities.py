"""Count the existing 28/30/32-cell boundary libraries using only small proof references."""

import gzip
import hashlib
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path

from connectplay.block_coverage import line_report
from connectplay.block_search import BandTiling
from connectplay.policy_capacity import policy_capacities, rational_record
from tools.check_policy_capacity_audit import DIRECTIONS, protected_lines


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, record):
    with path.open("x") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")


def periodic_footprints(tiling, policies, k):
    """Direct physical-period enumeration, separate from single-block capacity."""
    masks = [[0] * len(policies) for _ in range(tiling.column_period)]
    lines = []
    for x in range(tiling.period[0]):
        for y in range(tiling.period[1]):
            for direction, (dx, dy) in enumerate(DIRECTIONS):
                parts = {}
                for offset in range(k):
                    tile, kind, cell = tiling.locate((x + offset * dx, y + offset * dy))
                    parts[tile, kind] = parts.get((tile, kind), 0) | (1 << cell)
                row = {"start": [x, y], "direction": [dx, dy], "direction_index": direction,
                       "parts": [{"tile": list(tile), "kind": kind, "intersection_mask": mask}
                                 for (tile, kind), mask in sorted(parts.items())]}
                line_index = len(lines)
                lines.append(row)
                for kind in range(tiling.column_period):
                    for index, policy in enumerate(policies):
                        if any(part["kind"] == kind and any(
                                target & part["intersection_mask"] == target
                                for target in policy["targets"]) for part in row["parts"]):
                            masks[kind][index] |= 1 << line_index
    return masks, lines


def main():
    if not __debug__:
        raise ValueError("boundary capacity audit requires Python assertions enabled")
    project = Path(__file__).resolve().parents[1]
    source_root = project / "certificates/defense-boundary-analysis-v1/remote-results/results"
    manifest_path = source_root / "artifact-manifest.json"
    manifest = {row["path"]: row for row in json.loads(manifest_path.read_text())["files"]}
    followup_path = project / "certificates/defense-boundary-followup-v1/new-safe-targets.json"
    assert digest(followup_path) == (
        "9cc64530a6b3bfeac429ff01968208869f6f52350c3062a9c7456e8d588b878d")
    followup = json.loads(followup_path.read_text())
    assert followup["closed_source"] and followup["exit"]["remaining_members"] == 0
    output = project / "certificates/defense-boundary-capacity-v1"
    output.mkdir()
    bindings, summaries = {}, []

    def checked_read(name):
        path = source_root / name
        assert path.stat().st_size < 2 * 1024**2, "only small reference metadata may be parsed"
        sha = digest(path)
        assert sha == manifest[name]["sha256"] and path.stat().st_size == manifest[name]["bytes"]
        bindings[name] = {"path": str(path.relative_to(project)), "sha256": sha,
                          "bytes": path.stat().st_size}
        raw = path.read_bytes()
        return json.loads(gzip.decompress(raw) if raw.startswith(b"\x1f\x8b") else raw)

    for area in (28, 30, 32):
        prefix = f"area-{area}/"
        library = checked_read(prefix + "library.json.gz")
        sources = checked_read(prefix + "sources.json")
        summary = checked_read(prefix + "summary.json")
        recombined = checked_read(prefix + "recombined.json.gz")
        assert library["size"] == sources["area"] == summary["area"] == area
        assert summary["library_sha256"] == bindings[prefix + "library.json.gz"]["sha256"]
        assert summary["recombination_sha256"] == bindings[prefix + "recombined.json.gz"]["sha256"]
        tiling_data = next(iter(recombined["results"].values()))["best"]["tiling"]
        assert all(value["best"]["tiling"] == tiling_data
                   for value in recombined["results"].values())
        tiling = BandTiling.from_dict(tiling_data)
        assert tiling.size == area and tiling.signs == (1,) and tiling.column_period == 2
        policies, identities = [], {}
        for index, policy in enumerate(sources["policy_references"]):
            identity = tuple(sorted(set(policy["targets"])))
            if identity not in identities:
                identities[identity] = len(policies)
                policies.append({"targets": list(identity), "all_source_references": [],
                                 "retained_library_indices": []})
            policies[identities[identity]]["all_source_references"].append({
                "source_occurrence_index": index, "policy": policy})
        for index, policy in enumerate(library["certificates"]):
            target_index = identities[tuple(sorted(set(policy["targets"])))]
            policies[target_index]["retained_library_indices"].append(index)
        old_policy_count = len(policies)
        added_count, followup_cases = 0, []
        for case in followup["cases"]:
            if case["area"] != area:
                continue
            assert case["tiling"] == tiling_data
            verification = case["source_independent_verification"]
            assert verification["verified"] and verification["sha256"] == (
                case["source_result_sha256"])
            followup_cases.append({key: value for key, value in case.items() if key != "policies"})
            for index, policy in enumerate(case["policies"]):
                identity = tuple(sorted(set(policy["targets"])))
                if identity not in identities:
                    identities[identity] = len(policies)
                    policies.append({"targets": list(identity), "all_source_references": [],
                                     "retained_library_indices": []})
                policies[identities[identity]]["all_source_references"].append({
                    "followup_case_index": case["case_index"], "followup_policy_index": index,
                    "source_result_sha256": case["source_result_sha256"], "policy": policy})
                added_count += 1
        kinds = []
        for kind in range(2):
            tile = (kind, 0)
            cells = [tiling.unlocate(tile, index) for index in range(area)]
            assert all(tiling.locate(point) == (tile, kind, index)
                       for index, point in enumerate(cells))
            lines, capacities = policy_capacities(cells, [p["targets"] for p in policies], 7)
            keys = [(*line["start"], line["direction_index"]) for line in lines]
            assert len(keys) == len(set(keys))
            pairs = [(1 << i) | (1 << j) for i in range(area) for j in range(i + 1, area)]
            assert protected_lines(cells, pairs, 7) == {
                key for key, line in zip(keys, lines, strict=True)
                if line["intersection_mask"].bit_count() >= 2}
            for policy, saved in zip(policies, capacities, strict=True):
                expected = protected_lines(cells, policy["targets"], 7)
                signature = int(saved["covered_line_signature"], 16)
                assert expected == {key for i, key in enumerate(keys) if signature >> i & 1}
                assert saved["by_direction"] == [sum(key[2] == d for key in expected)
                                                  for d in range(4)]
                assert saved["total"] == len(expected)
            candidates = []
            multiplicity = Counter(line["intersection_mask"] for line in lines
                                   if line["intersection_mask"].bit_count() >= 2)
            for mask in sorted(multiplicity, key=lambda value: (value.bit_count(), value)):
                indices = [i for i, line in enumerate(lines) if line["intersection_mask"] == mask]
                candidates.append({"mask": mask, "line_multiplicity": multiplicity[mask],
                                   "by_direction": [sum(lines[i]["direction_index"] == d
                                                        for i in indices) for d in range(4)],
                                   "real_line_indices": indices})
            maximum = max(row["total"] for row in capacities)
            retained_maximum = max(row["total"] for policy, row in zip(
                policies, capacities, strict=True) if policy["retained_library_indices"])
            old_maximum = max(row["total"] for row in capacities[:old_policy_count])
            assert retained_maximum == old_maximum
            maximizing = [i for i, row in enumerate(capacities) if row["total"] == maximum]
            initial_index = min(maximizing, key=lambda i: min(
                r["policy"]["checked_states"] for r in policies[i]["all_source_references"]))
            kinds.append({"kind": kind, "tile": tile, "cells": cells, "lines": lines,
                          "candidate_intersections": candidates, "policies": capacities,
                          "maximum_capacity": maximum, "retained_maximum": retained_maximum,
                          "old_source_maximum": old_maximum,
                          "maximizing_policy_indices": maximizing,
                          "initial_policy_index": initial_index})
        assert [p["by_direction"] for p in kinds[0]["policies"]] == [
            p["by_direction"] for p in kinds[1]["policies"]]
        footprints, period_lines = periodic_footprints(tiling, policies, 7)
        retained = [i for i, policy in enumerate(policies) if policy["retained_library_indices"]]
        score, first, second = max(((footprints[0][i] | footprints[1][j]).bit_count(), i, j)
                                   for i in range(len(policies)) for j in range(len(policies)))
        period_check = line_report(tiling, 7, [{"kind": kind, "targets": policies[index]["targets"]}
                                              for kind, index in enumerate((first, second))])
        assert period_check["covered"] == score and period_check["total"] == len(period_lines)
        maximum, threshold = kinds[0]["maximum_capacity"], 4 * area * 11 // 12 + 1
        record = {"schema": "connectplay-boundary-capacity-audit-v1", "verified": True,
                  "area": area, "tiling": tiling_data, "k": 7,
                  "source_policy_occurrences": len(sources["policy_references"]),
                  "followup_policy_occurrences": added_count,
                  "old_complete_target_families": old_policy_count,
                  "complete_target_families": len(policies), "retained_policies": len(retained),
                  "policies": policies, "kinds": kinds,
                  "best_known_safe_single_block_capacity": maximum,
                  "known_library_union_bound": rational_record(Fraction(maximum, 4 * area)),
                  "capacity_threshold_to_beat_eleven_twelfths": threshold,
                  "capacity_gap_to_threshold": threshold - maximum,
                  "full_coverage_required_average_capacity": 4 * area,
                  "candidate_mask_count": len(kinds[0]["candidate_intersections"]),
                  "candidate_mask_size_histogram": dict(Counter(
                      row["mask"].bit_count() for row in kinds[0]["candidate_intersections"])),
                  "distinct_real_lines_meeting_at_least_two_cells": sum(
                      row["line_multiplicity"] for row in kinds[0]["candidate_intersections"]),
                  "known_unconstrained_two_kind_library_lower_bound": {
                      "covered": score, "total": len(period_lines),
                      "policy_indices": [first, second],
                      "coverage_signature": hex(footprints[0][first] | footprints[1][second]),
                      "all_assignments_counted": len(policies) ** 2,
                      "proof_basis": "Previously independently replayed source references and "
                                     "the hash-bound completed followup safe snapshot"},
                  "source_replay_reports": library["independent_replay_reports"],
                  "source_recovery_sha256": sources["recovery_sha256"],
                  "followup_source_cases": followup_cases,
                  "followup_snapshot_sha256": digest(followup_path),
                  "source_bindings": {key: value for key, value in bindings.items()
                                      if key.startswith(prefix)},
                  "large_proofs_loaded_or_replayed": False,
                  "scope": "Known declared target families on these physical boundary blocks. "
                           "This library bound does not bound all safe target families."}
        path = output / f"area-{area}.json"
        write_new(path, record)
        row = {key: record[key] for key in (
            "area", "source_policy_occurrences", "followup_policy_occurrences",
            "old_complete_target_families", "complete_target_families", "retained_policies",
            "best_known_safe_single_block_capacity", "known_library_union_bound",
            "capacity_threshold_to_beat_eleven_twelfths", "capacity_gap_to_threshold",
            "candidate_mask_count", "candidate_mask_size_histogram",
            "distinct_real_lines_meeting_at_least_two_cells",
            "known_unconstrained_two_kind_library_lower_bound")}
        row.update(path=str(path.relative_to(project)), sha256=digest(path))
        summaries.append(row)
    report = {"verified": True, "areas": summaries, "large_proofs_loaded_or_replayed": False,
              "source_artifact_manifest_sha256": digest(manifest_path),
              "followup_safe_snapshot_sha256": digest(followup_path),
              "independent_geometry_method": "Target point collinearity and exact allowable "
                  "line-start intervals, plus every unordered cell pair for candidate completeness",
              "recommended_order": [28, 32, 30],
              "reason": "28 and 32 both need 1/16 more capacity density to reach the next integer "
                  "above 11/12. The 28-cell game and intersection universe are smaller. "
                  "The 24-cell capacity-89 problem remains closer, needing only one more line."}
    write_new(output / "summary.json", report)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
