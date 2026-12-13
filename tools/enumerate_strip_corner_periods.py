"""Audit periodic 2+2 corner assignments for the four-row strip reduction."""

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.strip_periodic import (
    CORNER_LABELS,
    enumerate_minimal_corner_periods,
    local_corner_orbit_key,
    strip_targets_for_corners,
    verify_periodic_strip_coverage,
)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def potential_score(size, targets):
    exponent = max(mask.bit_count() for mask in targets)
    weights = {mask: 1 << (exponent - mask.bit_count()) for mask in targets}
    total = sum(weights.values())
    incidence = max(
        sum(weight for mask, weight in weights.items() if mask & (1 << vertex))
        for vertex in range(size)
    )
    threshold = 1 << exponent
    return {
        "exponent": exponent,
        "total": total,
        "maximum_incidence": incidence,
        "maker_turn_bound": total + incidence,
        "threshold": threshold,
        "root_potential_safe": total + incidence < threshold,
    }


def encoded(period):
    return [[label for label in CORNER_LABELS if label in corners] for corners in period]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=int, default=10)
    parser.add_argument("--max-period", type=int, default=6)
    args = parser.parse_args()
    if args.output.exists() or args.max_period <= 0:
        raise ValueError("output must be new and max-period positive")

    local_classes = {}
    for bits in product_bits(len(CORNER_LABELS)):
        corners = frozenset(
            label for label, present in zip(CORNER_LABELS, bits, strict=True) if present
        )
        key = str(local_corner_orbit_key(corners))
        local_classes.setdefault(key, corners)

    period_rows = []
    for size in range(1, args.max_period + 1):
        representatives = enumerate_minimal_corner_periods(size)
        rows = []
        for period in representatives:
            coverage = verify_periodic_strip_coverage(args.width, period)
            if not coverage["complete"]:
                raise AssertionError("symbolically valid corner period failed physical coverage")
            corner_counts = [len(corners) for corners in period]
            has_known_vertical_superset = any(
                {"upper_left", "lower_left"} <= corners
                or {"upper_right", "lower_right"} <= corners
                for corners in period
            )
            uses_diagonal_class = any(
                corners in (
                    {"upper_left", "lower_right"},
                    {"upper_right", "lower_left"},
                )
                for corners in period
            )
            rows.append(
                {
                    "assignment": encoded(period),
                    "corner_counts": corner_counts,
                    "total_corner_incidences": sum(corner_counts),
                    "has_known_vertical_superset": has_known_vertical_superset,
                    "uses_diagonal_class": uses_diagonal_class,
                }
            )
        period_rows.append({"period": size, "symmetry_classes": len(rows), "classes": rows})

    local_rows = []
    for corners in sorted(local_classes.values(), key=lambda value: (len(value), sorted(value))):
        targets = strip_targets_for_corners(args.width, corners)
        local_rows.append(
            {
                "corners": encoded((corners,))[0],
                "corner_count": len(corners),
                "target_count": len(targets),
                "target_length_counts": {
                    str(length): sum(mask.bit_count() == length for mask in targets)
                    for length in sorted({mask.bit_count() for mask in targets})
                },
                "potential": potential_score(4 * args.width, targets),
            }
        )

    project = Path(__file__).resolve().parents[1]
    report = {
        "schema": "connectplay-strip-corner-period-enumeration-v1",
        "width": args.width,
        "max_period": args.max_period,
        "assignment_model": "exactly one endpoint per boundary and diagonal slope",
        "rectangle_local_symmetry_classes": len(local_rows),
        "local_classes": local_rows,
        "periods": period_rows,
        "sources": {
            name: digest(project / name)
            for name in (
                "src/connectplay/strip_defense.py",
                "src/connectplay/strip_periodic.py",
                "tools/enumerate_strip_corner_periods.py",
            )
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"output": str(args.output), "period_classes": [
        row["symmetry_classes"] for row in period_rows
    ]}))


def product_bits(length):
    for value in range(1 << length):
        yield tuple(bool(value & (1 << index)) for index in range(length))


if __name__ == "__main__":
    raise SystemExit(main())
