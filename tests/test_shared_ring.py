from collections import Counter
from fractions import Fraction

from connectplay.shared_ring import MATCHINGS, POINTS, TARGETS, first_response, locate
from tools.audit_shared_ring import (
    check_strategy,
    coverage,
    gap_levels,
    oriented_tiles,
    patch_bound,
    weighted_bound,
)


def test_hubs_and_ring():
    assert [sorted(x for pair in pairs for x in pair) for pairs in MATCHINGS] == [
        list(range(2, 8)),
        list(range(2, 8)),
    ]
    assert check_strategy() == (384, 100)
    for b in range(8):
        w, pairs = first_response(b)
        assert sorted([b, w] + [x for pair in pairs for x in pair]) == list(range(8))
        for target in TARGETS:
            assert w in target or any(set(pair) <= set(target) for pair in pairs)


def test_physical_coverage():
    assert len({(x - 2 * y) % 8 for x, y in POINTS}) == 8
    for x in range(-20, 21):
        for y in range(-20, 21):
            (a, b), i = locate(x, y)
            assert (a - 2 * b) % 8 == 0 and POINTS[i] == (x - a, y - b)
    assert coverage() == ([8, 8, 6, 8], {22: [1, 4, 16, 96, 136], 23: [2, 4, 16, 96, 136]})
    assert gap_levels() == {22: ["tight"] * 5, 23: ["tight"] * 5}


def test_both_gaps_are_real_against_the_explicit_rule():
    for x in (6, 7):
        played = set()
        boards = {}
        for j in range(7):
            point = (x + j, j)
            assert point not in played
            played.add(point)
            tile, b = locate(*point)
            if j == 6:
                break  # Seventh Black stone ends play immediately.
            if tile not in boards:
                w, boards[tile] = first_response(b)
            else:
                (w,) = [v for pair in boards[tile] if b in pair for v in pair if v != b]
            white = tile[0] + POINTS[w][0], tile[1] + POINTS[w][1]
            assert white not in played
            played.add(white)
        assert len(played) == 13


def test_two_separate_upper_bounds():
    assert weighted_bound()[1:] == (271, 9814)
    assert len(list(oriented_tiles())) == 2
    assert patch_bound() == (
        16,
        Counter({2: 146, Fraction(5, 2): 148, 3: 134, Fraction(7, 2): 52, 4: 17}),
    )
