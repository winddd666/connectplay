"""Cached unions must match direct whole-policy physical box enumeration."""

import random
from collections import Counter

import pytest

from connectplay.periodic_projection import project_policy_library
from tools.check_policy_capacity_audit import protected_lines


def box_lines(cells, targets, k):
    targets = [{tuple(cells[label]) for label in range(len(cells)) if mask >> label & 1}
               for mask in targets]
    found = set()
    for x in range(min(p[0] for p in cells) - k + 1, max(p[0] for p in cells) + k):
        for y in range(min(p[1] for p in cells) - k + 1, max(p[1] for p in cells) + k):
            for direction, (dx, dy) in enumerate(((1, 0), (0, 1), (1, 1), (1, -1))):
                points = {(x + j * dx, y + j * dy) for j in range(k)}
                if any(target <= points for target in targets):
                    found.add((x, y, direction))
    return found


def test_small_actual_boxes_random_targets_and_repeated_residues():
    rng = random.Random(1101788)
    repeated = 0
    for _ in range(24):
        cells = rng.sample([(x, y) for x in range(-2, 3) for y in range(-2, 3)], 8)
        targets = [sum(1 << label for label in rng.sample(range(8), rng.randrange(1, 5)))
                   for _ in range(18)]
        policies = [rng.sample(targets, rng.randrange(7)) for _ in range(12)]
        period, k = (rng.randrange(1, 4), rng.randrange(1, 4)), rng.randrange(2, 5)
        primary, independent, report = project_policy_library(
            cells, policies, period, independent_lines=protected_lines, k=k)
        assert primary == independent
        assert report["unique_targets_independently_checked"] == len({
            target for policy in policies for target in policy})
        for policy, actual in zip(policies, primary, strict=True):
            direct = dict(Counter(4 * ((y % period[1]) * period[0] + x % period[0]) + d
                                  for x, y, d in box_lines(cells, policy, k)))
            assert actual == direct
            repeated += sum(value > 1 for value in direct.values())
    assert repeated > 0


def test_disagreeing_independent_enumerator_cannot_create_a_projection():
    with pytest.raises(ValueError, match="independent target-line enumeration mismatch"):
        project_policy_library([(0, 0), (1, 0)], [[3]], (1, 1),
                               independent_lines=lambda *args: set())
