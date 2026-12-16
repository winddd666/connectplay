#!/usr/bin/env python3
"""Zero-trust standalone verifier for STRICT single-strip 45-deg diagonal constructions
(ZERO cross-strip replies: EVERY cell (x,y) of EVERY group satisfies 0 <= x + y < W!).

Verifies:
  1. STRICT_W12_L5_b3 (W=12, det=60): full=224/240 (93.3333%) [60,54,50,60], in_band=120/120 (100.0000%)!
  2. STRICT_W12_L5_b1 (W=12, det=60): full=224/240 (93.3333%) [53,53,58,60], in_band=118/120 (98.3333%)!
  3. STRICT_W10_L5_b0 (W=10, det=50): full=184/200 (92.0000%) [42,42,50,50], in_band=83/90 (92.2222%)!

No external dependencies beyond Python standard library. Bounded caches only.
"""
from collections import defaultdict
from functools import lru_cache
from itertools import combinations

D = ((1, 0), (0, 1), (1, 1), (1, -1))
T8_BASE = ((0, 0), (1, 1), (1, 0), (2, 0), (0, 1), (0, 2), (-1, 1), (1, -1))
T8_DUTIES = (3, 13, 42, 49, 82, 134, 193)
S11_BASE = ((0, 0), (1, 1), (1, 0), (2, 0), (0, 1), (0, 2), (-1, 1), (1, -1), (0, -1), (1, -2), (-1, 0))
S11_DUTIES = (3, 42, 49, 82, 193, 260, 646, 1037, 1792)


def d4_transform(x, y, sym):
    r, f = sym & 3, sym >> 2
    if f:
        x, y = y, x
    for _ in range(r):
        x, y = -y, x
    return (x, y)


def build_tile(name, ax, ay):
    if name == "T8_NE":
        return tuple((ax + dx, ay + dy) for dx, dy in T8_BASE), T8_DUTIES
    if name == "T8_SE":
        return tuple((ax + dx, ay + dy) for dx, dy in (d4_transform(x, y, 1) for x, y in T8_BASE)), T8_DUTIES
    if name.startswith("S11_"):
        sym = int(name.split("_")[1])
        return tuple((ax + dx, ay + dy) for dx, dy in (d4_transform(x, y, sym) for x, y in S11_BASE)), S11_DUTIES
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
    all_bits = (1 << n) - 1
    assert n in (2, 8, 11)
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

    visited = set()
    edges = 0
    leaves = 0

    def verify_dag(b, w):
        nonlocal edges, leaves
        if (b, w) in visited:
            return
        visited.add((b, w))
        r = residual(b, w)
        assert not any(t == 0 for t in r)
        if value(b, w) == 0:
            pairs = matching(r)
            assert pairs is not None
            empty = all_bits & ~(b | w)
            used = 0
            for p in pairs:
                assert p.bit_count() == 2 and (p & empty) == p and not (used & p)
                used |= p
            for t in r:
                assert any((t & p) == p for p in pairs)
            leaves += 1
            return
        empty = all_bits & ~(b | w)
        v_cur = value(b, w)
        for x in bits(empty):
            edges += 1
            nb = b | x
            assert not any((t & nb) == t for t in duties)
            rem = empty ^ x
            if not rem:
                continue
            y = min(bits(rem), key=lambda yy: (value(nb, w | yy), yy))
            assert value(nb, w | y) < v_cur
            verify_dag(nb, w | y)

    d = value(0, 0)
    assert d < inf, f"Local game n={n} NOT White-winning!"
    verify_dag(0, 0)
    value.cache_clear()
    return d, len(visited), edges, leaves


def verify_strict_strip(name, W, v1, v2, tiles, pairs, exp_full, exp_dirs, exp_inb):
    det = v1[0] * v2[1] - v1[1] * v2[0]
    assert v1[0] + v1[1] == 0 and v2[0] + v2[1] == W
    assert det == v1[0] * W

    groups = []
    for tname, ax, ay in tiles:
        pts, duties = build_tile(tname, ax, ay)
        # ZERO cross-strip reply check: EVERY cell strictly in 0 <= x + y < W!
        for x, y in pts:
            assert 0 <= x + y < W, f"{name}: cell {(x,y)} of {tname} outside 0 <= x+y < {W}"
        groups.append((pts, duties))
    for p1, p2 in pairs:
        for x, y in (p1, p2):
            assert 0 <= x + y < W, f"{name}: pair cell {(x,y)} outside 0 <= x+y < {W}"
        groups.append(((tuple(p1), tuple(p2)), (3,)))
    assert sum(len(pts) for pts, _ in groups) == det

    def key(p):
        x, y = p
        return ((x * v2[1] - y * v2[0]) % det, (v1[0] * y - v1[1] * x) % det)

    index = {}
    reps = []
    for gi, (pts, _) in enumerate(groups):
        for bi, p in enumerate(pts):
            k = key(p)
            assert k not in index, f"{name}: overlap at {p}"
            index[k] = (gi, bi, p)
            reps.append(p)
    assert len(index) == det

    def locate(p):
        gi, bi, rp = index[key(p)]
        dx, dy = p[0] - rp[0], p[1] - rp[1]
        assert (dx * v2[1] - dy * v2[0]) % det == 0
        assert (v1[0] * dy - v1[1] * dx) % det == 0
        a = (dx * v2[1] - dy * v2[0]) // det
        b = (v1[0] * dy - v1[1] * dx) // det
        assert rp[0] + a * v1[0] + b * v2[0] == p[0]
        assert rp[1] + a * v1[1] + b * v2[1] == p[1]
        return (gi, a, b), bi

    full_dirs = [0, 0, 0, 0]
    inb_cov, inb_tot = 0, 0
    for d, (dx, dy) in enumerate(D):
        for s in range(det):
            sx, sy = reps[s]
            in_band = all(0 <= (sx + k * dx) + (sy + k * dy) < W for k in range(7))
            if in_band:
                inb_tot += 1
            touch = defaultdict(int)
            for k in range(7):
                tr, bi = locate((sx + k * dx, sy + k * dy))
                touch[tr] |= (1 << bi)
            hit = False
            for (gi, ta, tb), m in touch.items():
                if any((e & m) == e for e in groups[gi][1]):
                    # For in-band windows, verify witness translate is in strip 0 (tb == 0)!
                    if in_band:
                        assert tb == 0, f"{name}: in-band window witnessed by another strip tb={tb}!"
                    hit = True
                    break
            if hit:
                full_dirs[d] += 1
                if in_band:
                    inb_cov += 1

    assert sum(full_dirs) == exp_full, f"{name}: full {sum(full_dirs)} != {exp_full}"
    assert tuple(full_dirs) == tuple(exp_dirs), f"{name}: dirs {full_dirs} != {exp_dirs}"
    assert (inb_cov, inb_tot) == exp_inb, f"{name}: in_band {(inb_cov, inb_tot)} != {exp_inb}"

    # Verify every distinct local game
    checked = {}
    for pts, duties in groups:
        sig = (len(pts), tuple(sorted(duties)))
        if sig not in checked:
            checked[sig] = verify_local_game(len(pts), tuple(duties))

    print(f"[PASS] {name} (W={W}, det={det}, 0 cross-strip replies): "
          f"full={sum(full_dirs)}/{4*det} ({sum(full_dirs)/(4*det)*100:.4f}%) {full_dirs} | "
          f"in_band={inb_cov}/{inb_tot} ({inb_cov/inb_tot*100:.2f}%) | "
          f"games verified={len(checked)}")


def main():
    verify_strict_strip(
        "STRICT_45deg_W12_L5_b3", 12, (5, -5), (3, 9),
        [('T8_SE', 3, -1), ('T8_NE', 1, 3), ('T8_SE', 4, 5), ('T8_NE', 4, -3), ('T8_NE', 4, 1), ('T8_NE', 1, 7)],
        [((3, -3), (5, -5)), ((4, -4), (6, -4)), ((1, 0), (2, 1)), ((4, 4), (5, 5)), ((0, 9), (2, 9)), ((1, 10), (3, 8))],
        224, (60, 54, 50, 60), (120, 120),
    )
    verify_strict_strip(
        "STRICT_45deg_W12_L5_b1", 12, (5, -5), (1, 11),
        [('T8_NE', 4, 4), ('T8_SE', 2, 0), ('T8_NE', 0, 4), ('T8_NE', 3, 2), ('T8_SE', 3, 6), ('T8_NE', 3, -2)],
        [((2, -2), (3, -3)), ((4, -4), (5, -3)), ((0, 1), (1, 2)), ((1, 7), (2, 8)), ((1, 8), (2, 9)), ((0, 11), (1, 10))],
        224, (53, 53, 58, 60), (118, 120),
    )
    verify_strict_strip(
        "STRICT_45deg_W10_L5_b0", 10, (5, -5), (0, 10),
        [('T8_SE', 3, 4), ('T8_SE', 1, 1), ('S11_4', 3, -2), ('S11_0', 4, 2)],
        [((1, 0), (2, 1)), ((2, 0), (4, 0)), ((3, 1), (5, -1)), ((1, 5), (2, 6)), ((1, 6), (1, 8)), ((0, 9), (2, 7))],
        184, (42, 42, 50, 50), (83, 90),
    )
    print("\nALL 3 STRICT SINGLE-STRIP 45-DEG CONSTRUCTIONS PASSED ZERO-TRUST VERIFICATION!")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled!")
    main()
