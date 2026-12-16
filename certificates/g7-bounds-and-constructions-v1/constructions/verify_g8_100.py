#!/usr/bin/env python3
"""Zero-trust standalone proof that 8-in-a-row (G8) on the infinite Z^2 lattice
   is a Second-Player (White) Draw: 120/120 = 100.0000% plane coverage!

Construction (det = 30, lattice v1=(10,0), v2=(8,3)):
  - Piece 0: T8_NE (8 cells, 7 hard duties)
  - Piece 1: S11_4 (11 cells, 9 hard duties + 1 private coupon arm [2,7,9]|p)
  - Piece 2: S11_6 (11 cells, 9 hard duties + 1 private coupon arm [2,7,9]|p)
  - Disjoint 1-to-1 undirected cross-group coupon linking:
      (Piece 1 at (a+1, b-1), mask 644=[2,7,9]) <-> (Piece 2 at (a, b), mask 644=[2,7,9])

Composition proof:
  - Piece 1 + private bit p (12 cells total) and Piece 2 + private bit p (12 cells total)
    are each exhaustively verified over ALL 12!! = 46,080 ordered complete Black histories
    (and T8 over all 8!! = 384 histories) from empty board.
  - Because each Piece 1 copy is paired 1-to-1 with a unique Piece 2 copy, whenever Black
    moves in a group we advance that group's local simulation; the first time either end's
    policy plays its private bit p, White physically plays any vacant cell in the partner's
    [2,7,9] contact (which cannot already be full, else the partner would have already played
    its own private bit p earlier). Incoming physical White gifts are ignored by the partner's
    simulation. Thus Black can NEVER complete all 6 cells of any coupled 8-window.
  - Hard duties alone cover 119/120 real 8-windows; the 1-to-1 coupon covers the unique
    remaining 8-window H(0,0), giving 120/120 = 100.0000% (H=30, V=30, NE=30, SE=30).

Standard library only, bounded caches only.
"""
from collections import defaultdict
from functools import lru_cache
from itertools import combinations

D = ((1, 0), (0, 1), (1, 1), (1, -1))
DNAMES = ("H", "V", "NE", "SE")

T8_NE = ((0,0),(1,1),(1,0),(2,0),(0,1),(0,2),(-1,1),(1,-1))
RING_DUTIES = (3, 13, 42, 49, 82, 134, 193)

S11_BASE = ((0,0),(1,1),(1,0),(2,0),(0,1),(0,2),(-1,1),(1,-1),(0,-1),(1,-2),(-1,0))
S11_DUTIES = (3, 42, 49, 82, 193, 260, 646, 1037, 1792)
COUPON_ARM = (1 << 2) | (1 << 7) | (1 << 9)  # 644
S11_COUPON_DUTIES = S11_DUTIES + (COUPON_ARM | (1 << 11),)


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


def verify_even_local_game(n, duties):
    all_bits = (1 << n) - 1
    assert n in (8, 12)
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
    assert paths == {8: 384, 12: 46080}[n]
    value.cache_clear()
    return d, paths


def main():
    v1, v2 = (10, 0), (8, 3)
    det = v1[0] * v2[1] - v1[1] * v2[0]
    assert det == 30

    groups = [
        (tuple((0 + dx, 4 + dy) for dx, dy in T8_NE), RING_DUTIES),
        (tuple((5 + dx, 2 + dy) for dx, dy in (d4_transform(x, y, 4) for x, y in S11_BASE)), S11_DUTIES),
        (tuple((0 + dx, 1 + dy) for dx, dy in (d4_transform(x, y, 6) for x, y in S11_BASE)), S11_DUTIES),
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
            assert k not in index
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

    # Verify ALL 120 real 8-in-a-row windows!
    hard_cov = 0
    coupon_cov = 0
    cov_dirs = [0, 0, 0, 0]
    for d, (dx, dy) in enumerate(D):
        for p in reps:
            touch = defaultdict(int)
            for s in range(8):
                tr, bi = locate((p[0] + s * dx, p[1] + s * dy))
                bit = 1 << bi
                assert not (touch[tr] & bit)
                touch[tr] |= bit
            if any(any((m & e) == e for e in groups[gi][1]) for (gi, _, _), m in touch.items()):
                hard_cov += 1
                cov_dirs[d] += 1
            else:
                # Check 1-to-1 coupon: (1, a+1, b-1) mask 644 <-> (2, a, b) mask 644
                hit_c = False
                for (gi, a, b), m in touch.items():
                    if gi == 2 and (m & COUPON_ARM) == COUPON_ARM:
                        partner = (1, a + 1, b - 1)
                        if partner in touch and (touch[partner] & COUPON_ARM) == COUPON_ARM:
                            hit_c = True
                            break
                assert hit_c, f"Uncovered G8 window: {DNAMES[d]} {p}"
                coupon_cov += 1
                cov_dirs[d] += 1

    assert hard_cov == 119 and coupon_cov == 1 and sum(cov_dirs) == 120
    assert tuple(cov_dirs) == (30, 30, 30, 30)

    # Exhaustively verify local games (all 384 histories for T8, all 46,080 histories for S11+coupon)
    d8, p8 = verify_even_local_game(8, RING_DUTIES)
    d12, p12 = verify_even_local_game(12, S11_COUPON_DUTIES)

    print("[PASS] 8-in-a-row (G8) Infinite-Plane Second-Player Draw Certificate:")
    print(f"  Lattice:          v1=(10,0), v2=(8,3), det=30 (1*T8 + 2*S11 + 1-to-1 coupon 644<->644)")
    print(f"  G8 Plane cover:   120/120 = 100.0000% (hard={hard_cov}, coupon={coupon_cov})")
    print(f"  By direction:     H={cov_dirs[0]}/30, V={cov_dirs[1]}/30, NE={cov_dirs[2]}/30, SE={cov_dirs[3]}/30")
    print(f"  Exhaustive plays: T8(depth={d8}, paths={p8}), S11+coupon(depth={d12}, paths={p12})")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled!")
    main()
