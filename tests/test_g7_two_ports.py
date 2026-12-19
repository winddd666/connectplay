from functools import cache
from itertools import combinations

from tools.g7_two_ports import PATH, TRIPLE, contexts, example, occupancy, win


@cache
def maker(lines, maker_turn):
    """Independent game tree keeping redundant targets and both turn types."""
    if not lines:
        return False
    if not all(lines):
        return True
    moves = set().union(*lines)
    if maker_turn:
        return any(maker(tuple(e - {v} for e in lines), False) for v in moves)
    return all(maker(tuple(e for e in lines if v not in e), True) for v in moves)


def outcome(game):
    return maker(
        tuple(frozenset(i for i in range(e.bit_length()) if e >> i & 1) for e in game), True
    )


def test_real_diagonals():
    good = example({4, 8, 24, 28})
    bad = example({0, 4, 8, 28, 32})
    assert occupancy(good) == occupancy(bad)
    # In the good board, bits 0,1,2,3,6,7,8 denote cells 4,28,8,24,19,9,25.
    for b, w in [(0, 1), (2, 0), (3, 1), (1, 3), (7, 0), (6, 1), (8, 1)]:
        assert not outcome(tuple(e & ~(1 << b) for e in good + PATH if not e & (1 << w)))
    for context in [PATH, TRIPLE]:
        assert not outcome(good + context)
        assert outcome(bad + context)


def test_compression():
    for game in contexts(cap=6):
        assert win(game, PATH) == win(game, TRIPLE)
    # Cross-check with the other solver, including losing and nonminimal games.
    for n in range(4):
        for game in combinations(range(1, 16), n):
            assert outcome(game + PATH) == outcome(game + TRIPLE)
