from functools import cache
from itertools import combinations, product
from random import Random

import pytest

from connectplay.response_transfer import forest_safe, safe, split_options, strength


def physical_safe(size, edges):
    # Full physical board, both players may play anywhere. No reduction by blocks,
    # passes, twin classes, single threats, residual targets or candidate ordering.
    @cache
    def visit(black, white):
        if any(e & black == e for e in edges):
            return False
        if all(e & white for e in edges):
            return True
        moves = [1 << i for i in range(size) if not (black | white) & (1 << i)]
        if black.bit_count() == white.bit_count():
            return all(visit(black | b, white) for b in moves)
        return any(visit(black, white | w) for w in moves)

    return visit(0, 0)


def test_every_pair_of_three_cell_blocks_one_link():
    # Every internal family without singleton edges; every nonempty projection.
    families = [s for k in range(5) for s in combinations([3, 5, 6, 7], k)]
    for left, right, x, y in product(families, families, range(1, 8), range(1, 8)):
        edges = [*left, *(e << 3 for e in right), x | (y << 3)]
        assert forest_safe([7, 56], edges) == physical_safe(6, edges)


def test_multiple_children_and_three_way_targets():
    rng = Random(931)
    for _ in range(500):
        blocks = [3, 12, 48, 192]
        edges = [b for b in blocks if rng.randrange(2)]
        # Grow a rooted tree one or two children at a time.
        parent_count = 1
        while parent_count < 4:
            stop = min(parent_count + rng.randint(1, 2), 4)
            parts = [rng.randrange(parent_count), *range(parent_count, stop)]
            edges.append(sum(rng.randint(1, 3) << (2 * i) for i in parts))
            parent_count = stop
        expected = physical_safe(8, edges)
        assert forest_safe(blocks, edges) == expected
        assert forest_safe(blocks[::-1], edges) == expected


def test_soft_is_not_a_free_reply():
    assert strength([], [], 1) == "flexible"
    assert strength([3], [], 1) == "tight"
    assert strength([], [], 3) == "strong"
    assert not safe([], [1, 1])
    assert safe([], [1, 2])
    assert not safe([3], [1])
    assert not safe([1], [])
    # On a cycle two transfers can use the very same physical response.
    edges = [5, 14, 11]
    assert physical_safe(4, edges)
    assert not list(split_options(edges, 3))
    with pytest.raises(ValueError, match="cyclic"):
        forest_safe([3, 12], edges)


def test_dg37_forced_local_reply_then_transfer():
    from connectplay.response_transfer import reply

    # The first bridge {4,8,12} is assigned to the left. The second is shared.
    family = [
        73728,
        4718592,
        273,
        546,
        1092,
        2184,
        4368,
        1118208,
        2236416,
        4472832,
        8945664,
        15,
        240,
        3840,
        61440,
        278848,
        983040,
        15728640,
    ]
    modes, ((hard, soft), (other, pending)) = next(split_options(family, 4095))
    assert modes == (0, 2)
    assert soft == ((1 << 6) | (1 << 8),)
    assert pending == ((1 << 14) | (1 << 18),)
    assert reply(hard, soft, 1 << 8) == ("play", 1 << 4)
    left = [e & ~(1 << 8) for e in hard if not e & (1 << 4)]
    assert reply(left, [1 << 6], 1 << 6) == ("transfer", 0)
    assert safe([e & ~(1 << 6) for e in left])
    for w in (14, 18):
        assert safe([e for e in other if not e & (1 << w)])
