"""Combine two terminal proofs with reflection orbits for all uniform corners."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from connectplay.immutable_records import write_record


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upper_acceptance", type=Path)
    parser.add_argument("left_acceptance", type=Path)
    parser.add_argument("reflection_audit", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    upper = load(args.upper_acceptance)
    left = load(args.left_acceptance)
    symmetry = load(args.reflection_audit)
    if (
        upper.get("verified") is not True
        or upper.get("outcome") != "unsafe"
        or upper.get("scope") != "width-11 uniform-upper fixed periodic local model only"
        or left.get("verified") is not True
        or left.get("status") != "unsafe"
        or symmetry.get("verified") is not True
        or symmetry.get("audit", {}).get("width") != 11
    ):
        raise ValueError("input acceptance differs")
    mappings = symmetry["audit"]["reflection_mappings"]
    if (
        mappings["vertical_reflection"]["upper"] != "lower"
        or mappings["horizontal_reflection"]["left"] != "right"
        or symmetry["audit"].get("reflection_orbits")
        != [["lower", "upper"], ["left", "right"]]
    ):
        raise ValueError("reflection transfer differs")
    report = {
        "schema": "connectplay-strip-corner-uniform-width11-closure-v1",
        "created_utc": datetime.now(UTC).isoformat(),
        "verified": True,
        "width": 11,
        "direct_terminal_exclusions": {
            "upper": digest(args.upper_acceptance),
            "left": digest(args.left_acceptance),
        },
        "reflection_audit_sha256": digest(args.reflection_audit),
        "transferred_exclusions": {
            "lower": {
                "source": "upper",
                "map": "vertical_reflection: (x,y) -> (x,3-y)",
            },
            "right": {
                "source": "left",
                "map": "horizontal_reflection: (x,y) -> (10-x,y)",
            },
        },
        "outcomes": {corner: "unsafe" for corner in ("upper", "lower", "left", "right")},
        "conclusion": (
            "All four uniform corner assignments in the width-11 by 4 fixed "
            "rectangular periodic local family are excluded."
        ),
        "boundary": (
            "This closes the four uniform corner choices only. Nonuniform periodic "
            "corner patterns, other target assignments, and global adaptive defenses remain open."
        ),
        "auditor_sha256": digest(Path(__file__)),
    }
    print(json.dumps({"sha256": write_record(args.output, report)}))


if __name__ == "__main__":
    main()
