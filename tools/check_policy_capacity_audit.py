"""Independently rebuild protected real lines from each target's collinear points."""

import argparse
import gzip
import hashlib
import json
import tarfile
from fractions import Fraction
from pathlib import Path

from connectplay.block_grouped import decode_tiling

DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))
BASE_SHA256 = "e09824c0140e526226672098f8d68dccad88ae8b1ce605fbc11f0a33874dd0b2"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def protected_lines(cells, targets, k):
    """Solve all allowable start intervals for every target, then take a set union."""
    covered = set()
    for target in targets:
        points = [point for index, point in enumerate(cells) if target >> index & 1]
        if not points or target <= 0 or target >> len(cells):
            raise ValueError("invalid declared target")
        for direction, (dx, dy) in enumerate(DIRECTIONS):
            if dx == 0:
                if len({point[0] for point in points}) != 1:
                    continue
                coordinates = [point[1] for point in points]
                constant = points[0][0]
            else:
                offsets = {y - dy * x for x, y in points}
                if len(offsets) != 1:
                    continue
                coordinates = [point[0] for point in points]
                constant = offsets.pop()
            for start in range(max(coordinates) - k + 1, min(coordinates) + 1):
                x, y = (constant, start) if dx == 0 else (start, dy * start + constant)
                covered.add((x, y, direction))
    return covered


def rational(row):
    return Fraction(row["numerator"], row["denominator"])


def main():
    if not __debug__:
        raise ValueError("independent capacity checker requires assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = args.artifacts
    summary = json.loads((root / "capacity-summary.json").read_text())
    assert summary["verified"] and summary["geometry_count"] == 48
    assert digest(root / "policy-targets.json") == summary["policy_targets_sha256"]
    targets = json.loads((root / "policy-targets.json").read_text())["policies"]
    assert len(targets) == summary["policy_count"]
    base = Path(__file__).resolve().parents[1] / (
        "certificates/defense-policy-cuda-resume-amax77-v1/source.tar.gz")
    assert digest(base) == BASE_SHA256
    checked, kinds_checked, policy_vectors_checked = [], 0, 0
    with tarfile.open(base) as archive:
        geometries = json.loads(archive.extractfile("inputs/geometries.json").read())
        for number, row in enumerate(summary["geometries"]):
            assert row["geometry_index"] == number
            path = root / row["path"]
            assert digest(path) == row["sha256"]
            record = json.loads(path.read_text())
            raw_parent = archive.extractfile(
                f"inputs/geometries/parent-{number:03d}.json.gz").read()
            assert hashlib.sha256(raw_parent).hexdigest() == geometries[number]["parent_sha256"]
            parent = json.loads(gzip.decompress(raw_parent))
            assert record["tiling"] == parent["tiling"] and record["k"] == parent["k"] == 7
            assert record["parent_sha256"] == geometries[number]["parent_sha256"]
            assert record["name"] == geometries[number]["name"]
            assert record["policy_targets_sha256"] == summary["policy_targets_sha256"]
            tiling = decode_tiling(parent["tiling"])
            assert len(record["kinds"]) == tiling.kind_count
            maxima, vectors = [], []
            for kind_number, kind in enumerate(record["kinds"]):
                assert kind["kind"] == kind_number and kind["tile"] == [0, 0, kind_number]
                cells = [tiling.unlocate((0, 0, kind_number), i) for i in range(tiling.size)]
                assert cells == list(map(tuple, kind["cells"]))
                keys = [(*line["start"], line["direction_index"]) for line in kind["lines"]]
                assert len(keys) == len(set(keys))
                pair_targets = [(1 << i) | (1 << j) for i in range(len(cells))
                                for j in range(i + 1, len(cells))]
                assert protected_lines(cells, pair_targets, 7) == {
                    key for key, line in zip(keys, kind["lines"], strict=True)
                    if line["intersection_mask"].bit_count() >= 2}
                for key, line in zip(keys, kind["lines"], strict=True):
                    x, y, direction = key
                    dx, dy = DIRECTIONS[direction]
                    assert line["direction"] == [dx, dy]
                    points = {(x + offset * dx, y + offset * dy) for offset in range(7)}
                    mask = sum(1 << i for i, point in enumerate(cells) if point in points)
                    assert mask == line["intersection_mask"]
                kind_vectors = []
                for policy, saved in zip(targets, kind["policies"], strict=True):
                    expected = protected_lines(cells, policy["targets"], 7)
                    signature = int(saved["covered_line_signature"], 16)
                    actual = {key for index, key in enumerate(keys) if signature >> index & 1}
                    assert not signature >> len(keys) and actual == expected
                    counts = [sum(key[2] == direction for key in expected)
                              for direction in range(4)]
                    assert counts == saved["by_direction"] and len(expected) == saved["total"]
                    kind_vectors.append(counts)
                    policy_vectors_checked += 1
                maximum = max(map(sum, kind_vectors))
                assert maximum == kind["maximum_total"]
                assert kind["maximizing_policy_indices"] == [
                    i for i, vector in enumerate(kind_vectors) if sum(vector) == maximum]
                maxima.append(maximum)
                vectors.append(kind_vectors)
                kinds_checked += 1
            required = tiling.period[0] * tiling.period[1] * 4
            assert required == 4 * tiling.size * tiling.kind_count
            bound = min(Fraction(1), Fraction(sum(maxima), required))
            assert sum(maxima) == record["capacity_sum"]
            assert required == record["full_coverage_line_density"]
            assert bound == rational(record["union_bound"])
            witness = record["directional_witness"]
            if witness["verified"]:
                weights = list(map(rational, witness["weights"]))
                assert len(weights) == 4 and min(weights) >= 0 and sum(weights) == 1
                weighted = [max(sum(w * c for w, c in zip(weights, vector, strict=True))
                                for vector in kind) for kind in vectors]
                assert weighted == list(map(rational, witness["kind_maxima"]))
                assert sum(weighted) == rational(witness["weighted_capacity_sum"])
                assert sum(weighted) < tiling.size * tiling.kind_count
            assert record["beat_eleven_twelfths_excluded"] == (bound <= Fraction(11, 12))
            assert record["full_coverage_excluded"] == (bound < 1 or witness["verified"])
            for key, value in row.items():
                if key not in ("path", "sha256"):
                    assert record[key] == value
            checked.append({"geometry_index": number, "name": record["name"],
                            "union_bound": record["union_bound"],
                            "full_coverage_excluded": record["full_coverage_excluded"]})
    report = {"verified": True, "geometry_count": len(checked), "physical_blocks": kinds_checked,
              "independent_policy_direction_vectors": policy_vectors_checked,
              "policy_count": len(targets), "capacity_summary_sha256": digest(
                  root / "capacity-summary.json"), "policy_targets_sha256": digest(
                  root / "policy-targets.json"), "geometries": checked,
              "method": "Independent target collinearity and exact allowable line-start intervals",
              "candidate_intersection_universe_checked":
                  "All unordered cell pairs independently recover all real lines meeting >=2 cells",
              "large_proofs_replayed_locally": False}
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in report.items() if key != "geometries"}))


if __name__ == "__main__":
    main()
