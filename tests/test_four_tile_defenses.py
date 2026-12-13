import pytest

from tools.probe_four_tile_defenses import row_key
from tools.screen_four_tile_defenses import INDEX_FOUR_HNFS, four_tile_tiling
from tools.screen_paired_tile_defenses import TranslationTiling, residue

CELLS = tuple((x, y) for x in range(2) for y in range(6))


@pytest.mark.parametrize(
    ("abstract_hnf", "expected_lattice"),
    [
        ((1, 0, 4), (2, 0, 24)),
        ((2, 0, 2), (4, 0, 12)),
        ((2, 1, 2), (4, 2, 12)),
        ((4, 0, 1), (8, 0, 6)),
        ((4, 1, 1), (8, 2, 6)),
        ((4, 2, 1), (8, 4, 6)),
        ((4, 3, 1), (8, 6, 6)),
    ],
)
def test_four_tile_tiling_is_an_index48_transversal(
    abstract_hnf, expected_lattice
):
    tiling = four_tile_tiling(CELLS, (2, 0, 6), abstract_hnf)
    assert tiling.lattice == expected_lattice
    assert len(tiling.cells) == 48
    assert len({residue(point, tiling.lattice) for point in tiling.cells}) == 48
    assert len(tiling.intersection_classes(7)) == 192
    assert TranslationTiling.from_dict(
        {
            "cells": [list(point) for point in tiling.cells],
            "lattice": list(tiling.lattice),
            "kind_period": [1, 1],
        }
    ) == tiling


def test_seven_hnfs_are_all_index_four_sublattices():
    expected = {
        (horizontal, skew, vertical)
        for horizontal in range(1, 5)
        for vertical in range(1, 5)
        if horizontal * vertical == 4
        for skew in range(horizontal)
    }
    assert set(INDEX_FOUR_HNFS) == expected
    assert len(expected) == 7


def test_four_tile_probe_key_distinguishes_all_subgroups():
    rows = [
        {
            "shape_class": 88,
            "source_lattice": [2, 0, 6],
            "abstract_index_four_hnf": list(subgroup),
        }
        for subgroup in INDEX_FOUR_HNFS
    ]
    assert len({row_key(row) for row in rows}) == 7
