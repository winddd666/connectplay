"""Window contradictions must not impose artificial periodicity or boundary coverage."""

from copy import deepcopy
from itertools import product

import pytest

pytest.importorskip("z3")

from connectplay.block_search import BandTiling, synthesize, verify_result
from connectplay.block_windows import window_intersections
from connectplay.game import DIRECTIONS
from connectplay.zetters import TARGETS


def test_window_uses_independent_blocks_and_only_complete_lines():
    tiling = BandTiling(4, (0, 1, 0, -1, 0), phases=(0, 2))
    window = (3, 3)
    expected = []
    for x, y, (dx, dy) in product(range(-20, 30), range(20), DIRECTIONS):
        located = [tiling.locate((x + i * dx, y + i * dy)) for i in range(7)]
        if any(not (0 <= tile[0] < 3 and 0 <= tile[1] < 3) for tile, _, _ in located):
            continue
        parts = {}
        for (column, band), _, cell in located:
            kind = band * 3 + column
            parts[kind] = parts.get(kind, 0) | (1 << cell)
        expected.append(tuple(sorted((kind, t) for kind, t in parts.items() if t.bit_count() > 1)))
    observed = window_intersections(tiling, 7, window)
    assert sorted(observed) == sorted(expected)
    assert {kind for line in observed for kind, _ in line} == set(range(9))


def test_small_window_cannot_inherit_period_one_exclusion():
    tiling = BandTiling(4, (0, 1, 2), shared=True)
    seed = synthesize(tiling, 7)
    assert seed["status"].startswith("excluded")
    assert not window_intersections(tiling, 7, (1, 1))
    result = synthesize(tiling, 7, window=(1, 1), seed_result=seed,
                        recursive_forks=True, structural_only=True)
    assert result["status"].startswith("unknown")
    verify_result(result)
    result["status"] = "candidate"
    result["certificates"] = []
    with pytest.raises(ValueError, match="finite window"):
        verify_result(result)


def test_known_g8_targets_cover_windows_without_periodic_strategy_equalities():
    tiling = BandTiling(4, (0, 1, 2), shared=True)
    for window in ((2, 2), (3, 4)):
        lines = window_intersections(tiling, 8, window)
        assert lines
        assert all(any(t & mask == t for _, mask in line for t in TARGETS) for line in lines)
    with pytest.raises(ValueError, match="positive"):
        window_intersections(tiling, 7, (0, 3))
    with pytest.raises(ValueError, match="positive"):
        window_intersections(tiling, 0, (3, 3))


def test_window_attack_transfer_replays_once_and_constrains_independent_blocks():
    tiling = BandTiling(4, (0, 1, 2), shared=True)
    settings = dict(window=(4, 4), triple_forks=True, centered_forks=True,
                    forcing_forks=True, recursive_forks=True, structural_only=True)
    result = synthesize(tiling, 7, **settings)
    assert result["status"] == "excluded_local_games"
    assert any(len(core["kinds"]) > 1 for core in result["cores"])
    verify_result(result)
    resumed = synthesize(tiling, 7, seed_result=result, max_rounds=0, **settings)
    assert resumed["status"] == "excluded_local_games"
    assert resumed["seed_cores"] == len(result["cores"])
    assert resumed["recursive_calls"] == 0
    verify_result(resumed)
    broken = deepcopy(result)
    broken["cores"][0]["kinds"].append(broken["cores"][0]["kind"])
    with pytest.raises(ValueError, match="invalid attack block types"):
        verify_result(broken)
    with pytest.raises(ValueError, match="window seeds require"):
        synthesize(tiling, 7, seed_result=result)
