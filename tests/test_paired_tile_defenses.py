import pytest

from tools.run_paired_tile_diagonal_case import build_seed_result
from tools.screen_paired_tile_defenses import (
    TranslationTiling,
    paired_tiling,
    residue,
    solve_skeleton,
)
from tools.screen_paired_tile_diagonal_coset import diagonal_paired_tiling

CELLS = tuple((x, y) for x in range(2) for y in range(6))


@pytest.mark.parametrize(
    ("axis", "expected_shift", "expected_lattice"),
    [(0, (2, 0), (4, 0, 6)), (1, (0, 6), (2, 0, 12))],
)
def test_paired_tiling_is_an_index24_transversal_with_96_rooted_lines(
    axis, expected_shift, expected_lattice
):
    tiling, shift = paired_tiling(CELLS, (2, 0, 6), axis)
    assert shift == expected_shift
    assert tiling.lattice == expected_lattice
    assert len(tiling.cells) == 24
    assert len({residue(point, tiling.lattice) for point in tiling.cells}) == 24
    assert len(tiling.intersection_classes(7)) == 96
    assert TranslationTiling.from_dict(
        {
            "cells": [list(point) for point in tiling.cells],
            "lattice": list(tiling.lattice),
            "kind_period": [1, 1],
        }
    ) == tiling


def test_pair_skeleton_distinguishes_shared_and_disjoint_protected_pairs():
    excluded = solve_skeleton([((0, 3),), ((0, 5),)])
    assert excluded["status"] == "pair_skeleton_unsat"
    assert excluded["unsat_core"]

    surviving = solve_skeleton([((0, 3),), ((0, 12),)])
    assert surviving["status"] == "pair_skeleton_sat"
    assert surviving["model_targets"] == [3, 12]


def test_diagonal_batch_seed_uses_diagonal_tiling_schema_only_when_needed():
    tiling, _ = diagonal_paired_tiling(CELLS, (2, 0, 6))
    assert build_seed_result({"seed_cores": []}, tiling) is None
    core = {"kind": 0, "targets": [3], "attack": [], "checked_states": 1}
    seed = build_seed_result({"seed_cores": [core]}, tiling)
    assert seed == {
        "tiling": {
            "cells": [list(point) for point in tiling.cells],
            "lattice": list(tiling.lattice),
        },
        "k": 7,
        "cores": [core],
        "window": None,
    }
    assert type(tiling).from_dict(seed["tiling"]) == tiling


def test_diagonal_paired_tiling_is_the_third_index_two_subgroup():
    tiling, shift = diagonal_paired_tiling(CELLS, (2, 0, 6))
    assert shift == (2, 0)
    assert tiling.lattice == (4, 2, 6)
    assert len(tiling.cells) == 24
    assert len({residue(point, tiling.lattice) for point in tiling.cells}) == 24
    assert len(tiling.intersection_classes(7)) == 96
