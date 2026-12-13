from fractions import Fraction

import pytest

from connectplay.static_pairing_lp import check_dual, rational
from connectplay.static_pairing_lp_highs import propose

pytest.importorskip("scipy")


def test_actual_sparse_highs_fractional_odd_cycle_control():
    problem = {
        "size": 4,
        "line_count": 3,
        "kinds": [{"line_masks": [3, 5, 6], "residues": [0, 1, 2], "policy_signatures": [0]}],
    }
    result = propose(problem, seconds=5, threshold=Fraction(3, 2))
    assert result["status"] == "bound_verified"
    assert check_dual(problem, result["certificate"])["upper_bound"] == [3, 2]


def test_actual_lp_cannot_undercut_a_declared_policy_or_real_line_union():
    problem = {
        "size": 4,
        "line_count": 3,
        "kinds": [{"line_masks": [3, 12, 15], "residues": [0, 1, 2], "policy_signatures": [7]}],
    }
    result = propose(problem, seconds=5, threshold=Fraction(2))
    assert result["status"] == "bound_verified_above_threshold"
    assert rational(result["certificate"]["upper_bound"]) == 3
    assert result["exact_verification"]["positive_construction_claimed"] is False
