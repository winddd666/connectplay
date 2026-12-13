"""Exercise the bound on actual repeated line sets with differing block policies."""

import itertools
import random
from collections import Counter
from fractions import Fraction

import pytest

from connectplay.periodic_capacity import check_bound, propose_bound


def test_every_assignment_on_repeated_toy_geometries():
    rng = random.Random(771089)
    periods, lines, kinds = 3, 4, 2
    for _ in range(160):
        physical = [[sorted({(rng.randrange(-1, 2), rng.randrange(lines))
                             for _ in range(rng.randrange(1, 7))})
                     for _ in range(2)] for _ in range(kinds)]
        counts = [[dict(Counter(line for _, line in policy)) for policy in kind]
                  for kind in physical]
        weights = [Fraction(rng.randrange(5), 4) for _ in range(lines)]
        upper = Fraction(*check_bound(counts, lines, weights)["upper_bound"]) * periods
        for selection in itertools.product(range(2), repeat=kinds * periods):
            covered = set()
            for copy in range(periods):
                for kind in range(kinds):
                    policy = physical[kind][selection[copy * kinds + kind]]
                    covered.update((((copy + delta) % periods) * lines + line)
                                   for delta, line in policy)
            assert len(covered) <= upper


def test_line_deficit_certificate_and_failed_proposal_are_distinct():
    counts = [[{0: 1, 1: 1}, {0: 1, 2: 1}], [{0: 1, 1: 1}, {0: 1, 2: 1}]]
    result = propose_bound(counts, 4, 3)
    assert result["status"] == "bound_verified"
    assert Fraction(*result["certificate"]["upper_bound"]) <= 3
    # All three used lines can be covered, so a bound of two is impossible.
    impossible = propose_bound(counts, 4, 2)
    assert impossible["status"] == "unsat" and impossible["certificate"] is None


def test_multiplicity_and_exact_nonbinary_weights():
    result = check_bound([[{0: 2, 1: 1}, {1: 3}]], 3,
                         [Fraction(1, 3), Fraction(2, 3), 1])
    assert result["kind_maxima"] == [[2, 1]]
    assert result["upper_bound"] == [3, 1]
    # Two distinct actual lines of the same base class must both be charged.
    assert check_bound([[{0: 2}]], 1, [1])["upper_bound"] == [2, 1]


def test_integer_scaling_matches_independent_fractions_with_large_lcm_and_all_ties():
    rng = random.Random(11017)
    denominators = [2, 3, 5, 7, 999983, 1000003, 1000033, 1000037]
    for _ in range(80):
        weights = [Fraction(rng.randrange(d + 1), d) for d in denominators]
        counts = [[{line: rng.randrange(1, 5) for line in range(len(weights))
                    if rng.randrange(3)} for _ in range(7)] for _ in range(3)]
        for kind in counts:
            kind.append(dict(kind[0]))
            kind.append({})
        scores = [[sum((weights[line] * multiplicity for line, multiplicity in policy.items()),
                       Fraction(0)) for policy in kind] for kind in counts]
        maxima = list(map(max, scores))
        result = check_bound(counts, len(weights), weights)
        assert [Fraction(*v) for v in result["kind_maxima"]] == maxima
        assert result["maximizing_policies"] == [[i for i, value in enumerate(kind)
                                                 if value == max(kind)] for kind in scores]
        upper = len(weights) - sum(weights) + sum(maxima)
        assert Fraction(*result["upper_bound"]) == upper
        assert Fraction(*result["density_upper_bound"]) == upper / len(weights)


@pytest.mark.parametrize("counts,weights", [
    ([[{0: 1}]], [Fraction(-1, 100)]),
    ([[{0: 1}]], [Fraction(101, 100)]),
    ([[{0: 1}]], []),
    ([[{1: 1}]], [1]),
    ([[{0: 0}]], [1]),
    ([[{0: True}]], [1]),
    ([[]], [1]),
])
def test_invalid_certificate_components_are_rejected(counts, weights):
    with pytest.raises(ValueError):
        check_bound(counts, 1, weights)
