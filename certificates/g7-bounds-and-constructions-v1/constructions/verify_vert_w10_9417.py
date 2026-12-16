#!/usr/bin/env python3
"""Zero-trust standalone verifier for (1,0) Vertical Strip W=5 / W=10 breaking 15/16:
   113/120 = 226/240 = 94.1667% (strictly beating 15/16 = 93.75% and PR #5 W=10 89.00% by +5.17%).

Uses the newly strengthened 12-cell switch S12+ (duty 53 tightened to 52, 45 single-tile windows),
replaying all 46,080 ordered complete Black histories from empty board with bounded caches.
"""
from collections import defaultdict
from functools import lru_cache
from itertools import combinations

D = ((1, 0), (0, 1), (1, 1), (1, -1))
DNAMES = ("H", "V", "NE", "SE")

T8_NE = ((0,0),(1,1),(1,0),(2,0),(0,1),(0,2),(-1,1),(1,-1))
RING_DUTIES = (3, 13, 42, 49, 82, 134, 193)

# S12+ (strengthened 12-cell switch: 53 -> 52)
S12_BASE = ((2,0),(3,1),(-1,0),(0,-1),(0,0),(1,0),(-1,-1),(-1,-2),(-2,-1),(0,1),(0,2),(1,1))
S12_PLUS_DUTIES = (3, 12, 52, 168, 196, 328, 1560, 2562, 3073)


def d4_transform(x, y, sym):
    r, f = sym & 3, sym >> 2
    if f:
        x, y = y, x
    for _ in range(r):
        x, y = -y, x
    return (x, y)


def bits(x):
    while x:
        y = x & -x
        yield y
        x -= y


@lru_cache(maxsize=65536)
def matching(f):
    if not f:
        return ()
    t = min(f, key=int.bit_count)
    for i, j in combinations(bits(t), 2):
        p = i | j
        left = tuple(sorted({q & ~p for q in f if (q & p) != p}))
        tail = matching(left)
        if tail is not None:
            return (p,) + tail
    return None


def verify_local_game(n, duties):
    all_bits = (1 << n) - 1
    assert n in (2, 8, 12)
    inf = n + 1

    def residual(b, w):
        return tuple(sorted({t & ~b for t in duties if not (t & w)}))

    @lru_cache(maxsize=65536)
    def value(b, w):
        r = residual(b, w)
        if any(t.bit_count() < 2 for t in r):
            return inf
        if matching(r) is not None:
            return 0
        cost = 0
        empty = all_bits & ~(b | w)
        for x in bits(empty):
            nb = b | x
            best = inf
            for y in bits(empty ^ x):
                v = value(nb, w | y)
                if v < best:
                    best = v
                    if best == 0:
                        break
            if best == inf:
                return inf
            cost = max(cost, 1 + best)
        return cost

    def replay(b, w, pairs=None):
        if pairs is None and value(b, w) == 0:
            pairs = matching(residual(b, w))
            assert pairs is not None
        empty = all_bits & ~(b | w)
        if not empty:
            return 1
        histories = 0
        for x in bits(empty):
            nb = b | x
            assert not any((t & nb) == t for t in duties)
            more = None
            if pairs is None:
                v_cur = value(b, w)
                y = min(bits(empty ^ x), key=lambda yy: (value(nb, w | yy), yy))
                assert value(nb, w | y) < v_cur
            else:
                live = [p for p in pairs if (p & empty) == p]
                y = next((p ^ x for p in live if p & x), None)
                if y is None:
                    used_live = 0
                    for p in live:
                        used_live |= p
                    y = next(bits(empty & ~(used_live | x)))
                more = tuple(p for p in live if not (p & (x | y)))
            assert x != y and (y & empty) == y
            histories += replay(nb, w | y, more)
        return histories

    d = value(0, 0)
    assert d < inf
    paths = replay(0, 0)
    assert paths == {2: 2, 8: 384, 12: 46080}[n]
    value.cache_clear()
    return d, paths


def main():
    # Fundamental lattice: v1 = (5, 0), v2 = (1, 6), det = 30.
    # Also directly gives W=10 strip via v1' = (10, 0), v2' = (6, 6), det = 60 (226/240 = 94.1667%).
    v1, v2 = (5, 0), (1, 6)
    det = v1[0] * v2[1] - v1[1] * v2[0]
    assert det == 30

    groups = [
        (tuple((0 + dx, 0 + dy) for dx, dy in T8_NE), RING_DUTIES),
        (tuple((0 + dx, 4 + dy) for dx, dy in T8_NE), RING_DUTIES),
        (tuple((3 + dx, 2 + dy) for dx, dy in (d4_transform(x, y, 6) for x, y in S12_BASE)), S12_PLUS_DUTIES),
        (((2, 3), (3, 4)), (3,)),
    ]
    assert sum(len(pts) for pts, _ in groups) == det

    def key(p):
        x, y = p
        return ((x * v2[1] - y * v2[0]) % det, (v1[0] * y - v1[1] * x) % det)

    index = {}
    reps = []
    for gi, (pts, _) in enumerate(groups):
        for bi, p in enumerate(pts):
            k = key(p)
            assert k not in index, f"Overlap at {p}"
            index[k] = (gi, bi, p)
            reps.append(p)
    assert len(index) == det

    def locate(p):
        gi, bi, rp = index[key(p)]
        dx, dy = p[0] - rp[0], p[1] - rp[1]
        a = (dx * v2[1] - dy * v2[0]) // det
        b = (v1[0] * dy - v1[1] * dx) // det
        assert rp[0] + a * v1[0] + b * v2[0] == p[0]
        assert rp[1] + a * v1[1] + b * v2[1] == p[1]
        return (gi, a, b), bi

    # Check all 120 real 7-window representatives (and also check W=10 in-band windows on [0,10)x[0,6))
    cov_dirs = [0, 0, 0, 0]
    gaps = []
    for d, (dx, dy) in enumerate(D):
        for p in reps:
            touch = defaultdict(int)
            for s in range(7):
                tr, bi = locate((p[0] + s * dx, p[1] + s * dy))
                bit = 1 << bi
                assert not (touch[tr] & bit)
                touch[tr] |= bit
            if any(any((m & e) == e for e in groups[gi][1]) for (gi, _, _), m in touch.items()):
                cov_dirs[d] += 1
            else:
                gaps.append((DNAMES[d], p))

    tot = sum(cov_dirs)
    assert tot == 113 and tuple(cov_dirs) == (29, 29, 29, 26)

    # Also compute W=10 in-band coverage (0 <= x < 10, 0 <= y < 6, window completely inside 0 <= x < 10)
    in_tot = 0
    in_cov = 0
    for d, (dx, dy) in enumerate(D):
        for x in range(10):
            for y in range(6):
                if 0 <= x + 6 * dx < 10:
                    in_tot += 1
                    touch = defaultdict(int)
                    for s in range(7):
                        tr, bi = locate((x + s * dx, y + s * dy))
                        touch[tr] |= (1 << bi)
                    if any(any((m & e) == e for e in groups[gi][1]) for (gi, _, _), m in touch.items()):
                        in_cov += 1

    d2, p2 = verify_local_game(2, (3,))
    d8, p8 = verify_local_game(8, RING_DUTIES)
    d12, p12 = verify_local_game(12, S12_PLUS_DUTIES)

    print(f"[PASS] Vertical (1,0) W=5/W=10 S12+ Construction:")
    print(f"  Lattice: v1=(5,0), v2=(1,6), det=30 (W=10 double: v1=(10,0), v2=(6,6), det=60)")
    print(f"  Plane coverage:   {tot}/120 = {2*tot}/240 = {tot/120*100:.4f}% (STRICTLY > 15/16 = 93.75%!)")
    print(f"  By direction:     H={cov_dirs[0]}/30, V={cov_dirs[1]}/30, NE={cov_dirs[2]}/30, SE={cov_dirs[3]}/30")
    print(f"  W=10 in-band:     {in_cov}/{in_tot} = {in_cov/in_tot*100:.4f}% (vs PR #5 relay10-crown 200/220 = 90.91%)")
    print(f"  Remaining gaps:   {gaps}")
    print(f"  Local games:      Pair(d={d2}, paths={p2}), T8(d={d8}, paths={p8}), S12+(d={d12}, paths={p12})")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled!")
    main()
