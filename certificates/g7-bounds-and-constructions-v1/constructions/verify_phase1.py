#!/usr/bin/env python3
"""Zero-trust standalone verifier for Phase-1 ConnectPlay constructions.

No external dependencies beyond Python standard library.
Bounded caches only (no unbounded lru_cache(None)).
Verifies from raw integer coordinates:
  1. Exact lattice tiling: translates of all groups partition Z^2 with zero overlap and zero holes.
  2. Exact real 7-window coverage: every credited 7-window has a single physical group translate
     containing an entire duty (no cross-translate pseudo-coverage).
  3. Exact local Maker-Breaker play from empty board: replays ALL ordered complete Black histories
     (2 for size-2, 384 for size-8, 46,080 for size-12) against an explicit White policy.
"""
from collections import defaultdict
from functools import lru_cache
from itertools import combinations

D = ((1, 0), (0, 1), (1, 1), (1, -1))
DNAMES = ("H", "V", "NE", "SE")

T8_NE = ((0,0),(1,1),(1,0),(2,0),(0,1),(0,2),(-1,1),(1,-1))
RING_DUTIES = (3, 13, 42, 49, 82, 134, 193)

S12_BASE = ((2,0),(3,1),(-1,0),(0,-1),(0,0),(1,0),(-1,-1),(-1,-2),(-2,-1),(0,1),(0,2),(1,1))
S12_DUTIES = (3, 12, 53, 168, 196, 328, 1560, 2562, 3073)


def d4_transform(x, y, sym):
    r, f = sym & 3, sym >> 2
    if f:
        x, y = y, x
    for _ in range(r):
        x, y = -y, x
    return (x, y)


def make_tile(name, ax, ay):
    if name == "T8_NE":
        return tuple((ax + dx, ay + dy) for dx, dy in T8_NE), RING_DUTIES
    if name.startswith("S12_"):
        sym = int(name.split("_")[1])
        pts = tuple((ax + dx, ay + dy) for dx, dy in (d4_transform(x, y, sym) for x, y in S12_BASE))
        return pts, S12_DUTIES
    raise ValueError(name)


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
    """Exact minimax to static pairing + exhaustive replay of all n!! ordered Black histories."""
    all_bits = (1 << n) - 1
    assert n % 2 == 0 and n in (2, 8, 12)
    assert all(0 < e <= all_bits for e in duties)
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
            assert not any((t & nb) == t for t in duties), "Black completed a duty!"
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
    assert d < inf, f"Local game n={n} is NOT White-winning!"
    paths = replay(0, 0)
    expected = {2: 2, 8: 384, 12: 46080}[n]
    assert paths == expected, f"Expected {expected} paths, got {paths}"
    value.cache_clear()
    return d, paths


def verify_construction(name, v1, v2, groups, strip_mode, strip_w, expected_total, expected_dirs):
    det = v1[0] * v2[1] - v1[1] * v2[0]
    if det < 0:
        v1, v2 = v2, v1
        det = -det
    total_cells = sum(len(pts) for pts, _ in groups)
    assert total_cells == det, f"{name}: cell count {total_cells} != det {det}"

    def key(p):
        x, y = p
        return ((x * v2[1] - y * v2[0]) % det, (v1[0] * y - v1[1] * x) % det)

    index = {}
    reps = []
    for gi, (pts, duties) in enumerate(groups):
        for bi, p in enumerate(pts):
            k = key(p)
            assert k not in index, f"{name}: overlap at {p}"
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

    # Verify strip periodicity condition
    if strip_mode == "vertical":
        # (strip_w, 0) must be an integer combination of v1, v2
        a_num = strip_w * v2[1]
        b_num = -v1[1] * strip_w
        assert a_num % det == 0 and b_num % det == 0, f"{name}: ({strip_w},0) not in lattice!"
    elif strip_mode == "diagonal":
        # Check that x+y is divisible by strip_w on lattice generators (r mod strip_w preserved)
        assert (v1[0] + v1[1]) % strip_w == 0 and (v2[0] + v2[1]) % strip_w == 0

    # Scan all 4*det real 7-windows
    cov_dirs = [0, 0, 0, 0]
    gaps = []
    for d, (dx, dy) in enumerate(D):
        for p in reps:
            touch = defaultdict(int)
            for s in range(7):
                tr, bi = locate((p[0] + s * dx, p[1] + s * dy))
                bit = 1 << bi
                assert not (touch[tr] & bit), "Duplicate cell in 7-window!"
                touch[tr] |= bit
            hit = False
            for (gi, a, b), m in touch.items():
                if any((m & e) == e for e in groups[gi][1]):
                    hit = True
                    break
            if hit:
                cov_dirs[d] += 1
            else:
                gaps.append((DNAMES[d], p))

    tot = sum(cov_dirs)
    assert tot == expected_total, f"{name}: got {tot}, expected {expected_total}"
    assert tuple(cov_dirs) == tuple(expected_dirs), f"{name}: got {cov_dirs}, expected {expected_dirs}"

    # Verify every distinct (n, duties) local game by exhaustive replay!
    checked_games = {}
    for gi, (pts, duties) in enumerate(groups):
        sig = (len(pts), tuple(sorted(duties)))
        if sig not in checked_games:
            checked_games[sig] = verify_local_game(len(pts), tuple(duties))

    print(f"[PASS] {name}: {tot}/{4*det} = {tot/(4*det)*100:.4f}% | "
          f"H={cov_dirs[0]} V={cov_dirs[1]} NE={cov_dirs[2]} SE={cov_dirs[3]} | "
          f"games verified={len(checked_games)} (all histories replayed)")


def main():
    # 1. 45-deg W=10: D_W10_a6_b5 -> 232/240 = 29/30 = 96.6667% (NE = 60/60 = 100%!)
    d_w10_groups = [
        (((0, -14), (1, -13), (1, -14), (2, -14), (0, -13), (0, -12), (-1, -13), (1, -15), (3, -14), (4, -15), (1, -16), (2, -15)),
         (3, 768, 42, 49, 82, 3328, 269, 1158, 2688)),
        (((0, -19), (1, -18), (1, -19), (2, -19), (0, -18), (0, -17), (-1, -18), (1, -20), (-1, -15), (0, -16), (-2, -18), (-1, -17)),
         (3, 768, 13, 42, 134, 3584, 561, 1106, 2368)),
        (((0, -33), (1, -34), (1, -33), (2, -33), (0, -34), (0, -35), (-1, -34), (1, -32)), RING_DUTIES),
        (((0, -49), (1, -50), (1, -49), (2, -49), (0, -50), (0, -51), (-1, -50), (1, -48)), RING_DUTIES),
        (((0, -58), (1, -59), (1, -58), (2, -58), (0, -59), (0, -60), (-1, -59), (1, -57)), RING_DUTIES),
        (((0, -54), (1, -55), (1, -54), (2, -54), (0, -55), (0, -56), (-1, -55), (1, -53)), RING_DUTIES),
        (((0, -25), (1, -26)), (3,)),
        (((0, -30), (1, -31)), (3,)),
    ]
    verify_construction("45deg_W10_D60 (NE=100%!)", (6, -6), (5, 5), d_w10_groups,
                        "diagonal", 10, 232, (57, 57, 60, 58))

    # 2. Vertical (1,0) W=8: 120/128 = 15/16 = 93.7500%
    v_w8_groups = [make_tile("T8_NE", x, y) for x, y in [(6,3),(5,1),(1,1),(2,3)]]
    verify_construction("Vert_W8_T8 (15/16)", (8, 0), (2, 4), v_w8_groups,
                        "vertical", 8, 120, (32, 32, 24, 32))

    # 3. Vertical (1,0) W=12: 180/192 = 15/16 = 93.7500% (pure T8)
    v_w12_groups = [make_tile("T8_NE", x, y) for x, y in [(2,1),(11,3),(7,3),(6,1),(3,3),(10,1)]]
    verify_construction("Vert_W12_T8 (15/16)", (12, 0), (2, 4), v_w12_groups,
                        "vertical", 12, 180, (48, 48, 36, 48))

    # 4. Vertical (1,0) W=10 (actually W=5 compact det=30!): 112/120 = 14/15 = 93.3333% (224/240 on W=10)
    v_w10_groups = [
        make_tile("T8_NE", 0, 0),
        make_tile("T8_NE", 0, 4),
        make_tile("S12_6", 3, 2),
        (((2, 3), (3, 4)), (3,)),
        make_tile("T8_NE", 5, 0),
        make_tile("T8_NE", 5, 4),
        make_tile("S12_6", 8, 2),
        (((7, 3), (8, 4)), (3,)),
    ]
    verify_construction("Vert_W10_S12_T8 (14/15)", (10, 0), (6, 6), v_w10_groups,
                        "vertical", 10, 224, (58, 56, 58, 52))

    # 5. Vertical (1,0) W=12 mixed S12+T8+Pair: 360/384 = 15/16 = 93.7500%
    v_w12_mix = [
        make_tile("T8_NE", 0, 1), make_tile("T8_NE", 10, 0),
        make_tile("T8_NE", 8, 3), make_tile("T8_NE", 10, 4),
        make_tile("S12_2", 6, 1), make_tile("T8_NE", 2, 6),
        make_tile("T8_NE", 0, 5), make_tile("T8_NE", 2, 2),
        make_tile("T8_NE", 4, 3), make_tile("S12_0", 7, 6),
        (((11, 7), (12, 8)), (3,)), (((7, 0), (8, 1)), (3,)),
        (((5, 7), (6, 8)), (3,)), (((5, 6), (6, 7)), (3,)),
    ]
    verify_construction("Vert_W12_S12_Mix (15/16)", (12, 0), (10, 8), v_w12_mix,
                        "vertical", 12, 360, (90, 92, 90, 88))

    print("\nALL 5 PHASE-1 CONSTRUCTIONS PASSED ZERO-TRUST VERIFICATION!")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled!")
    main()
