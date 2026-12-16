"""Physical seven windows: local packing bound for fully paid ten-site components.

Run python3 -B check.py. Standard library only. No witness or search-order data.
"""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations, product


DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def add(p, d, t=1):
    return p[0] + t * d[0], p[1] + t * d[1]


def segment(p, d, n):
    return frozenset(add(p, d, i) for i in range(n))


def triples(p):
    for d, i in product(DIRECTIONS, range(3)):
        yield segment(add(p, d, -i), d, 3)


def arms(d, e):
    # d,e are the outer ports. In a triangle ab, acd, bce
    # the two triples intersect at c and the hard pair is determined.
    for t, u in product(triples(d), triples(e)):
        if len(t & u) != 1 or e in t or d in u:
            continue
        ab = (t ^ u) - {d, e}
        assert len(ab) == 2
        a, b = sorted(ab)
        if add(b, a, -1) in DIRECTIONS:
            yield (ab, t, u)


def windows(s):
    a, b, *_ = sorted(s)
    d = add(b, a, -1)
    assert d in DIRECTIONS and s == segment(a, d, len(s))
    return frozenset((add(a, d, -i), d) for i in range(8 - len(s)))


def motifs():
    counts = Counter()
    out = {}
    for d in DIRECTIONS:
        q = segment((0, 0), d, 4)
        a, *rest = sorted(q)
        assert a == (0, 0)
        for b in rest:
            c, e = sorted(q - {a, b})
            for s, t in product(arms(a, b), arms(c, e)):
                sets = (q,) + s + t
                pts = frozenset().union(*sets)
                if len(pts) != 10:
                    continue
                assert all(len(i & j) <= 1 for i, j in combinations(sets, 2))
                assert all(sum(x in u for u in sets) == 2 for x in pts)
                pay = frozenset().union(*map(windows, sets))
                if len(pay) != 36:
                    continue
                out[pts, pay] = d
    counts.update(out.values())
    print("paid motifs by long direction", [counts[d] for d in DIRECTIONS])
    assert [counts[d] for d in DIRECTIONS] == [16, 16, 4, 4]
    return sorted(out, key=lambda m: (sorted(m[0]), sorted(m[1])))


def block(tiles):
    # Every placement meeting the box, including ALL of its exterior sites
    # and all 36 physical windows, is included in conflict detection.
    box = sorted(product(range(8), repeat=2),
                 key=lambda x: (abs(2*x[0]-7) + abs(2*x[1]-7), x))
    records = []
    cell = defaultdict(int)
    parent = defaultdict(int)
    for pts, pay in tiles:
        for t in sorted({add(p, v, -1) for p in box for v in pts}):
            C = frozenset(add(x, t) for x in pts)
            W = frozenset((add(x, t), d) for x, d in pay)
            u = 1 << len(records)
            for p in C:
                cell[p] |= u
            for w in W:
                parent[w] |= u
            records.append((C, W))

    conflicts = []
    for C, W in records:
        m = 0
        for p in C:
            m |= cell[p]
        for w in W:
            m |= parent[w]
        conflicts.append(m)

    calls = 0

    def exists(available, left, gaps):
        nonlocal calls
        calls += 1
        if not left:
            return True
        p = min(left, key=lambda x: (available & cell[x]).bit_count())
        choices = available & cell[p]
        while choices:
            j = (choices & -choices).bit_length() - 1
            choices &= choices - 1
            C, _ = records[j]
            if exists(available & ~conflicts[j], [x for x in left if x not in C], gaps):
                return True
        # The omitted point is deliberately unavailable to every later tile.
        return gaps > 0 and exists(available & ~cell[p], [x for x in left if x != p], gaps - 1)

    allrows = (1 << len(records)) - 1
    assert not exists(allrows, box, 2)
    print("8x8: no packing with <=2 uncovered cells;", len(records), "placements;", calls, "states")
    calls = 0
    assert exists(allrows, box, 3)
    print("8x8: three gaps are locally possible;", calls, "states")


def charges():
    # The exterior-contact lemma proves a+b <= k-2 for a distinct
    # singleton and b distinct multi-port anchored components at a long duty.
    for k in range(4, 8):
        for a, b in product(range(k + 1), repeat=2):
            if a + b > k - 2 or a + 2*b > k:
                continue
            s = 28*k - 80 - 12*a - 16*b
            assert s >= 0 and (s == 0) == ((k, a, b) == (4, 0, 2))
            if s:
                assert k + 5*a + 3*b <= 3*s
    # Validate the bounded low-t exceptions in the proof; for t >= 7,
    # 2+2t+5b = 14 + r/2 - 6v - 3b <= 3r since r>=16 there.
    zero = set()
    for t in range(7):
        for p in range((2, 3, 2)[t] if t < 3 else 1, 3*t + 3):
            if (p - t) % 2:
                continue
            for v, b in product(range(p + 1), repeat=2):
                if not (v + 2*b <= p <= v + (1+t)*b):
                    continue
                r = 4*t + 12*v + 16*b - 24
                assert r >= 0
                if not r:
                    zero.add((t, p, v, b))
                else:
                    assert min(2 + 2*t, (2 + 3*t + p)//2) + 5*b <= 3*r
    assert zero == {(0, 2, 2, 0), (2, 2, 0, 1), (3, 1, 1, 0)}
    print("residual credits verified; density <=", Fraction(9, 10) - Fraction(1, 2560))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run without -O")
    charges()
    block(motifs())

