"""A8 shells. Python 3.10+, standard library; no input files."""
from collections import Counter, defaultdict
from functools import lru_cache, reduce
from itertools import combinations, product
from operator import or_

F = (3, 13, 22, 49, 74, 224)


def bits(x):
    while x:
        p = x & -x
        yield p
        x ^= p


@lru_cache(None)
def white(S):
    if not S:
        return True
    if any(e.bit_count() < 2 for e in S):
        return False
    U = reduce(or_, S)
    for x in bits(U):
        if not any(white(tuple(e & ~x for e in S if not e & y)) for y in bits(U ^ x)):
            return False
    return True


def contacts():
    assert white(F)
    score = tuple(2 if white(F + (e,)) else 1 if white(F + (e | 256,)) else 0
                  for e in range(256))
    assert Counter(score) == {2: 160, 1: 25, 0: 71}
    assert all(score[e] == 0 for e in range(256) if e.bit_count() <= 2 and e != 3)
    assert all(score[sum(T)] < 2 for T in combinations(bits(252), 3) if sum(T) != 224)

    # Every pair of outlets can be charged together. For a single outlet,
    # two charging histories have disjoint White footprints.
    forced = []

    def visit(S, B, W):
        forced.append((B, W))
        U = 255 ^ (B | W)
        for e in S:
            if e.bit_count() != 2:
                continue
            for x in bits(e):
                y = e ^ x
                assert e & U == e
                visit(tuple(q & ~x for q in S if not q & y), B | x, W | y)

    visit(F, 0, 0)
    for x, y in combinations(bits(252), 2):
        assert any(B & x and B & y for B, W in forced)
    for x in bits(252):
        W = [w for b, w in forced if b & x]
        assert any(not (a & b) for a, b in combinations(W, 2))
    print('H/S/N masks 160/25/71; checked 15 outlet pairs and 6 avoidance tests')
    return score


# Encode (x,y) by 256*x+y, and a window by 4*start + direction.
# Every site is at most 18 from site 0, hence no coordinate aliasing.
D = (1, 256, 257, 255)
THIRD = {d*i: tuple(d*j for j in range(-6, 7) if j and i != j and abs(j-i) <= 6)
         for d in D for i in range(-6, 7) if i}


def models():
    # At each step check every edge whose final vertex is newly known.
    for d, i in product((256, 257), range(1, 7)):
        y = d*i
        for a in THIRD:
            if a-y not in THIRD:
                continue
            for b in THIRD[a]:
                if b == y or b-y not in THIRD:
                    continue
                for e in THIRD[a-y]:
                    c = y + e
                    if c in (0, b) or c not in THIRD:
                        continue
                    for h in THIRD[c]:
                        if h in (y, a, b):
                            continue
                        for j in THIRD[b-y]:
                            k = y + j
                            if k in (0, a, c) or k-h not in THIRD:
                                continue
                            P = (0, y, a, b, c, h, k)
                            for s in THIRD[k-h]:
                                u = h+s
                                if u not in P:
                                    yield P + (u,)


@lru_cache(None)
def windows(p):
    return tuple(4*(p-i*d)+j for j, d in enumerate(D) for i in range(7))


def price(P, score):
    masks = {}
    for i, p in enumerate(P):
        v = 1 << i
        for w in windows(p):
            masks[w] = masks.get(w, 0) | v
    H = frozenset(w for w, s in masks.items() if score[s] == 2)
    S = frozenset(w for w, s in masks.items() if score[s] == 1)
    return H, S


def soft_profile(P, S):
    # All soft windows of a high-score shell have one common contact.
    labels = {(w % 4, frozenset(P) & {w//4 + i*D[w % 4] for i in range(7)}) for w in S}
    (j, points), = labels
    d, a = D[j], min(points)
    return (tuple(sorted((p-a)//d for p in points)),
            tuple(sorted((w//4-a)//d for w in S)))


def images(P):
    for g in range(8):
        row = []
        for p in P:
            x = (p+128)//256
            y = p-256*x
            if g & 1:
                x, y = y, x
            row.append(256*(-x if g & 2 else x) + (-y if g & 4 else y))
        yield tuple(z-min(row) for z in row)


def classify(score):
    top, types, allowed, count = Counter(), Counter(), set(), 0
    for P in models():
        assert len(set(P)) == 8
        count += 1
        H, S = price(P, score)
        h, s = len(H), len(S)
        if h+s >= 31:
            top[h, s] += 1
        if h+s > 31:
            types[(h, s), *soft_profile(P, S)] += 1
        if h == 31 or (h, s) == (29, 5):
            for Q in images(P):
                allowed.add((frozenset(Q), price(Q, score)[0]))
    assert count == 109092
    assert top == {(31, 0): 12, (31, 1): 4, (29, 5): 4, (28, 4): 4, (28, 5): 4}
    assert types == {
        ((31, 1), (0, 1, 3), (0,)): 2, ((31, 1), (0, 2, 3), (-3,)): 2,
        ((29, 5), (0, 1, 2), (-4, -3, -2, -1, 0)): 4,
        ((28, 4), (0, 1, 3), (-3, -2, -1, 0)): 2,
        ((28, 4), (0, 2, 3), (-3, -2, -1, 0)): 2,
        ((28, 5), (0, 1, 2), (-4, -3, -2, -1, 0)): 4}
    assert len(allowed) == 40
    print('Embeddings', count, 'top classes', sorted(top.items()))
    return allowed


def packing(tiles):
    box = [256*i+j for i, j in sorted(product(range(7), repeat=2),
                                       key=lambda v: (abs(v[0]-3)+abs(v[1]-3), v))]
    pts, paid = defaultdict(int), defaultdict(int)
    rows = []
    for X, H in sorted(tiles, key=lambda t: (sorted(t[0]), sorted(t[1]))):
        for u in sorted({p-q for p in box for q in X}):
            A, B = frozenset(x+u for x in X), frozenset(w+4*u for w in H)
            b = 1 << len(rows)
            for p in A:
                pts[p] |= b
            for w in B:
                paid[w] |= b
            rows.append((A, B))
    conflicts = [reduce(or_, [pts[p] for p in A] + [paid[w] for w in B])
                 for A, B in rows]
    calls = 0

    def cover(avail, left):
        nonlocal calls
        calls += 1
        if not left:
            return True
        p = min(left, key=lambda p: (pts[p] & avail).bit_count())
        for b in bits(pts[p] & avail):
            i = b.bit_length()-1
            if cover(avail & ~conflicts[i], [z for z in left if z not in rows[i][0]]):
                return True
        return False

    assert len(rows) == 3696
    assert not cover((1 << len(rows))-1, box)
    print('7x7 packing impossible:', len(rows), 'placements,', calls, 'nodes')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without -O')
    packing(classify(contacts()))
    print('PASS: compulsory hard A8 shell partition <=759/784')
