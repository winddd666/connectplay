from fractions import Fraction
from math import lcm

import pytest

from connectplay.static_pairing_lp import check_dual, rational
from connectplay.static_pairing_lp_grid import propose_grid, propose_secondary

pytest.importorskip("scipy")


def triangle(signatures=None):
    return {
        "size": 4,
        "line_count": 3,
        "kinds": [
            {
                "line_masks": [3, 5, 6],
                "residues": [0, 1, 2],
                "policy_signatures": [0] if signatures is None else signatures,
            }
        ],
    }


def test_secondary_objective_preserves_exact_fractional_triangle_bound():
    problem = triangle()
    result = propose_secondary(problem, threshold=Fraction(3, 2), seconds=5)
    assert result["meets_threshold"]
    assert check_dual(problem, result["certificate"])["upper_bound"] == [3, 2]


@pytest.mark.parametrize("grid", [1, 24, 96, 384])
def test_common_q_grid_can_keep_fractional_local_cell_variables(grid):
    problem = triangle()
    result = propose_grid(problem, denominator=grid, threshold=Fraction(3, 2), seconds=5)
    assert result["meets_threshold"]
    checked = check_dual(problem, result["certificate"])
    assert checked["upper_bound"] == [3, 2]
    q = list(map(rational, result["certificate"]["weights"]))
    assert grid % lcm(*(value.denominator for value in q)) == 0
    assert checked["kinds"][0]["matching_relaxation_bound"] == [3, 2]


def test_unattainable_grid_threshold_does_not_become_a_proof():
    problem = triangle([7])
    result = propose_grid(problem, denominator=24, threshold=Fraction(2), seconds=5)
    assert not result["meets_threshold"]
    if result["certificate"] is not None:
        assert rational(check_dual(problem, result["certificate"])["upper_bound"]) >= 3
    assert result["numerical_proposal"]["numerical_status_is_not_a_mathematical_conclusion"]
