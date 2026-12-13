from collections import Counter, defaultdict
from itertools import product

import pytest

from connectplay.cycle_defense import cut_and_pair, cut_points
from connectplay.response_transfer import safe, strength
from tools.audit_cycle_defense import audit, verify_plan

# Three linked blocks: 012 | 3456 | 789(10). Odd local size is intentional.
POINTS = [
    (0, 0),
    (1, 1),
    (0, 1),
    (2, 1),
    (2, 0),
    (2, -1),
    (3, -2),
    (1, 0),
    (1, -2),
    (1, -1),
    (2, -2),
]
EDGES = [(0, 1), (1, 3, 2), (3, 5, 4), (5, 7, 6), (7, 9, 8), (9, 0, 10)]
TARGETS = [sum(1 << v for v in e) for e in EDGES]


def test_real_seven_windows():
    residues = {(x + 3 * y) % 11: i for i, (x, y) in enumerate(POINTS)}
    assert len(residues) == 11
    weights = Counter()
    matches = set()
    gaps = []
    for x, (dx, dy) in product(range(11), [(1, 0), (0, 1), (1, 1), (1, -1)]):
        parts = defaultdict(int)
        for j in range(7):
            u, v = x + dx * j, dy * j
            i = residues[(u + 3 * v) % 11]
            a, b = POINTS[i]
            parts[u - a, v - b] |= 1 << i
        matches.update(parts.values())
        hits = [e for e in TARGETS if any(e & p == e for p in parts.values())]
        if not hits:
            gaps.append(list(parts.values()))
        weights.update(hits)
    assert set(TARGETS) <= matches
    assert [weights[t] for t in TARGETS] == [6, 5, 5, 5, 5, 5]
    assert len(gaps) == 13
    # Apply the one-extra-window test **with** the six old obligations.
    for parts in gaps:
        scores = Counter(strength(TARGETS, (), p) for p in parts)
        assert scores["strong"] == 0 and scores["flexible"] <= 1


def test_three_block_cycle_needs_more_than_independent_transfer():
    # 0=absent, 1=transferable, 2=hard. Each link needs total weight two.
    capacities = []
    for internal, incoming, outgoing in [(3, 1, 6), (7, 1, 12), (7, 1, 12)]:
        possible = []
        for a, b in product(range(3), repeat=2):
            claims = [(incoming, a), (outgoing, b)]
            if safe(
                [internal] + [e for e, k in claims if k == 2], [e for e, k in claims if k == 1]
            ):
                possible.append(a + b)
        capacities.append(max(possible))
    assert capacities == [1, 2, 2]
    assert safe(TARGETS)
    assert cut_points(EDGES) == (0, 1)
    verify_plan(EDGES)
    white, pairs = cut_and_pair(EDGES, 4)
    assert white == 0 and (3, 5) in pairs


def test_two_rings_shared_edge_vs_shared_vertex():
    # Two triangles share one edge versus exactly one vertex.
    diamond = [(0, 1), (0, 2, 5), (2, 1, 6), (0, 3, 7), (3, 1, 8)]
    bow = [(0, 1, 5), (1, 2, 6), (2, 0, 7), (0, 3, 8), (3, 4, 9), (4, 0, 10)]
    assert cut_points(diamond) == (0, 1)
    verify_plan(diamond)
    assert cut_points(bow) == (0,)
    with pytest.raises(ValueError, match="cannot"):
        cut_and_pair(bow, 0)
    with pytest.raises(ValueError, match="private"):
        cut_points([(0, 1, 2), (2, 3)])
    assert cut_points([(0, 1), (1, 2, 4), (2, 3)]) == ()


def test_small_connected_families():
    assert audit(4) == {True: 139, False: 485}
