"""Certify the ECP11 static-pairing obstruction and structural separators."""

from __future__ import annotations

import argparse
import hashlib
import json
from itertools import combinations
from pathlib import Path

from connectplay.immutable_records import write_record
from connectplay.strip_edge_coupled import (
    edge_coupled_pair_parts,
    edge_coupled_pair_targets,
)

SUPER_WIDTH = 22
SIZE = 88


def cells(mask: int) -> tuple[int, ...]:
    return tuple(index for index in range(SIZE) if mask & (1 << index))


def mask(values) -> int:
    return sum(1 << value for value in values)


def reflected(value: int) -> int:
    answer = 0
    for cell in cells(value):
        x, y = cell % SUPER_WIDTH, cell // SUPER_WIDTH
        answer |= 1 << (y * SUPER_WIDTH + SUPER_WIDTH - 1 - x)
    return answer


def verify_forced_chain(
    targets: tuple[int, ...], chain: list[dict], contradiction_cells: list[int]
) -> dict:
    family = set(targets)
    used = 0
    chosen: list[int] = []
    checked = []
    for number, row in enumerate(chain, 1):
        target = mask(row["target"])
        expected_pair = mask(row["forced_pair"])
        if target not in family:
            raise ValueError(f"forced-chain target {number} is absent")
        if any(pair & target == pair for pair in chosen):
            raise ValueError(f"forced-chain target {number} was already covered")
        available = target & ~used
        if available != expected_pair or available.bit_count() != 2:
            raise ValueError(f"forced-chain step {number} is not unique")
        chosen.append(expected_pair)
        used |= expected_pair
        checked.append(
            {
                "target": list(cells(target)),
                "available_before_choice": list(cells(available)),
                "forced_pair": list(cells(expected_pair)),
            }
        )
    contradiction = mask(contradiction_cells)
    if contradiction not in family:
        raise ValueError("forced-chain contradiction target is absent")
    if any(pair & contradiction == pair for pair in chosen):
        raise ValueError("contradiction target was already covered")
    available = contradiction & ~used
    if available.bit_count() != 1:
        raise ValueError("forced-chain contradiction does not have one free cell")
    return {
        "verified": True,
        "steps": checked,
        "contradiction_target": list(cells(contradiction)),
        "contradiction_available_cells": list(cells(available)),
        "conclusion": "no disjoint static pairing covers this half target family",
    }


def primal_components(targets: tuple[int, ...], deleted: frozenset[int]) -> list[list[int]]:
    live_edges = [set(cells(target)) - deleted for target in targets]
    active = set().union(*live_edges)
    neighbors = {cell: set() for cell in active}
    for edge in live_edges:
        for cell in edge:
            neighbors[cell].update(edge - {cell})
    components = []
    while active:
        todo = [min(active)]
        found = set()
        while todo:
            cell = todo.pop()
            if cell in found:
                continue
            found.add(cell)
            todo.extend(neighbors[cell] - found)
        active -= found
        components.append(sorted(found))
    return sorted(components, key=lambda part: (len(part), part))


def separates_crossings(crossings: tuple[int, ...], deleted: frozenset[int]) -> bool:
    for crossing in crossings:
        remaining = set(cells(crossing)) - deleted
        if any(cell % SUPER_WIDTH < 11 for cell in remaining) and any(
            cell % SUPER_WIDTH >= 11 for cell in remaining
        ):
            return False
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")

    targets = edge_coupled_pair_targets(11)
    parts = edge_coupled_pair_parts(11)
    left, right = parts["left"], parts["right"]
    if set(map(reflected, left)) != set(right):
        raise ValueError("ECP11 halves are not exact horizontal reflections")

    left_chain = [
        {"target": [1, 22], "forced_pair": [1, 22]},
        {"target": [22, 45, 68], "forced_pair": [45, 68]},
        {"target": [1, 23, 45, 67], "forced_pair": [23, 67]},
        {"target": [2, 23, 44], "forced_pair": [2, 44]},
        {"target": [0, 1, 2, 3], "forced_pair": [0, 3]},
    ]
    left_contradiction = [0, 22, 44, 66]
    left_proof = verify_forced_chain(left, left_chain, left_contradiction)
    right_chain = [
        {
            "target": list(cells(reflected(mask(row["target"])))),
            "forced_pair": list(cells(reflected(mask(row["forced_pair"])))),
        }
        for row in left_chain
    ]
    right_contradiction = list(cells(reflected(mask(left_contradiction))))
    right_proof = verify_forced_chain(right, right_chain, right_contradiction)

    crossing_cells = sorted(
        set().union(*(set(cells(value)) for value in parts["internal_crossings"]))
    )
    separating = []
    for count in range(len(crossing_cells) + 1):
        for candidate in combinations(crossing_cells, count):
            deleted = frozenset(candidate)
            if separates_crossings(parts["internal_crossings"], deleted):
                separating.append(deleted)
        if separating:
            break
    minimal_separators = []
    for deleted in separating:
        components = primal_components(targets, deleted)
        minimal_separators.append(
            {
                "cells": sorted(deleted),
                "coordinates": [
                    [cell % SUPER_WIDTH, cell // SUPER_WIDTH]
                    for cell in sorted(deleted)
                ],
                "component_sizes_after_all_maker_deletion": sorted(map(len, components)),
                "component_side_ranges": [
                    [
                        min(cell % SUPER_WIDTH for cell in part),
                        max(cell % SUPER_WIDTH for cell in part),
                    ]
                    for part in components
                ],
            }
        )
    root_components = primal_components(targets, frozenset())
    candidate_pairs = {
        tuple(pair)
        for target in targets
        for pair in combinations(cells(target), 2)
    }
    target_bytes = json.dumps(list(targets), separators=(",", ":")).encode()
    report = {
        "schema": "connectplay-ecp11-static-pairing-separator-v1",
        "width": 11,
        "size": SIZE,
        "target_count": len(targets),
        "targets_sha256": hashlib.sha256(target_bytes).hexdigest(),
        "parts": {name: len(values) for name, values in parts.items()},
        "static_pairing_definition": (
            "a matching of disjoint cell pairs such that every target contains a selected pair"
        ),
        "candidate_pairs_contained_in_at_least_one_target": len(candidate_pairs),
        "left_forced_chain": left_proof,
        "right_reflection": {
            "verified": True,
            **right_proof,
        },
        "global_static_pairing": {
            "status": "impossible",
            "proof": (
                "Every pair covering a left-only target lies wholly in the left half. "
                "Restricting any global matching to its left-only pairs would therefore "
                "cover all 52 left targets, contradicting the verified forced chain."
            ),
        },
        "fixed_internal_crossing_pairs": {
            "representative_options_per_crossing": 6,
            "crossings_are_cell_disjoint": not bool(
                parts["internal_crossings"][0] & parts["internal_crossings"][1]
            ),
            "representative_combinations": 36,
            "status": "all_excluded_for_static_pairing",
            "proof": (
                "Cross-half pairs cannot cover left-only targets; wholly-left fixed pairs "
                "are already included in the impossible left matching restriction."
            ),
        },
        "primal_separator": {
            "root_component_sizes": sorted(map(len, root_components)),
            "internal_crossing_cells": crossing_cells,
            "minimum_cell_separator_size": len(next(iter(separating))),
            "minimum_separators": minimal_separators,
            "fully_occupied_owner_colorings_per_separator": 16,
            "claim": (
                "After all four cells of any listed separator are occupied, each crossing "
                "is either blocked by Defender or reduced by Maker to one half, so target "
                "incidence has no cross-half edge."
            ),
        },
        "exact_reduction": {
            "status": "not_certified",
            "largest_structural_component_after_separator_occupation": max(
                size
                for row in minimal_separators
                for size in row["component_sizes_after_all_maker_deletion"]
            ),
            "boundary": (
                "The root is one connected 88-cell incidence component. A structural "
                "four-cell separator does not by itself compose two alternating games: "
                "partial separator states, move interleavings, turn parity, and neutral "
                "cells remain coupled. No existing replay rule certifies a 44+44 solve."
            ),
        },
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    sha = write_record(args.output, report)
    print(json.dumps({"output": str(args.output), "sha256": sha, "status": "verified"}))


if __name__ == "__main__":
    main()
