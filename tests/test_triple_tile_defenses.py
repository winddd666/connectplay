import pytest

from connectplay.block_search import replay_search_certificate
from connectplay.wide_residual import FORMAT as WIDE_FORMAT
from tools.screen_paired_tile_defenses import TranslationTiling, residue
from tools.screen_triple_tile_defenses import SUBGROUPS, triple_tiling

CELLS = tuple((x, y) for x in range(2) for y in range(6))


@pytest.mark.parametrize(
    ("kernel", "expected_shift", "expected_lattice"),
    [
        ((1, 0), (2, 0), (6, 0, 6)),
        ((0, 1), (0, 6), (2, 0, 18)),
        ((1, 1), (2, 0), (6, 4, 6)),
        ((1, 2), (2, 0), (6, 2, 6)),
    ],
)
def test_triple_tiling_is_an_index36_transversal(
    kernel, expected_shift, expected_lattice
):
    tiling, shift = triple_tiling(CELLS, (2, 0, 6), kernel)
    assert shift == expected_shift
    assert tiling.lattice == expected_lattice
    assert len(tiling.cells) == 36
    assert len({residue(point, tiling.lattice) for point in tiling.cells}) == 36
    assert len(tiling.intersection_classes(7)) == 144
    assert TranslationTiling.from_dict(
        {
            "cells": [list(point) for point in tiling.cells],
            "lattice": list(tiling.lattice),
            "kind_period": [1, 1],
        }
    ) == tiling


def test_index_three_subgroups_are_the_projective_mod_three_kernels():
    kernels = {kernel for _, kernel in SUBGROUPS}
    assert kernels == {(1, 0), (0, 1), (1, 1), (1, 2)}
    for left in range(-4, 5):
        for right in range(-4, 5):
            memberships = {
                kernel
                for kernel in kernels
                if (kernel[0] * left + kernel[1] * right) % 3 == 0
            }
            if left % 3 or right % 3:
                assert len(memberships) == 1


def test_generic_search_replay_dispatches_wide_36_cell_certificates():
    target = (1 << 36) - 1
    proof = {
        "format": WIDE_FORMAT,
        "size": 36,
        "targets": [target],
        "defender": True,
        "choices": [],
    }
    assert replay_search_certificate(36, [target], proof, defender=True) == 1
