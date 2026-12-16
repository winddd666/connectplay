#!/usr/bin/env python3
"""Zero-trust standalone verifier for (1,0) Vertical Strip W=10 breaking 95.00%:
   114/120 = 19/20 = 95.0000% (beats PR #5 relay10-crown 89.00% by +6.00%,
   and strictly beats the 15/16 = 93.75% shared-ring ceiling by +1.25%!).

Compact det=30 lattice: v1 = (10, 0), v2 = (8, 3), tiled by just 3 pieces:
  - 1 x T8_NE (8 cells)
  - 2 x S11   (11 cells each, zero pairs, zero idle singletons!)
Achieves 100% coverage on BOTH diagonal directions: NE=30/30, SE=30/30, H=26/30, V=28/30.

No external dependencies beyond Python standard library. Bounded caches only.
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
    """Exact minimax to static pairing + exhaustive verification of every reachable state
    (handles both even n=8 and odd n=11; for odd n, a last single empty cell after Black
    needs no local White reply as long as no duty is completed)."""
    all_bits = (1 << n) - 1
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
            rem = empty ^ x
            if not rem:
                # Odd-size last Black move: check no duty completed
                if any((t & nb) == t for t in duties):
                    return inf
                continue
            best = inf
            for y in bits(rem):
                v = value(nb, w | y)
                if v < best:
                    best = v
                    if best == 0:
                        break
            if best == inf:
                return inf
            cost = max(cost, 1 + best)
        return cost

    # Exhaustively verify policy DAG (every reachable non-static state + static leaf check)
    visited = set()
    static_leaves = 0
    total_choices = 0

    def verify_dag(b, w):
        nonlocal static_leaves, total_choices
        state = (b, w)
        if state in visited:
            return
        visited.add(state)
        r = residual(b, w)
        assert not any(t.bit_count() < 2 for t in r)
        if value(b, w) == 0:
            pairs = matching(r)
            assert pairs is not None
            # Verify pairs are mutually disjoint, contained in empty, and hit every residual duty
            empty = all_bits & ~(b | w)
            used = 0
            for p in pairs:
                assert p.bit_count() == 2 and (p & empty) == p and not (used & p)
                used |= p
            for t in r:
                assert any((t & p) == p for p in pairs)
            static_leaves += 1
            return
        empty = all_bits & ~(b | w)
        v_cur = value(b, w)
        for x in bits(empty):
            total_choices += 1
            nb = b | x
            assert not any((t & nb) == t for t in duties)
            rem = empty ^ x
            if not rem:
                continue
            y = min(bits(rem), key=lambda yy: (value(nb, w | yy), yy))
            assert value(nb, w | y) < v_cur
            verify_dag(nb, w | y)

    d = value(0, 0)
    assert d < inf, f"Local game n={n} is NOT White-winning!"
    verify_dag(0, 0)
    value.cache_clear()
    return d, len(visited), total_choices, static_leaves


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

    # Check all 120 real 7-window representatives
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
    assert tot == 114 and tuple(cov_dirs) == (26, 28, 30, 30)

    # Also compute W=10 in-band complete 7-window coverage on [0,10) x [0,3)
    in_tot = 0
    in_cov = 0
    for d, (dx, dy) in enumerate(D):
        for x in range(10):
            for y in range(3):
                if 0 <= x + 6 * dx < 10:
                    in_tot += 1
                    touch = defaultdict(int)
                    for s in range(7):
                        tr, bi = locate((x + s * dx, y + s * dy))
                        touch[tr] |= (1 << bi)
                    if any(any((m & e) == e for e in groups[gi][1]) for (gi, _, _), m in touch.items()):
                        in_cov += 1

    r8 = verify_local_game(8, RING_DUTIES)
    r11 = verify_local_game(11, S11_DUTIES)

    print(f"[PASS] Vertical (1,0) W=10 2*S11 + T8 Construction:")
    print(f"  Lattice:        v1=(10,0), v2=(8,3), det=30 (3 pieces: T8 + 2*S11, 0 pairs, 0 singletons)")
    print(f"  Plane coverage: {tot}/120 = 19/20 = {tot/120*100:.4f}% (+6.00% over PR #5 relay10-crown 89.00%!)")
    print(f"  By direction:   H={cov_dirs[0]}/30, V={cov_dirs[1]}/30, NE={cov_dirs[2]}/30 (100%!), SE={cov_dirs[3]}/30 (100%!)")
    print(f"  W=10 in-band:   {in_cov}/{in_tot} = {in_cov/in_tot*100:.4f}% (vs PR #5 relay10-crown 200/220 = 90.91%)")
    print(f"  Remaining gaps: {gaps}")
    print(f"  Local games:    T8(depth={r8[0]}, states={r8[1]}, choices={r8[2]}, static_leaves={r8[3]})")
    print(f"                  S11(depth={r11[0]}, states={r11[1]}, choices={r11[2]}, static_leaves={r11[3]})")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled!")
    main()
