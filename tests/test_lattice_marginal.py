from copy import deepcopy

import pytest

from connectplay.lattice_marginal import (
    marginal_system,
    raw_intersection_lines,
    solve_marginal_system,
    verify_farkas,
)

CELLS = (
    (0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2),
    (1, 3), (2, 1), (2, 2), (2, 3), (3, 2), (3, 3),
)


def test_raw_lines_retain_all_48_orbits_and_repeated_incidences():
    lines = raw_intersection_lines(CELLS, (6, 4, 2))
    assert len(lines) == 48
    assert any(not line for line in lines)


def test_exact_farkas_certificate_and_tamper_rejection():
    system = {
        "variables": (1,),
        "inequalities": (
            {"key": "lower:1", "relation": "le",
             "coefficients": ((1, -1),), "rhs": 0},
        ),
        "equations": (
            {"key": "line:0", "relation": "eq",
             "coefficients": ((1, 1),), "rhs": -1},
        ),
    }
    solved = solve_marginal_system(system)
    assert solved["status"] == "marginal_infeasible"
    assert verify_farkas(system, solved["farkas"]) < 0
    forged = deepcopy(solved["farkas"])
    forged["terms"][0]["numerator"] += 1
    with pytest.raises(ValueError, match="Farkas"):
        verify_farkas(system, forged)


def test_marginal_system_uses_upward_coverage_and_attack_rows():
    cells = (
        (0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2),
        (2, 0), (2, 1), (2, 2), (3, 0), (3, 1), (3, 2),
    )
    lines = raw_intersection_lines(cells, (4, 0, 3))
    if any(not line for line in lines):
        pytest.skip("test geometry contains a direct singleton obstruction")
    variables = sorted({mask for line in lines for mask in line})
    attack = next(([smaller, larger] for smaller in variables for larger in variables
                   if smaller != larger and smaller & larger == smaller), None)
    if attack is None:
        pytest.skip("test geometry has no nested intersection masks")
    system = marginal_system(cells, (4, 0, 3), [attack])
    keys = {row["key"] for row in system["inequalities"]}
    assert f"upward:{attack[0]}:{attack[1]}" in keys
    assert "attack:0" in keys
