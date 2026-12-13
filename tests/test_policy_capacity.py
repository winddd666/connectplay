from fractions import Fraction

from connectplay.block_grouped import GroupedTiling
from connectplay.block_search import BandTiling
from connectplay.policy_capacity import (
    audit_grouped_geometry,
    check_weight_witness,
    directional_witness,
    policy_capacities,
)


def test_real_lines_are_not_period_folded_or_target_double_counted():
    cells = [(0, 0), (1, 0), (2, 0)]
    lines, policies = policy_capacities(cells, [[3], [3, 6]], k=7)
    assert policies[0]["by_direction"] == [6, 0, 0, 0]
    assert policies[1]["by_direction"] == [7, 0, 0, 0]
    assert len({(*line["start"], *line["direction"]) for line in lines}) == len(lines)
    _, moved = policy_capacities([(x + 17, y - 21) for x, y in cells], [[3], [3, 6]])
    assert [row["by_direction"] for row in policies] == [row["by_direction"] for row in moved]


def test_rational_separator_uses_every_policy_and_exact_arithmetic():
    capacities = [[[8, 0, 0, 0], [0, 8, 0, 0]], [[8, 0, 0, 0], [0, 8, 0, 0]]]
    witness = directional_witness(capacities, area=2)
    assert witness["status"] == "rational_witness" and witness["verified"]
    weights = [Fraction(row["numerator"], row["denominator"]) for row in witness["weights"]]
    assert check_weight_witness(capacities, weights, 2)["verified"]
    assert not directional_witness([[[2, 2, 2, 2]]], 2)["verified"]


def test_one_physical_block_capacity_bounds_a_periodic_assignment():
    base = BandTiling(2, (0,), signs=(1,), phases=(0,))
    tiling = GroupedTiling(base, 2, 1, (((0, 0), (1, 0)),))
    audit = audit_grouped_geometry(tiling, [[3, 12]], k=7)
    assert audit["kinds"][0]["maximum_total"] == 8
    assert audit["union_bound"] == {"numerator": 1, "denominator": 2}
    assert audit["full_coverage_excluded"]
