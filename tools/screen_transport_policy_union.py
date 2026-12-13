"""Exact finite two-kind union screen with original actual geometry reconstruction."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from time import monotonic

from connectplay.block_grouped import decode_tiling
from connectplay.policy_capacity import physical_line_catalog
from tools.run_pairing_column_generation import finite_candidate, project


def read(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw), raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path)
    parser.add_argument("extra", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    started = monotonic()
    problem, problem_raw = read(args.problem)
    extra, extra_raw = read(args.extra)
    args.output.mkdir(parents=True)
    policies = problem["policy_targets"] + [row["targets"] for row in extra["policies"]]
    tiling = decode_tiling(problem["tiling"])
    if tiling.kind_count != 2 or tiling.size != 24:
        raise ValueError("two complete actual24 blocks are required")
    counts = []
    for kind in range(2):
        cells = [tiling.unlocate((0, 0, kind), label) for label in range(24)]
        catalog = physical_line_catalog(cells, 7)
        expected = {
            (*line["start"], line["direction_index"]): line["intersection_mask"]
            for line in catalog if line["intersection_mask"].bit_count() >= 2
        }
        original = problem["kinds"][kind]
        if (
            expected
            != dict(zip(map(tuple, original["real_lines"]), original["line_masks"], strict=True))
            or list(map(tuple, original["cells"])) != cells
        ):
            raise ValueError("actual original geometry is not the bound tiling")
        projected = [project(cells, targets, tiling.period, catalog) for targets in policies]
        counts.append(projected)
    result = finite_candidate(counts)
    result.update(
        {
            "geometry_index": problem["geometry_index"],
            "base_problem_sha256": hashlib.sha256(problem_raw).hexdigest(),
            "extra_file_sha256": hashlib.sha256(extra_raw).hexdigest(),
            "base_policy_count": len(problem["policy_targets"]),
            "extra_policy_count": len(extra["policies"]),
            "literal_policy_count": len(policies),
            "selected_targets": [policies[index] for index in result["selection"]],
            "candidate_above_11_12": result["coverage"] > 11 * problem["line_count"] // 12,
            "seconds": monotonic() - started,
            "no_claim_for_larger_periods": True,
            "positive_candidate_needs_independent_full_safety_and_geometry_verification": True,
        }
    )
    for path, raw in ((args.problem, problem_raw), (args.extra, extra_raw)):
        if path.read_bytes() != raw:
            raise ValueError("original screen input changed")
    for name, raw in (("problem.json.gz", problem_raw), ("extra.json.gz", extra_raw)):
        with (args.output / name).open("xb") as stream:
            stream.write(raw)
    with (args.output / "screen.json").open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(
        json.dumps(
            {
                key: result[key]
                for key in (
                    "geometry_index",
                    "coverage",
                    "selection",
                    "literal_policy_count",
                    "frontier_sizes",
                    "candidate_above_11_12",
                    "seconds",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
