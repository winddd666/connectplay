"""Translate a binary line-weight witness and recheck every target from coordinates."""

import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path
from time import monotonic

from check_policy_capacity_audit import protected_lines

from connectplay.block_grouped import decode_tiling


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    raw = path.read_bytes()
    return json.loads(raw), digest(raw)


def write(path, record):
    with path.open("x") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capacity", type=Path, required=True)
    parser.add_argument("--witness", type=Path, required=True)
    parser.add_argument("--release", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--geometries", type=int, nargs="+")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    started = monotonic()
    source, source_sha = read(args.witness)
    certificate = source["result"]["certificate"]
    seed_width, seed_height = source["period"]
    seed_weights = [Fraction(*value) for value in certificate["weights"]]
    if (len(seed_weights) != 4 * seed_width * seed_height
            or any(value not in (0, 1) for value in seed_weights)):
        raise ValueError("this transport requires a binary geometric weight pattern")
    seed_weights = list(map(int, seed_weights))
    summary, summary_sha = read(args.capacity / "capacity-summary.json")
    library, library_sha = read(args.capacity / "policy-targets.json")
    if summary["policy_targets_sha256"] != library_sha or not summary["verified"]:
        raise ValueError("unbound source library")
    policies = [policy["targets"] for policy in library["policies"]]
    old_count = len(policies)
    releases = []
    for path in args.release:
        release, sha = read(path)
        if (release["size"] != 24
                or release["source_verification"]["full_report"]["verified"] is not True):
            raise ValueError("new target release has no complete independent replay")
        policies.append(release["targets"])
        releases.append({"path": str(path), "sha256": sha, "targets": release["targets"]})
    args.output.mkdir(parents=True)
    code = [Path(__file__), Path(__file__).parent / "check_policy_capacity_audit.py",
            Path(__file__).parents[1] / "src/connectplay/block_grouped.py"]
    bindings = {str(path): digest(path.read_bytes()) for path in code}
    write(args.output / "inputs.json", {"source_witness_sha256": source_sha,
          "capacity_summary_sha256": summary_sha, "old_library_sha256": library_sha,
          "releases": releases, "policy_count": len(policies), "source_hashes": bindings,
          "large_game_proofs_replayed": False})
    results = []
    for brief in summary["geometries"]:
        number = brief["geometry_index"]
        if args.geometries is not None and number not in args.geometries:
            continue
        began = monotonic()
        geometry, geometry_sha = read(args.capacity / brief["path"])
        if geometry_sha != brief["sha256"]:
            raise ValueError("physical geometry differs from complete audited source")
        tiling = decode_tiling(geometry["tiling"])
        width, height = tiling.period
        if width % seed_width or height % seed_height:
            raise ValueError("weight period must divide target geometry period")
        line_count = 4 * width * height
        if line_count != 96 * tiling.kind_count:
            raise ValueError("invalid actual block density")
        signatures = []
        for kind in geometry["kinds"]:
            if len(kind["policies"]) != old_count:
                raise ValueError("source signature library mismatch")
            row = [int(policy["covered_line_signature"], 16) for policy in kind["policies"]]
            for targets in policies[old_count:]:
                if any(type(target) is not int or target <= 0 or target >> 24
                       for target in targets):
                    raise ValueError("invalid new declared target")
                row.append(sum(1 << i for i, line in enumerate(kind["lines"])
                               if any(target & line["intersection_mask"] == target
                                      for target in targets)))
            signatures.append(row)
        best = None
        weight_sum = sum(seed_weights) * (width // seed_width) * (height // seed_height)
        for shift_y in range(seed_height):
            for shift_x in range(seed_width):
                maxima, winning_policies = [], []
                for kind, row in zip(geometry["kinds"], signatures, strict=True):
                    selected = 0
                    for i, line in enumerate(kind["lines"]):
                        x, y = line["start"]
                        index = 4 * (((y - shift_y) % seed_height) * seed_width
                                     + (x - shift_x) % seed_width) + line["direction_index"]
                        if seed_weights[index]:
                            selected |= 1 << i
                    scores = [(signature & selected).bit_count() for signature in row]
                    maximum = max(scores)
                    maxima.append(maximum)
                    winning_policies.append([i for i, value in enumerate(scores)
                                             if value == maximum])
                bound = line_count - weight_sum + sum(maxima)
                if best is None or bound < best["upper_bound"]:
                    best = {"translation": [shift_x, shift_y], "kind_maxima": maxima,
                            "maximizing_policies": winning_policies, "upper_bound": bound}
        # Independently reconstruct all real protected lines and their weights.
        # No candidate intersections, stored signatures or period-folded sets
        # are used to establish this final certificate.
        shift_x, shift_y = best["translation"]
        all_scores = []
        for kind in range(tiling.kind_count):
            cells = [tiling.unlocate((0, 0, kind), cell) for cell in range(24)]
            if any(tiling.locate(point) != ((0, 0, kind), kind, i)
                   for i, point in enumerate(cells)):
                raise ValueError("physical block labels do not round trip")
            scores = []
            for targets in policies:
                actual = protected_lines(cells, targets, 7)
                scores.append(sum(seed_weights[4 * (((y - shift_y) % seed_height) * seed_width
                               + (x - shift_x) % seed_width) + direction]
                                  for x, y, direction in actual))
            if max(scores) != best["kind_maxima"][kind]:
                raise ValueError("independent true-line maximum mismatch")
            if [i for i, value in enumerate(scores) if value == max(scores)] != (
                    best["maximizing_policies"][kind]):
                raise ValueError("independent maximizing policy mismatch")
            all_scores.append(scores)
        weights = [seed_weights[4 * (((y - shift_y) % seed_height) * seed_width
                                    + (x - shift_x) % seed_width) + direction]
                   for y in range(height) for x in range(width) for direction in range(4)]
        if sum(weights) != weight_sum:
            raise ValueError("transported full-cell weight sum mismatch")
        bound = line_count - sum(weights) + sum(map(max, all_scores))
        if bound != best["upper_bound"]:
            raise ValueError("exact integer bound mismatch")
        result = {"geometry_index": number, "name": geometry["name"],
                  "geometry_sha256": geometry_sha, "tiling": geometry["tiling"],
                  "period": [width, height], "line_count": line_count,
                  "seed_period": [seed_width, seed_height], "source_witness_sha256": source_sha,
                  "policy_count": len(policies), "old_library_sha256": library_sha,
                  "new_releases": releases, "weights": weights, "weight_sum": weight_sum,
                  **best, "all_policy_weighted_scores": all_scores,
                  "density_upper_bound": [Fraction(bound, line_count).numerator,
                                          Fraction(bound, line_count).denominator],
                  "beat_eleven_twelfths_excluded": 12 * bound <= 11 * line_count,
                  "independently_checked": True, "real_line_multiplicity_preserved": True,
                  "independent_policy_sets_checked": len(policies) * tiling.kind_count,
                  "seconds": monotonic() - began,
                  "scope": "Declared finite policy library on this periodic physical geometry, "
                           "arbitrary policy periods and limsup rectangular density; "
                           "not all safe local games or alternative block geometries"}
        name = f"geometry-{number:03d}.json"
        write(args.output / name, result)
        output = {"geometry_index": number, "name": result["name"], "file": name,
                  "sha256": digest((args.output / name).read_bytes()),
                  "density_upper_bound": result["density_upper_bound"],
                  "excluded": result["beat_eleven_twelfths_excluded"],
                  "seconds": result["seconds"]}
        results.append(output)
        print(json.dumps(output), flush=True)
    if any(digest(path.read_bytes()) != bindings[str(path)] for path in code):
        raise ValueError("audit source changed during execution")
    if (read(args.witness)[1] != source_sha
            or read(args.capacity / "capacity-summary.json")[1] != summary_sha
            or read(args.capacity / "policy-targets.json")[1] != library_sha
            or any(read(Path(row["path"]))[1] != row["sha256"] for row in releases)):
        raise ValueError("input evidence changed during the audit")
    write(args.output / "summary.json", {"geometries": results, "policy_count": len(policies),
          "seconds": monotonic() - started, "source_hashes": bindings,
          "claim": "Only the explicit, independently checked bound per geometry is asserted; "
                   "the set of translated witnesses is not an optimality proof for the LP"})


if __name__ == "__main__":
    main()
