import pytest

from connectplay.strip_defense import strip_targets
from connectplay.strip_periodic import (
    assignment_from_edge_choices,
    enumerate_minimal_corner_periods,
    local_corner_orbit_key,
    reflect_x_mask,
    strip_targets_for_corners,
    verify_corner_period,
    verify_periodic_strip_coverage,
)

UPPER = frozenset(("upper_left", "upper_right"))
LOWER = frozenset(("lower_left", "lower_right"))
LEFT = frozenset(("upper_left", "lower_left"))
RIGHT = frozenset(("upper_right", "lower_right"))
DIAGONAL_A = frozenset(("upper_left", "lower_right"))
DIAGONAL_B = frozenset(("upper_right", "lower_left"))


@pytest.mark.parametrize(
    ("corner", "labels"),
    (("upper", UPPER), ("lower", LOWER), ("left", LEFT), ("right", RIGHT)),
)
def test_general_target_builder_reproduces_existing_families(corner, labels):
    for width in range(7, 17):
        assert strip_targets_for_corners(width, labels) == strip_targets(width, corner)


def test_local_corner_subsets_have_seven_rectangle_orbits():
    keys = {
        local_corner_orbit_key(
            label for index, label in enumerate(
                ("upper_left", "upper_right", "lower_left", "lower_right")
            ) if bits & (1 << index)
        )
        for bits in range(16)
    }
    assert len(keys) == 7
    assert local_corner_orbit_key(UPPER) == local_corner_orbit_key(LOWER)
    assert local_corner_orbit_key(LEFT) == local_corner_orbit_key(RIGHT)
    assert local_corner_orbit_key(DIAGONAL_A) == local_corner_orbit_key(DIAGONAL_B)
    assert len({local_corner_orbit_key(UPPER), local_corner_orbit_key(LEFT),
                local_corner_orbit_key(DIAGONAL_A)}) == 3


def test_alternating_diagonal_period_is_complete_in_physical_coordinates():
    period = (DIAGONAL_A, DIAGONAL_B)
    assert verify_corner_period(period)["complete"]
    for width in range(7, 17):
        coverage = verify_periodic_strip_coverage(width, period)
        assert coverage["complete"]
        assert coverage["covered"] == coverage["total"] == 32 * width


def test_diagonal_local_games_are_exact_horizontal_reflections():
    for width in range(7, 17):
        family_a = strip_targets_for_corners(width, DIAGONAL_A)
        family_b = strip_targets_for_corners(width, DIAGONAL_B)
        assert {reflect_x_mask(width, mask) for mask in family_a} == set(family_b)


def test_edge_choices_have_two_corner_incidences_per_block_on_average():
    for period_size in range(1, 6):
        for period in enumerate_minimal_corner_periods(period_size):
            assert verify_corner_period(period)["complete"]
            assert sum(map(len, period)) == 2 * period_size


def test_excluding_vertical_and_diagonal_pairs_leaves_only_uniform_upper_lower():
    allowed = {UPPER, LOWER}
    for period_size in range(1, 7):
        survivors = [
            period for period in enumerate_minimal_corner_periods(period_size)
            if all(corners in allowed for corners in period)
        ]
        assert all(len(set(period)) == 1 for period in survivors)


def test_symbolic_checker_rejects_a_missing_slope():
    invalid = (frozenset(("upper_left",)), frozenset(("lower_right",)))
    answer = verify_corner_period(invalid)
    assert not answer["complete"]
    assert answer["missing"]


def test_edge_choice_conversion_builds_diagonal_candidate():
    period = assignment_from_edge_choices((False, True), (True, False))
    assert period in ((DIAGONAL_A, DIAGONAL_B), (DIAGONAL_B, DIAGONAL_A))
