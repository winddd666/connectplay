"""Independent finite checks of intersection reduction and the capacity-89 model."""

import hashlib
import itertools
import json
import random
from collections import Counter
from pathlib import Path

import z3

from connectplay import local_capacity
from connectplay.block_search import LocalGame
from tools.check_policy_capacity_audit import DIRECTIONS, protected_lines


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def intersections_from_pairs(cells, k):
    pairs = [(1 << i) | (1 << j) for i in range(len(cells)) for j in range(i + 1, len(cells))]
    result = {}
    for x, y, direction in protected_lines(cells, pairs, k):
        dx, dy = DIRECTIONS[direction]
        points = {(x + offset * dx, y + offset * dy) for offset in range(k)}
        result[x, y, direction] = sum(1 << i for i, point in enumerate(cells) if point in points)
    return result


def main():
    if not __debug__:
        raise ValueError("independent semantic audit requires Python assertions enabled")
    project = Path(__file__).resolve().parents[1]
    source = Path(local_capacity.__file__)
    source_bytes = source.read_bytes()
    source_sha = hashlib.sha256(source_bytes).hexdigest()
    cells = tuple((x, y) for y in range(2) for x in range(3))
    lines = intersections_from_pairs(cells, 3)
    whole = sorted(set(lines.values()))
    arbitrary = [mask for mask in range(1, 1 << len(cells)) if mask.bit_count() >= 2]
    families = [(), *((mask,) for mask in arbitrary), *itertools.combinations(arbitrary, 2)]
    safe_old, safe_transformed, strict_examples, states = 0, 0, [], 0
    for targets in families:
        transformed = [intersection for intersection in whole
                       if any(target & intersection == target for target in targets)]
        assert protected_lines(cells, targets, 3) == protected_lines(cells, transformed, 3)
        first, second = LocalGame(6, targets, 10_000), LocalGame(6, transformed, 10_000)
        original_safe, transformed_safe = first.safe(), second.safe()
        assert not original_safe or transformed_safe
        # Every forbidden set in the transformed game contains an original target.
        assert all(any(target & intersection == target for target in targets)
                   for intersection in transformed)
        safe_old += original_safe
        safe_transformed += transformed_safe
        states += first.visited + second.visited
        if not original_safe and transformed_safe and len(strict_examples) < 3:
            strict_examples.append({"original_targets": targets,
                                    "intersection_targets": transformed,
                                    "capacity": len(protected_lines(cells, targets, 3))})
    assert strict_examples
    root = project / "certificates/defense-policy-capacity-v1"
    catalog = root / "capacity-target-universes.json"
    assert digest(catalog) == "177b0ed98e197d0fdc5352a91465cbeb0ef40f6c3235704d8ccf1da6042c4245"
    universe = json.loads(catalog.read_text())
    geometric_checks = []
    for universe_index in (0, 2):
        item = universe["universes"][universe_index]
        occurrence = universe["physical_occurrences"][item["occurrence_indices"][0]]
        actual_cells = tuple(map(tuple, occurrence["cells"]))
        independent = intersections_from_pairs(actual_cells, 7)
        exported = {}
        for group in occurrence["lines_by_intersection"]:
            for line in group["real_lines"]:
                key = (*line["start"], DIRECTIONS.index(tuple(line["direction"])))
                assert key not in exported
                exported[key] = group["mask"]
        assert independent == exported
        problem = local_capacity.make_capacity_problem(
            actual_cells, 7, 89, source={key: occurrence[key] for key in (
                "tiling", "tile", "parent_sha256", "parent_path")})
        actual = {(*line["start"], line["direction_index"]): line["intersection_mask"]
                  for line in problem["lines"]}
        assert actual == independent
        counts = Counter(independent.values())
        assert {entry["mask"]: entry["line_multiplicity"]
                for entry in item["candidates"]} == dict(counts)
        for entry in item["candidates"]:
            assert entry["by_direction"] == [sum(mask == entry["mask"] and key[2] == direction
                                                for key, mask in independent.items())
                                               for direction in range(4)]
        initial = item["initial_policy"]["targets"]
        assert len(protected_lines(actual_cells, initial, 7)) == 88
        solver, variables = local_capacity.capacity_model(problem)
        masks = list(variables)
        rng = random.Random(20260905 + universe_index)
        selections = [[], masks, [mask for mask in masks
                                 if any(target & mask == target for target in initial)]]
        for _ in range(32):
            selections.append(rng.sample(masks, rng.randrange(len(masks) + 1)))
        capacities = []
        for selected in selections:
            expected = protected_lines(actual_cells, selected, 7)
            solver.push()
            solver.add([variable == (mask in selected) for mask, variable in variables.items()])
            solver.set(timeout=1000)
            answer = solver.check()
            assert answer == (z3.sat if len(expected) >= 89 else z3.unsat)
            solver.pop()
            reported = local_capacity.capacity_report(problem, selected)
            reported_lines = {(*problem["lines"][i]["start"],
                               problem["lines"][i]["direction_index"])
                              for i in reported["covered_line_indices"]}
            assert reported_lines == expected and reported["total"] == len(expected)
            capacities.append(len(expected))
        geometric_checks.append({"universe_index": universe_index,
                                 "physical_occurrence": item["occurrence_indices"][0],
                                 "problem_sha256": problem["problem_sha256"],
                                 "candidate_masks": len(masks), "real_lines": len(independent),
                                 "fixed_selection_models_checked": len(selections),
                                 "capacities": capacities, "safe_initial_capacity": 88})
    assert digest(source) == source_sha, "reviewed model changed during semantic audit"
    result = {"verified": True, "reviewed_source": str(source.relative_to(project)),
              "reviewed_source_sha256": source_sha, "catalog_sha256": digest(catalog),
              "small_reduction": {"cells": cells, "k": 3, "arbitrary_target_masks": len(arbitrary),
                                  "whole_intersection_masks": len(whole), "families": len(families),
                                  "original_safe": safe_old, "transformed_safe": safe_transformed,
                                  "exact_game_states": states,
                                  "strict_weakening_examples": strict_examples},
              "geometry_model_checks": geometric_checks,
              "general_completeness_argument": "For any safe family T without singleton targets, "
                  "select every full physical intersection I containing some t in T. "
                  "Each new target contains an old target, so the same defense is valid. "
                  "Every previously protected line contains its own selected I, and every newly "
                  "protected line contains an old t by transitivity. The physical line sets agree.",
              "unsat_scope": "Replayed-attack UNSAT at threshold 89 excludes every safe declared "
                  "target family on these exact physical cell coordinates, via the reduction. "
                  "It does not exclude different shapes or strategies involving multiple blocks.",
              "unknown_scope": "A separate proof solver contains only independently replayed "
                  "attacks; exploration exclusions do not justify threshold_infeasible."}
    output = root / "local-model-semantics-review.json"
    with output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    with (root / "reviewed-local-capacity.py").open("xb") as stream:
        stream.write(source_bytes)
    print(json.dumps({"report": str(output), "sha256": digest(output),
                      "reviewed_source_sha256": source_sha,
                      "families": len(families), "geometry_model_checks": geometric_checks}))


if __name__ == "__main__":
    main()
