"""Audit reflection classes of the four uniform strip-corner assignments."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from connectplay.immutable_records import write_record
from connectplay.strip_defense import strip_targets

CORNERS = ("upper", "lower", "left", "right")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def transform(mask: int, width: int, operation: str) -> int:
    result = 0
    for index in range(4 * width):
        if not mask >> index & 1:
            continue
        x, y = index % width, index // width
        if operation == "identity":
            new_x, new_y = x, y
        elif operation == "horizontal_reflection":
            new_x, new_y = width - 1 - x, y
        elif operation == "vertical_reflection":
            new_x, new_y = x, 3 - y
        elif operation == "half_turn":
            new_x, new_y = width - 1 - x, 3 - y
        else:
            raise ValueError("unknown operation")
        result |= 1 << (new_y * width + new_x)
    return result


def cells(mask: int, width: int) -> list[list[int]]:
    return [
        [index % width, index // width]
        for index in range(4 * width)
        if mask >> index & 1
    ]


def audit(width: int) -> dict:
    families = {corner: set(strip_targets(width, corner)) for corner in CORNERS}
    operations = (
        "identity",
        "horizontal_reflection",
        "vertical_reflection",
        "half_turn",
    )
    mappings = {}
    for operation in operations:
        mappings[operation] = {}
        for corner, family in families.items():
            transformed = {transform(mask, width, operation) for mask in family}
            matches = [name for name, other in families.items() if transformed == other]
            if len(matches) != 1:
                raise ValueError(f"reflection image is not a unique family: {operation}/{corner}")
            mappings[operation][corner] = matches[0]

    expected = {
        "identity": {corner: corner for corner in CORNERS},
        "horizontal_reflection": {
            "upper": "upper", "lower": "lower", "left": "right", "right": "left"
        },
        "vertical_reflection": {
            "upper": "lower", "lower": "upper", "left": "left", "right": "right"
        },
        "half_turn": {
            "upper": "lower", "lower": "upper", "left": "right", "right": "left"
        },
    }
    if mappings != expected:
        raise ValueError("unexpected reflection action")

    differences = {}
    for first in CORNERS:
        differences[first] = {}
        for second in CORNERS:
            only_first = families[first] - families[second]
            only_second = families[second] - families[first]
            differences[first][second] = {
                "only_first": [cells(mask, width) for mask in sorted(only_first)],
                "only_second": [cells(mask, width) for mask in sorted(only_second)],
            }

    upper_orbit = sorted({mappings[operation]["upper"] for operation in operations})
    left_orbit = sorted({mappings[operation]["left"] for operation in operations})
    if upper_orbit != ["lower", "upper"] or left_orbit != ["left", "right"]:
        raise ValueError("unexpected reflection orbits")
    return {
        "width": width,
        "tile_shape": [width, 4],
        "target_counts": {corner: len(families[corner]) for corner in CORNERS},
        "reflection_mappings": mappings,
        "reflection_orbits": [upper_orbit, left_orbit],
        "pairwise_differences": differences,
        "scope": (
            "All axis-aligned Euclidean self-isometries of the width-by-4 tile "
            "that preserve its rectangular tile partition. For width != 4 these "
            "are identity, horizontal/vertical reflection, and half-turn."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=int, default=11)
    args = parser.parse_args()
    if args.width == 4:
        raise ValueError("width 4 has additional quarter-turn symmetries")
    report = {
        "schema": "connectplay-strip-corner-reflection-audit-v1",
        "created_utc": datetime.now(UTC).isoformat(),
        "verified": True,
        "audit": audit(args.width),
        "sources": {
            "tools/audit_strip_corner_symmetry.py": digest(Path(__file__)),
            "src/connectplay/strip_defense.py": digest(
                Path(__file__).resolve().parents[1] / "src/connectplay/strip_defense.py"
            ),
        },
        "conclusion": (
            "uniform upper/lower and uniform left/right are two distinct reflection "
            "orbits for the width-by-4 rectangular partition"
        ),
    }
    print(json.dumps({"sha256": write_record(args.output, report)}))


if __name__ == "__main__":
    main()
