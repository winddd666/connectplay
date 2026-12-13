"""Numerical errors cannot create a false rational exclusion."""

from fractions import Fraction

import pytest

from connectplay.periodic_capacity_highs import recover_bound


def test_rounding_is_followed_by_recomputing_real_multiplicities():
    counts = [[{0: 2, 1: 1}, {1: 3}]]
    answer = recover_bound(counts, 3, [0.333333333333, 0.666666666667, 1.0], 3)
    assert answer["meets_threshold"]
    assert Fraction(*answer["certificate"]["upper_bound"]) <= 3
    # Deliberately underestimate maxima via rounding; the real counts still
    # rule out a false bound of 2 regardless of the floating optimizer's claim.
    answer = recover_bound(counts, 3, [0.333333333333, 0.666666666667, 1.0], 2)
    assert not answer["meets_threshold"]
    assert answer["status"] == "bound_verified_above_threshold"
    assert 2 < Fraction(*answer["certificate"]["upper_bound"]) <= 3


def test_nearly_feasible_weights_do_not_bypass_exact_acceptance():
    counts = [[{0: 1}], [{0: 1}]]
    result = recover_bound(counts, 1, [1 + 1e-9], 1)
    assert result["certificate"]["upper_bound"] == [2, 1]
    assert not result["meets_threshold"]
    assert recover_bound(counts, 1, [-1e-9], 1)["meets_threshold"]


@pytest.mark.parametrize("values", [[float("nan")], [float("inf")],
                                    [-0.001], [1.001], []])
def test_invalid_floating_results_are_rejected(values):
    with pytest.raises(ValueError):
        recover_bound([[{0: 1}]], 1, values, 1)
