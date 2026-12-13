"""Close all exact-one-endpoint corner periods from three local exclusions."""

from __future__ import annotations

import argparse
import hashlib
import json
from itertools import combinations
from pathlib import Path

from connectplay.immutable_records import write_record
from connectplay.strip_periodic import (
    CORNER_LABELS,
    enumerate_minimal_corner_periods,
    strip_targets_for_corners,
    transform_corner_set,
    verify_periodic_strip_coverage,
)

REPRESENTATIVES = {
    "horizontal": frozenset(("upper_left", "upper_right")),
    "vertical": frozenset(("upper_left", "lower_left")),
    "diagonal": frozenset(("upper_left", "lower_right")),
}
TRANSFORMS = ("identity", "reflect_x", "reflect_y", "rotate_180")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text())


def encode(period) -> list[list[str]]:
    return [[label for label in CORNER_LABELS if label in corners] for corners in period]


def pair_source(pair: frozenset[str]) -> dict:
    matches = []
    for source, representative in REPRESENTATIVES.items():
        for transform in TRANSFORMS:
            if transform_corner_set(representative, transform) == pair:
                matches.append((source, transform))
    sources = {source for source, _ in matches}
    if len(sources) != 1:
        raise ValueError(f"two-corner orbit is not unique: {sorted(pair)}")
    source = sources.pop()
    transform = next(transform for name, transform in matches if name == source)
    return {"source": source, "transform": transform}


def dominates(width: int, larger: frozenset[str], pair: frozenset[str]) -> bool:
    """Every old win edge contains a new win edge after adding corner targets."""
    larger_targets = strip_targets_for_corners(width, larger)
    pair_targets = strip_targets_for_corners(width, pair)
    return all(any(new & old == new for new in larger_targets) for old in pair_targets)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("enumeration", type=Path)
    parser.add_argument("upper_acceptance", type=Path)
    parser.add_argument("left_acceptance", type=Path)
    parser.add_argument("diagonal_audit", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    enumeration = load(args.enumeration)
    if (
        enumeration.get("schema") != "connectplay-strip-corner-period-enumeration-v1"
        or enumeration.get("width") != 11
        or enumeration.get("max_period") != 2
        or [row.get("symmetry_classes") for row in enumeration.get("periods", [])] != [2, 5]
    ):
        raise ValueError("period enumeration identity differs")

    upper = load(args.upper_acceptance)
    left = load(args.left_acceptance)
    diagonal = load(args.diagonal_audit)
    if (
        upper.get("verified") is not True
        or upper.get("outcome") != "unsafe"
        or left.get("verified") is not True
        or left.get("status") != "unsafe"
        or diagonal.get("verified") is not True
        or diagonal.get("case", {}).get("width") != 11
        or diagonal.get("case", {}).get("corner_class") != "diagonal-a"
        or diagonal.get("case", {}).get("status") != "unsafe"
        or diagonal.get("case", {}).get("proof_checked") is not True
    ):
        raise ValueError("one of the three local unsafe acceptances differs")

    pair_orbits = {}
    for values in combinations(CORNER_LABELS, 2):
        pair = frozenset(values)
        pair_orbits["+".join(values)] = pair_source(pair)
    if {row["source"] for row in pair_orbits.values()} != set(REPRESENTATIVES):
        raise ValueError("the six pairs do not span the three accepted orbits")

    period_rows = []
    for period_size, saved in enumerate(enumeration["periods"], start=1):
        recomputed = enumerate_minimal_corner_periods(period_size)
        if [row["assignment"] for row in saved["classes"]] != [
            encode(period) for period in recomputed
        ]:
            raise ValueError(f"saved period-{period_size} representatives differ")
        for class_index, period in enumerate(recomputed):
            coverage = verify_periodic_strip_coverage(11, period)
            if not coverage["complete"] or not coverage["corner_conditions_complete"]:
                raise ValueError("period representative lacks physical coverage")
            if sum(map(len, period)) != 2 * period_size:
                raise ValueError("exact-one endpoint incidence identity failed")
            block_index = next(
                (index for index, corners in enumerate(period) if len(corners) >= 2), None
            )
            if block_index is None:
                raise ValueError("2p incidence count lacks a block with at least two corners")
            larger = period[block_index]
            pair = frozenset(next(combinations(sorted(larger), 2)))
            source = pair_source(pair)
            if not dominates(11, larger, pair):
                raise ValueError("larger local target family does not dominate its pair")
            period_rows.append(
                {
                    "period": period_size,
                    "class_index": class_index,
                    "assignment": encode(period),
                    "physical_lines_checked": coverage["total"],
                    "corner_incidences": sum(map(len, period)),
                    "unsafe_block_index": block_index,
                    "unsafe_block_corners": sorted(larger),
                    "contained_two_corner_family": sorted(pair),
                    "accepted_orbit": source,
                    "monotone_dominance_checked": True,
                }
            )

    report = {
        "schema": "connectplay-strip-corner-periodic-closure-v1",
        "verified": True,
        "width": 11,
        "assignment_model": "exactly one endpoint per boundary and diagonal slope",
        "small_period_enumeration": {
            "periods": [1, 2],
            "symmetry_classes": [2, 5],
            "translation_and_rectangle_reflection_reduced": True,
            "enumeration_sha256": digest(args.enumeration),
            "classes": period_rows,
        },
        "accepted_local_orbits": {
            "horizontal_upper": digest(args.upper_acceptance),
            "vertical_left": digest(args.left_acceptance),
            "diagonal_a": digest(args.diagonal_audit),
        },
        "all_two_corner_subsets": pair_orbits,
        "general_counting_argument": {
            "corner_targets_for_period_p": "2*p",
            "blocks": "p",
            "pigeonhole": "some block has at least two corner targets",
            "monotonicity": (
                "adding corner win targets can only help Maker; minimized target families "
                "were checked by upward-closure containment"
            ),
            "consequence": (
                "that block contains one of six two-corner families, all unsafe via the "
                "three accepted reflection orbits"
            ),
        },
        "conclusion": (
            "No finite-period exact-one-endpoint corner assignment at width 11 can "
            "produce a blockwise-independent defense."
        ),
        "boundary": (
            "This does not exclude cross-block coupled replies, different target choices, "
            "different partitions, or an unrestricted global G7 defense."
        ),
        "sources": {
            "tools/audit_strip_corner_periodic_closure.py": digest(Path(__file__)),
            "src/connectplay/strip_periodic.py": digest(
                Path(__file__).resolve().parents[1] / "src/connectplay/strip_periodic.py"
            ),
        },
    }
    print(json.dumps({"sha256": write_record(args.output, report)}))


if __name__ == "__main__":
    main()
