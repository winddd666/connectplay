"""All small perfect matchings, exact line unions, and rejected false columns."""

from copy import deepcopy
from fractions import Fraction
from functools import lru_cache

import pytest

from connectplay.block_grouped import verify_defense
from connectplay.static_pairing_pricing import (
    DIRECTIONS,
    bbox_pairing_capacity,
    complete_pairing,
    digest,
    make_pairing_problem,
    model_line_catalog,
    ordinary_pairing_certificate,
    price_above_kind_max,
    price_static_pairing,
    verify_pairing_problem,
    verify_static_pairing_column,
)


def matchings(labels):
    if not labels:
        yield []
        return
    first, *remaining = labels
    for index, second in enumerate(remaining):
        rest = remaining[:index] + remaining[index + 1:]
        for tail in matchings(rest):
            yield [[first, second], *tail]


def point_start_lines(cells, k):
    """Third enumeration: put each actual point in each slot of a k-line."""
    candidates = {(x - slot * dx, y - slot * dy, direction)
                  for x, y in cells for direction, (dx, dy) in enumerate(DIRECTIONS)
                  for slot in range(k)}
    result = {}
    for x, y, direction in candidates:
        dx, dy = DIRECTIONS[direction]
        points = {(x + j * dx, y + j * dy) for j in range(k)}
        mask = sum(1 << label for label, point in enumerate(cells) if tuple(point) in points)
        if mask.bit_count() >= 2:
            result[(x, y, direction)] = mask
    return result


def check_mate_against_all_maker_choices(size, pairing):
    mates = {first: second for a, b in pairing for first, second in ((a, b), (b, a))}
    pair_masks = [(1 << a) | (1 << b) for a, b in pairing]

    @lru_cache(None)
    def explore(maker, defender):
        for move in range(size):
            if (maker | defender) >> move & 1:
                continue
            after = maker | (1 << move)
            assert not any(after & mask == mask for mask in pair_masks)
            response = mates[move]
            assert not (after | defender) >> response & 1
            explore(after, defender | (1 << response))

    explore(0, 0)


@pytest.mark.parametrize("size,expected", [(4, 3), (6, 15), (8, 105)])
def test_every_small_matching_all_real_targets_and_exact_optimizer(size, expected):
    cells = [(label % (size // 2), label // (size // 2)) for label in range(size)]
    values = [Fraction((index % 5) + 1, (2, 3, 6)[index % 3]) for index in range(16)]
    problem = make_pairing_problem(cells, (2, 2), values, Fraction(1, 6), k=3)
    independent = point_start_lines(cells, 3)
    modeled = {(x, y, d): mask for x, y, d, mask in model_line_catalog(cells, 3)}
    assert independent == modeled
    totals = []
    for pairing in matchings(list(range(size))):
        masks = [(1 << a) | (1 << b) for a, b in pairing]
        actual = {line for line, intersection in independent.items()
                  if any(mask & intersection == mask for mask in masks)}
        capacity = bbox_pairing_capacity(problem, pairing)
        assert set(map(tuple, capacity["covered_real_lines"])) == actual
        score = sum(values[4 * ((y % 2) * 2 + x % 2) + d] for x, y, d in actual)
        assert capacity["weighted_total"] == 6 * score
        assert Fraction(*capacity["rational_weighted_total"]) == score
        certificate = ordinary_pairing_certificate(size, pairing)
        assert verify_defense(size, certificate) == size * 3 // 2
        check_mate_against_all_maker_choices(size, pairing)
        totals.append(capacity["weighted_total"])
    assert len(totals) == expected
    optimum = max(totals)
    positive = price_static_pairing(cells, (2, 2), values, Fraction(optimum, 6),
                                    k=3, timeout_ms=5000)
    assert positive["status"] == "verified_new_column"
    assert positive["weighted_score"] == optimum
    assert verify_static_pairing_column(positive)["verified"]
    negative = price_static_pairing(cells, (2, 2), values, Fraction(optimum + 1, 6),
                                    k=3, timeout_ms=5000)
    assert negative["status"] == "unknown"
    assert not negative["optimality_claimed"]
    assert verify_static_pairing_column(negative)["no_exclusion_proved"]


def test_same_real_line_counted_once_but_distinct_starts_keep_multiplicity():
    cells, pairs = [(0, 0), (1, 0), (2, 0), (3, 0)], [[0, 1], [2, 3]]
    problem = make_pairing_problem(cells, (1, 1), [1, 0, 0, 0], 5, k=4)
    report = bbox_pairing_capacity(problem, pairs)
    assert report["covered_real_lines"] == [[start, 0, 0] for start in range(-2, 3)]
    assert report["total"] == report["weighted_total"] == 5
    lines = point_start_lines(cells, 4)
    assert sum(sum(mask & intersection == mask for intersection in lines.values())
               for mask in (3, 12)) == 6
    assert price_static_pairing(cells, (1, 1), [1, 0, 0, 0], 5, k=4)["weighted_score"] == 5


def test_exact_lcm_threshold_helper_and_feasible_proposal_mode():
    cells = [(0, 0), (1, 0), (0, 1), (1, 1)]
    weights = [Fraction(1, 2), Fraction(1, 3), Fraction(1, 6), 0]
    result = price_above_kind_max(cells, (1, 1), weights, Fraction(1, 3),
                                 k=3, maximize=False)
    assert result["scale"] == 6
    assert result["problem"]["integer_threshold"] == 3
    assert result["status"] == "verified_new_column"
    assert verify_static_pairing_column(result)["verified"]
    with pytest.raises(ValueError, match="not integral"):
        price_above_kind_max(cells, (1, 1), weights, Fraction(1, 5), k=3)
    with pytest.raises(ValueError, match="threshold must be integral"):
        make_pairing_problem(cells, (1, 1), weights, Fraction(1, 5), k=3)
    with pytest.raises(ValueError, match="never floats"):
        make_pairing_problem(cells, (1, 1), [0.5, 0, 0, 0], 1, k=3)


@pytest.mark.parametrize("pairing", [[[0, 1], [1, 2]], [[0, 0]], [[0, 4]], [[True, 2]]])
def test_partial_matching_rejects_bad_labels_or_overlap(pairing):
    with pytest.raises(ValueError, match="labels"):
        complete_pairing(4, pairing)


@pytest.fixture(scope="module")
def positive():
    return price_static_pairing([(0, 0), (1, 0), (2, 0), (3, 0)], (1, 1),
                                [1, 0, 0, 0], 5, k=4)


@pytest.mark.parametrize("field", ["missing_pair", "overlap", "target", "defense",
                                   "capacity", "weighted_score", "rational_score", "scale",
                                   "threshold", "integer_weights", "weights", "optimality",
                                   "upper_bound", "unknown_with_column"])
def test_false_column_is_rejected_even_with_rehashed_problem(positive, field):
    bad = deepcopy(positive)
    if field == "missing_pair":
        bad["pairing"].pop()
    elif field == "overlap":
        bad["pairing"][1][0] = bad["pairing"][0][0]
    elif field == "target":
        bad["certificate"]["targets"][0] = 5
    elif field == "defense":
        bad["certificate"]["components"][0]["certificate"]["defense"].pop()
    elif field == "capacity":
        bad["capacity"]["covered_real_lines"].pop()
    elif field == "weighted_score":
        bad["weighted_score"] += 1
    elif field == "rational_score":
        bad["rational_weighted_score"][0] += 1
    elif field == "scale":
        bad["problem"]["scale"] *= 2
        bad["scale"] *= 2
    elif field == "threshold":
        bad["problem"]["integer_threshold"] -= 1
    elif field == "integer_weights":
        bad["problem"]["integer_weights"][0] += 1
    elif field == "weights":
        bad["problem"]["weights"][0] = [1, 2]
    elif field == "optimality":
        bad["optimality_claimed"] = True
    elif field == "upper_bound":
        bad["static_pairing_upper_bound"] = 5
    else:
        bad["status"] = "unknown"
    bad["problem"]["problem_sha256"] = digest({key: value
        for key, value in bad["problem"].items() if key != "problem_sha256"})
    bad["problem_sha256"] = bad["problem"]["problem_sha256"]
    with pytest.raises(ValueError):
        verify_static_pairing_column(bad)


def test_zero_weights_and_unsat_proposals_make_no_negative_claim():
    cells = [(0, 0), (1, 0), (0, 1), (1, 1)]
    for maximize in (False, True):
        result = price_static_pairing(cells, (1, 1), [0] * 4, 1, k=3, maximize=maximize)
        assert result["status"] == "unknown"
        assert verify_pairing_problem(result["problem"])
        assert verify_static_pairing_column(result)["no_exclusion_proved"]
