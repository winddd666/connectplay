"""Geometry-only obstructions must be real seven-lines in distinct blocks."""

import pytest

pytest.importorskip("z3")

from connectplay.block_geometry import (
    connected_row_tilings,
    singleton_witness,
    verify_witness,
)
from connectplay.block_search import BandTiling, intersections


def test_connected_row_enumeration_and_witnesses_against_coverage():
    tilings = list(connected_row_tilings(4))
    assert len(tilings) == 9
    assert len(set(tilings)) == len(tilings)
    for tiling in tilings:
        assert tiling.size == 4 and tiling.profile[0] == 0
        assert all(abs(a - b) < tiling.width
                   for a, b in zip(tiling.profile, tiling.profile[1:], strict=False))
        witness = singleton_witness(tiling)
        assert (witness is not None) == any(not line for line in intersections(tiling, 7))
        if witness is not None:
            verify_witness(tiling, witness)


def test_singleton_witness_rejects_a_line_with_multiple_cells_in_one_block():
    tiling = BandTiling(4, (0, 1, 2), shared=True)
    assert singleton_witness(tiling, 8) is None
    with pytest.raises(ValueError, match="more than once"):
        verify_witness(tiling, {"start": [0, 0], "direction": [1, 0]})
