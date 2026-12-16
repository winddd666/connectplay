"""Radius threshold in one finite short-duty model. No searcher needed."""

from collections import Counter
from itertools import combinations

CENTERS = [(0, 0), (1, 3), (3, -1), (4, 2), (5, 5), (7, 1)]
OFF = dict(N=(0, 1), E=(1, 0), W=(-1, 0), S=(0, -1), O=(0, 0))
LOCAL = dict(W="NOES", N="WOSE", E="NOWS", S="WONE", O="WSNE")
STREAM = "bgmpp6666r1r111111mp8p88883h558h55h558mp8p8888mp8p8888h511111511155mp8p8888"


def point(i, a):
    x, y = CENTERS[i]
    u, v = OFF[a]
    return x+u, y+v


def cells(i, h):
    return {point(i, a) for a in h}


def dist(p, q):
    return max(abs(a-b) for a, b in zip(p, q))


def targets():
    T = [cells(i, a) for i in range(6) for a in ("WOE", "SON")]
    edges = []
    for i, (x, y) in enumerate(CENTERS):
        for a, b, h, k in [(1, 3, "WN", "SE"), (-4, -2, "WN", "SE"),
                           (3, -1, "NE", "WS"), (-2, 4, "NE", "WS")]:
            if (x+a, y+b) not in CENTERS:
                continue
            j = CENTERS.index((x+a, y+b))
            e = cells(i, h) | cells(j, k)
            assert len(e) == 4
            s, t = min(e)
            assert any(e <= {(s+r, t+d*r) for r in range(7)} for d in (-1, 1))
            if h == "NE":
                edges.append((i, j))
            T.append(e)
    assert len(set(map(frozenset, T))) == len(T) == 23
    return T, edges


def defense(edges):
    # First answer, linked pair, remaining spare for each initial move.
    for b, (w, p, q, s) in LOCAL.items():
        assert set((b, w, p, q, s)) == set(OFF)
        for i in range(6):
            assert dist(point(i, b), point(i, w)) <= 3
            assert dist(point(i, p), point(i, q)) <= 3
        for f in ("WOE", "SON", "WN"):
            assert w in f or {p, q} <= set(f)
        for f, need in (("NE", "E"), ("WS", "S")):
            assert w in f or s == need
    path = [0, 2, 1, 3, 5, 4]
    assert sorted(edges) == sorted(zip(path, path[1:]))
    assert [dist(point(i, "E"), point(j, "S")) for i, j in zip(path, path[1:])] == [2, 3, 2, 2, 3]


def attack(T):
    order = [point(i, a) for i in range(6) for a in OFF]
    assert len(set(order)) == 30
    policy = iter(STREAM)
    count = Counter()
    depth = Counter()

    def visit(B, W):
        assert not B & W
        residual = {frozenset(e-B) for e in T if not e & W}
        assert all(len(e) >= 2 for e in residual)
        pairs = [p for p in residual if len(p) == 2]
        if any(dist(*p) > 2 for p in pairs):
            count["far"] += 1
            depth[len(B)+2] += 1
            return
        if any(p & q for p, q in combinations(pairs, 2)):
            count["fork"] += 1
            depth[len(B)+2] += 1
            return
        i, a = divmod(int(next(policy), 32), 5)
        assert i < 6 and a < 4 and not cells(i, OFF) & (B | W)
        x, y, z = point(i, "NEWS"[a]), point(i, "SWEN"[a]), point(i, "O")
        assert {x, y, z} in T
        count["open"] += 1
        moves = [q for q in order if q not in (B | W | {x}) and dist(q, x) <= 2]
        for w in moves+[None]:
            V = W | ({w} if w is not None else set())
            if w in (y, z):
                visit(B | {x}, V)
            else:
                # Black takes the opposite arm and threatens to complete the axis.
                assert {y, z}.isdisjoint(B | V) and dist(y, z) <= 2
                count["forced"] += 1
                visit(B | {x, y}, V | {z})

    visit(set(), set())
    assert next(policy, None) is None
    assert count == dict(open=75, forced=463, far=509, fork=30)
    assert max(depth) == 10
    print(count, sorted(depth.items()))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions.")
    T, links = targets()
    defense(links)
    attack(T)
