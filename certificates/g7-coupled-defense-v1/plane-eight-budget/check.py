"""Plane, no prescribed grid: classify high-paying duty components on <=8 sites.

Python 3.10+ standard library. No input files or solver calls. See README.md.
"""
from collections import Counter, defaultdict
from functools import lru_cache, reduce
from itertools import combinations, permutations, product
from operator import or_


def bits(x):
    while x:
        v = x & -x
        yield v
        x ^= v


def minimal(edges):
    low = []
    for s in sorted(set(edges), key=int.bit_count):
        if not any(s & t == t for t in low):
            low.append(s)
    return tuple(sorted(low))


@lru_cache(None)
def white(H):
    if not H:
        return True
    if min(map(int.bit_count, H)) < 2:
        return False
    U = reduce(or_, H)
    for b in bits(U):
        if not any(white(minimal(x & ~b for x in H if not x & w))
                   for w in bits(U ^ b)):
            return False
    return True


def threshold(n):
    return (26 * n // 7 + 1) if n < 8 else 31


def coarse_cases():
    for n in range(2, 9):
        for p in range(n // 2 + 1):
            q = n - 2 * p
            if q <= 2:  # Nonpairs must all contain the two free sites.
                assert 6*p + (6 if q == 2 else 0) < threshold(n)
                continue
            assert p <= 2
            for r in range(6, n + 1):
                # If r=6, a second nonpair line can use the two exterior
                # vertices and one vertex of this line; no other can.
                assert 6*p + (12 if r == 6 else 14) + (
                    5 if n - r == 2 else 0) < threshold(n)
    # r=5, two 4-subsets, a hard pair within their union.
    for d in range(1, 7):
        assert (7 - d) + min(5, 2*d) <= 6 + 3


def options(U, P):
    """Only necessary witnesses; score is an upper bound for the WHOLE line."""
    def allowed(h):
        return (h & ~sum(P)).bit_count() >= 2 and all(h & e != e for e in P)
    r = U.bit_count()
    if allowed(U):
        yield 8-r, U, (U,)
    if r == 3:
        return
    pool = [sum(s) for k in range(3, r) for s in combinations(bits(U), k)
            if allowed(sum(s))]
    for x, y in combinations(pool, 2):
        if x & y in (x, y):
            continue
        k = min(x.bit_count(), y.bit_count())
        w = r + 8 - 2*k  # starts covering >= k of r share 2k-r middle sites
        if k == 4 and any(e & U == e for e in P):
            w = 3  # bundled with the six credits already assigned to that pair
        yield w, U, (x, y)


def candidates(n, p):
    P = tuple(3 << (2*i) for i in range(p))
    q = n - 2*p
    if q <= 2:
        return

    def compatible(x, y):
        return (x & y).bit_count() <= 1

    def extend(left, choices, groups):
        if left <= 0:
            H = minimal(P + sum((h for _, _, h in groups), ()))
            if white(H):
                yield threshold(n) - left, P, groups
            # Never stop at a threshold crossing; a later group can matter.
        credit = sum(w for w, _, _ in choices)
        for i, (w, U, H) in enumerate(choices):
            if credit < left:
                return
            rest = [a for a in choices[i+1:] if compatible(U, a[1])]
            yield from extend(left-w, rest, groups+((w, U, H),))
            credit -= w

    for r in range(3, min(5, n)+1):
        # Relabel a largest nonpair line.  Choose 0, 1 or 2 endpoints from
        # each hard pair; free sites can be permuted arbitrarily.
        for a in product(range(3), repeat=p):
            b = r - sum(a)
            if not 0 <= b <= q:
                continue
            U = (((1 << b)-1) << (2*p)) + sum(
                ((1 << k)-1) << (2*i) for i, k in enumerate(a))
            L = sorted((e for k in range(3, min(r, n-r+1)+1)
                        for V in combinations(bits((1 << n)-1), k)
                        if compatible(U, sum(V)) for e in options(sum(V), P)),
                       reverse=True)
            for first in options(U, P):
                yield from extend(threshold(n)-6*p-first[0], L, (first,))


def four_lines(P, groups):
    # A collinear pair x,y and four distinct pairwise crossing lines, two
    # through x and two through y, all necessarily avoiding the axis xy.
    lines = [U for _, U, _ in groups]
    for axis in list(P) + lines:
        for x, y in combinations(bits(axis), 2):
            pool = [U for U in lines if (U & (x | y)).bit_count() == 1]
            for Q in combinations(pool, 4):
                if (sum(bool(U & x) for U in Q) == 2 and
                        all(i & j for i, j in combinations(Q, 2))):
                    return True
    return False


def check_ring(P, groups):
    assert P == (3,) and len(groups) == 6
    assert all(w == 5 and U.bit_count() == 3 and h == (U,)
               and (U & 3).bit_count() == 1 for w, U, h in groups)
    for anchor in (1, 2):
        A = [U for w, U, h in groups if U & anchor]
        assert len(A) == 3 and sum(U ^ anchor for U in A) == 252
        assert reduce(or_, A) == (252 | anchor)


D = ((1, 0), (0, 1), (1, 1), (1, -1))


def add(p, v, k=1):
    return (p[0] + k*v[0], p[1] + k*v[1])


def high_class(H):
    # An equality of keys really is a vertex relabeling; no graph library.
    sig = defaultdict(list)
    for v in bits(255):
        sig[tuple(sorted(e.bit_count() for e in H if e & v))].append(v)
    images = []
    for partition in product(*(permutations(sig[s]) for s in sorted(sig))):
        order = sum(partition, ())
        images.append(tuple(sorted(sum(1 << i for i, v in enumerate(order)
                                       if e & v) for e in H)))
    return min(images)


def embeddings(H, pos):
    if not H:
        assert sum(pos) == 255
        yield pos
        return
    m = max(H, key=lambda t: (t & sum(pos)).bit_count())
    fixed = [v for v in bits(m) if v in pos]
    assert fixed  # all the surviving templates are connected
    fresh = [v for v in bits(m) if v not in pos]
    k = m.bit_count()
    for d, j in product(D, range(k)):
        S = [add(pos[fixed[0]], d, i-j) for i in range(k)]
        if any(pos[v] not in S for v in fixed):
            continue
        vacant = [p for p in S if p not in pos.values()]
        if len(vacant) != len(fresh):
            continue
        for z in permutations(vacant):
            yield from embeddings([t for t in H if t != m],
                                  pos | dict(zip(fresh, z)))


def full_tiles(template):
    for X in embeddings(template, {1: (0, 0)}):
        a = min(X.values())
        X = {v: add(p, a, -1) for v, p in X.items()}
        pay = set()
        for m in template:
            S = sorted(X[v] for v in bits(m))
            d = add(S[1], S[0], -1)
            assert d in D
            assert S == [add(S[0], d, j) for j in range(len(S))]
            pay.update((add(S[0], d, -i), d) for i in range(8-len(S)))
        if len(pay) == 31:
            yield frozenset(X.values()), frozenset(pay)


def packing(tiles):
    box = sorted(product(range(6), repeat=2),
                 key=lambda p: (abs(2*p[0]-5) + abs(2*p[1]-5), p))
    rows = []
    cell, win = defaultdict(int), defaultdict(int)
    for pts, pay in sorted(tiles, key=lambda q: (sorted(q[0]), sorted(q[1]))):
        for t in sorted({add(p, v, -1) for p in box for v in pts}):
            C = frozenset(add(x, t) for x in pts)
            W = frozenset((add(x, t), d) for x, d in pay)
            idx = 1 << len(rows)
            for p in C:
                cell[p] |= idx
            for z in W:
                win[z] |= idx
            rows.append((C, W))
    conflicts = [reduce(or_, [cell[p] for p in C] + [win[z] for z in W])
                 for C, W in rows]
    calls = 0

    def cover(avail, left):
        nonlocal calls
        calls += 1
        if not left:
            return True
        p = min(left, key=lambda x: (avail & cell[x]).bit_count())
        for b in bits(avail & cell[p]):
            i = b.bit_length()-1
            if cover(avail & ~conflicts[i], [x for x in left if x not in rows[i][0]]):
                return True
        return False

    assert len(rows) == 2384
    assert not cover((1 << len(rows))-1, box)
    print("No full 6x6 packing:", len(rows), "placements,", calls, "nodes")


def run():
    if not __debug__:
        raise RuntimeError("Use python3 -B check.py without -O")
    coarse_cases()
    counts = Counter()
    templates = set()
    for n in range(2, 9):
        for p in range(n//2+1):
            for score, P, groups in candidates(n, p):
                if four_lines(P, groups):
                    counts[n, "4-lines"] += 1
                    continue
                assert n == 8
                if score > 31:
                    assert score == 36
                    check_ring(P, groups)
                    counts[n, "ring"] += 1
                    continue
                # Only equality templates of local load <= 3 are needed below.
                assert all(h == (U,) and w == 8-U.bit_count()
                           for w, U, h in groups)
                H = P + tuple(U for w, U, h in groups)
                if max(sum(bool(t & v) for t in H) for v in bits(255)) <= 3:
                    counts[n, "31 light"] += 1
                    templates.add(high_class(H))
                else:
                    counts[n, "31 heavy"] += 1
    print("Abstract witnesses after White test:", sorted(counts.items()))
    assert counts == {(6, "4-lines"): 2, (8, "4-lines"): 314,
                      (8, "ring"): 24, (8, "31 light"): 132, (8, "31 heavy"): 120}
    assert len(templates) == 1
    tiles = {tile for H in templates for tile in full_tiles(H)}
    assert len(tiles) == 32
    print("Full 31-window load-three templates:", len(templates), "abstract,",
          len(tiles), "geometric up to translation")
    packing(tiles)
    print("PASS: arbitrary <=7: 26/28; <=8 with load <=3: 1115/1152")


if __name__ == "__main__":
    run()
