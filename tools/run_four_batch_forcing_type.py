"""Minimize and prove one canonical forcing type from the 48-cell batch."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import (
    canonical_incidence,
    find_forcing_tree,
    targets_from_atoms,
    verify_forcing_tree,
)


def first_tree(targets: tuple[int, ...], maximum: int = 8):
    for depth in range(1, maximum + 1):
        tree = find_forcing_tree(24, targets, depth)
        if tree is not None:
            return depth, tree
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--task-sha256", required=True)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("output must be a new file below an existing directory")
    task, task_sha = read_record(args.task.resolve(strict=True), args.task_sha256)
    if (
        task.get("schema") != "connectplay-four-batch-forcing-task-v1"
        or task_sha != args.task_sha256
        or task.get("maximum_maker_moves") != 8
        or task.get("verified_board_sizes") != [24, 36, 48]
    ):
        raise ValueError("forcing task identity differs")
    original_signature = tuple(task["atom_counts"])
    original_targets = targets_from_atoms(original_signature)
    if (
        len(original_targets) != task["target_count"]
        or canonical_incidence(original_targets) != original_signature
    ):
        raise ValueError("forcing task signature is not canonical")
    initial = first_tree(original_targets)
    if initial is None:
        result = {
            "schema": "connectplay-four-batch-forcing-result-v1",
            "task": task,
            "task_sha256": task_sha,
            "status": "no_tree_through_eight_maker_moves",
        }
    else:
        current = list(original_targets)
        removed = []
        for target in current.copy():
            smaller = tuple(item for item in current if item != target)
            if first_tree(smaller) is not None:
                current = list(smaller)
                removed.append(target)
        minimal_targets = tuple(sorted(current))
        if any(
            first_tree(
                tuple(item for item in minimal_targets if item != target)
            )
            is not None
            for target in minimal_targets
        ):
            raise ValueError("forcing family is not inclusion-minimal")
        final_signature = canonical_incidence(minimal_targets)
        abstract = targets_from_atoms(final_signature)
        canonical = first_tree(abstract)
        if canonical is None:
            raise ValueError("canonicalized family lost its forcing tree")
        depth, tree = canonical
        nodes = [
            verify_forcing_tree(size, abstract, depth, tree)
            for size in task["verified_board_sizes"]
        ]
        if len(set(nodes)) != 1:
            raise ValueError("forcing tree does not transport unchanged")
        result = {
            "schema": "connectplay-four-batch-forcing-result-v1",
            "task": task,
            "task_sha256": task_sha,
            "status": "proved",
            "original_target_count": task["target_count"],
            "removed_targets": len(removed),
            "target_count": len(abstract),
            "union_cells": sum(final_signature),
            "atom_counts": list(final_signature),
            "abstract_targets": list(abstract),
            "maker_moves": depth,
            "forcing_tree": tree,
            "forcing_tree_nodes": nodes[0],
            "verified_board_sizes": task["verified_board_sizes"],
            "single_target_deletions_without_eight_move_tree": len(abstract),
        }
    result_sha = write_record(args.output, result)
    print(
        json.dumps(
            {
                "status": result["status"],
                "target_count": result.get("target_count"),
                "maker_moves": result.get("maker_moves"),
                "result_sha256": result_sha,
                "current_tool_sha256": hashlib.sha256(
                    Path(__file__).read_bytes()
                ).hexdigest(),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
