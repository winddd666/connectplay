"""Cold actual-geometry and exact Fraction replay of an extended pairing bound."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from time import monotonic

from connectplay.block_grouped import decode_tiling
from connectplay.label_transport import protected_lines
from connectplay.policy_capacity import physical_line_catalog
from connectplay.static_pairing_lp import check_dual, semantic_sha256


def read(path):
    raw = Path(path).read_bytes()
    return json.loads(gzip.decompress(raw) if str(path).endswith(".gz") else raw)


def verify_geometry(problem):
    """Use point-anchored lines and collinearity intervals, not LP assembly."""
    width, height = problem["period"]
    if problem["line_count"] != 4 * width * height or problem["size"] != 24:
        raise ValueError("invalid actual tiling period or local size")
    tiling = decode_tiling(problem["tiling"])
    if tuple(tiling.period) != (width, height) or tiling.kind_count != len(problem["kinds"]):
        raise ValueError("complete tiling has another period or kind count")
    checked = 0
    for number, kind in enumerate(problem["kinds"]):
        tile = (0, 0, number)
        cells = [list(tiling.unlocate(tile, i)) for i in range(24)]
        if cells != kind["cells"] or any(
            tiling.locate(tuple(p)) != (tile, number, i) for i, p in enumerate(cells)
        ):
            raise ValueError("actual cell labels do not round trip")
        catalog = [
            row for row in physical_line_catalog(cells) if row["intersection_mask"].bit_count() >= 2
        ]
        lines = [(*row["start"], row["direction_index"]) for row in catalog]
        if lines != list(map(tuple, kind["real_lines"])) or (
            [row["intersection_mask"] for row in catalog] != kind["line_masks"]
            or [4 * ((y % height) * width + x % width) + d for x, y, d in lines] != kind["residues"]
        ):
            raise ValueError(
                "every actual line, intersection and repeated residue must be preserved"
            )
        lookup = {line: i for i, line in enumerate(lines)}
        target_cache = {}
        for target in {t for family in problem["policy_targets"] for t in family}:
            points = protected_lines(cells, [target])
            target_cache[target] = sum(1 << lookup[line] for line in points)
        if len(kind["policy_signatures"]) != len(problem["policy_targets"]):
            raise ValueError("a declared or literal ability was omitted")
        for targets, expected in zip(
            problem["policy_targets"], kind["policy_signatures"], strict=True
        ):
            actual = 0
            for target in targets:
                actual |= target_cache[target]
            if actual != expected:
                raise ValueError("declared ability differs from its true physical line set")
            checked += 1
    return {
        "verified": True,
        "independent_actual_policy_sets": checked,
        "all_true_line_and_periodic_multiplicities_checked": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    started = monotonic()
    hashes = {
        str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (args.problem, args.result)
    }
    problem, result = read(args.problem), read(args.result)
    geometry = verify_geometry(problem)
    if result["problem_sha256"] != semantic_sha256(problem):
        raise ValueError("bound result has another complete physical problem")
    certificate = result["result"]["certificate"]
    exact = check_dual(problem, certificate) if certificate is not None else None
    for path, sha in hashes.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != sha:
            raise ValueError("input changed during independent exact replay")
    output = {
        "verified": exact is not None,
        "geometry": geometry,
        "exact_dual": exact,
        "input_files": hashes,
        "seconds": monotonic() - started,
        "unknown_is_exclusion": False,
        "positive_construction_claimed": False,
    }
    with args.output.open("x") as stream:
        json.dump(output, stream, indent=2)
        stream.write("\n")
    print(json.dumps(output))


if __name__ == "__main__":
    main()
