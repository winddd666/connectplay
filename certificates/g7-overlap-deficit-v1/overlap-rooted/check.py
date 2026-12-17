"""Finite parts of the overlap-rooted proof. Python >= 3.10, no input files."""
from collections import Counter
from functools import cache, reduce
from itertools import combinations, product
from operator import or_


def bits(s):
    while s:
        v = s & -s
        yield v
        s -= v


def close(s, H):
    while True:
        z = reduce(or_, (e for e in H if e & s), s)
        if z == s:
            return s
        s = z


@cache
def white(H):
    if not H:
        return True
    if any(e.bit_count() < 2 for e in H):
        return False
    U = reduce(or_, H)
    return all(any(white(tuple(e & ~v for e in H if not e & w))
                   for w in bits(U ^ v)) for v in bits(U))


def shell():
    T = (13, 22, 49, 74, 224)
    for v in bits(255):
        assert not white(tuple(e & ~v for e in T))
    for x, y in combinations(bits(252), 2):
        for r, b in ((3, 256), (259, 256), (259, 512)):
            assert not white(T + (r, x | y | b))
        # A fresh shell can force both contacts by following 2-empty duties.
        def force(B, W):
            if B & (x | y) == x | y:
                return True
            if W & (x | y):
                return False
            for e in T + (3,):
                if not e & W and (s := e & ~B).bit_count() == 2:
                    if any(force(B | p, W | (s ^ p)) for p in bits(s)):
                        return True
            return False
        assert force(0, 0)
    assert [sum(q) for q in combinations(bits(252), 3)
            if white(T + (3, sum(q)))] == [224]
    print("A8: 8 bare, 45 external, 15 double forced, 19 internal")


def topologies():
    # Each chamber is I (one double contact), E (one single),
    # W (both double), B (one double, one single), S/D (two singles).
    # Enumerate partitions of the labelled ports by restricted growth words.
    def words(r, w=()):
        if r == 0:
            yield w
            return
        for z in range(max(w, default=-1) + 2):
            yield from words(r - 1, w + (z,))

    cost = dict(I=4, E=3, W=9, B=6, S=3, D=5)
    patterns = set()
    for i in range(3):
        for j in range(i + 1):
            for w in words(2*(i+j)):
                G = tuple(zip(w[::2], w[1::2]))
                if any((a < i) == (b < i) and set(G[a]) & set(G[b])
                       for a, b in combinations(range(len(G)), 2)):
                    continue
                labels = [tuple(sorted(g.count(q) for g in G if q in g))
                          for q in range(len(set(w)))]
                for T in product(*[{(1,): 'E', (2,): 'I', (1,2): 'B',
                                     (2,2): 'W', (1,1): 'SD'}[p] for p in labels]):
                    if any(set(g) == set(h) and len(set(g)) == 2
                           and all(T[z] == 'S' for z in g)
                           for g, h in combinations(G, 2)):
                        continue
                    if i == j == 2 and T.count('S') == 4:
                        continue  # forbidden axial Pasch
                    d = 6 - 4*(i+j) + sum(cost[t] for t in T)
                    assert d >= (4 if j == 2 else 6)
                    if d + T.count('I') <= (6 if j == 2 else 7):
                        patterns.add((i, j, d, ''.join(sorted(T))))
                    if d == 4:
                        assert i == j == 2 and sorted(T) == list('DSSS')
    assert patterns == {
        (0,0,6,''), (1,0,6,'I'), (1,1,6,'DS'), (2,1,6,'BB'),
        (2,1,6,'BES'), (2,1,6,'DIS'), (2,1,6,'EESS'),
        (1,1,7,'W'), (1,1,7,'BE'), (1,1,7,'EES'),
        (2,2,4,'DSSS'), (2,2,5,'BBS'), (2,2,5,'BESS'),
        (2,2,5,'EESSS'), (2,2,6,'DDSS')}
    print("Port types: all baseline bounds and low-excess profiles")


def degree(H, v):
    return sum(bool(v & e) for e in H)


def allowed(H):
    if any((e & f).bit_count() > 1 for e, f in combinations(H, 2)):
        return False
    if any(degree(H, v) > 3 for v in bits(reduce(or_, H))):
        return False
    for e in H:
        L = [[h for h in H if h != e and h & v and h.bit_count() == 3]
             for v in bits(e)]
        if any(len(A) == len(B) == 2 and all(x & y for x, y in product(A, B))
               for A, B in combinations(L, 2)):
            return False
    return True


def response(H, v, w):
    Q = tuple(e & ~v for e in H if not e & w)
    if any(e.bit_count() < 2 for e in Q):
        return False
    pairs = [p for p in Q if p.bit_count() == 2]
    for p in pairs:
        U = close(p, Q)
        if any(q & U and q != p for q in pairs):
            return False
        d = 3*U.bit_count() - 4*(sum(bool(e & U) for e in Q) - 1)
        if d < 4 or (d < 6 and any(degree(Q, x) < 3 for x in bits(p))):
            return False
    return True


def first(H):
    U = reduce(or_, H)
    for v in bits(U):
        L = U ^ v
        for p in H:
            if p & v and p.bit_count() == 2:
                L &= p
        if not any(response(H, v, w) for w in bits(L)):
            return False
    return True


def canonical(T):
    # Explicit permutations only. 0 and 1 are the two root bits.
    U = reduce(or_, T, 3)
    L = {x: [e for e in T if x & e] for x in bits(U)}

    def label(C):
        while True:
            a = {x: (C[x], tuple(sorted(tuple(sorted(C[y] for y in bits(e ^ x)))
                                       for e in L[x]))) for x in L}
            order = {s: i for i, s in enumerate(sorted(set(a.values())))}
            D = {x: order[a[x]] for x in L}
            if len(order) == len(set(C.values())):
                break
            C = D
        if len(order) == len(L):
            return tuple(sorted(sum(1 << D[x] for x in bits(e)) for e in T))
        count = Counter(D.values())
        _, z = min((k, i) for i, k in count.items() if k > 1)
        return min(label({x: 2*r + (x == q) for x, r in D.items()})
                   for q in L if D[q] == z)
    return label({v: int(v > 2) for v in L})


@cache
def contacts(T):
    # A necessary set: paths between contacts may only use acyclic sites.
    def acyclic(x):
        arms = [e ^ x for e in T if e & x]
        rest = tuple(e for e in T if not e & x)
        return not any(close(s, rest) & t for s, t in combinations(arms, 2))
    good = sum(x for x in bits(reduce(or_, T, 3)) if acyclic(x))
    R = close(3 & good, tuple(e & good for e in T))
    return tuple(x for x in bits(R) if degree(T + (3,), x) < 3)


def sift(items):
    out = set()
    for n, T in items:
        H = T + (3,)
        assert reduce(or_, H) == (1 << n) - 1
        if allowed(H) and first(H):
            out.add((n, canonical(T)))
    return out


def join(X, Y, offset):
    # offset=2: zipper; offset=3: extra common opposite slot.
    for (a, P), (b, Q) in product(X, Y):
        for x, y in product(contacts(P), contacts(Q)):
            if offset == 2:
                extra = (13, 1 | (3 << (a+2)), 2 | (x << 2) | (y << (a+2)))
            else:
                extra = (25, 2 | (3 << (a+3)), 6 | (x << 3), 5 | (y << (a+3)))
            yield a + b + offset, (extra + tuple(e << offset for e in P)
                                   + tuple(e << (offset+a) for e in Q))


def attach(X, Y):
    for (a, P), (b, Q) in product(X, Y):
        for x in bits((1 << a) - 1):
            if degree(P + (3,), x) < 3:
                yield a + b, P + (x | (3 << a),) + tuple(e << a for e in Q)


def b7base(B6, A5):
    yield from attach(B6, A5)
    yield 5, (13, 22)
    for a, P in B6:
        for x in contacts(P):
            yield a+3, (13, (x << 2) | 2 | (1 << (a+2))) + tuple(e << 2 for e in P)
        for b, Q in B6:
            for x, y in product(contacts(P), contacts(Q)):
                # Dual internal ports: identify the separating site.
                def rename(e):
                    return sum((x << 2) if v == y else
                               (v << (a+2)) if v < y else (v << (a+1))
                               for v in bits(e))
                yield a+b+1, (13, rename(3) | 2) + tuple(e << 2 for e in P) + tuple(map(rename, Q))


def four_ports():
    # Four alternating external contacts. Total path length exactly two.
    for blue in (((0, 2), (1, 3)), ((0, 1), (2, 3))):
        for lengths in product(range(3), repeat=4):
            if sum(lengths) != 2:
                continue
            X, Y, T = [], [], []
            i = 2
            for k in lengths:
                v = 1 << i
                i += 1
                X.append(v)
                for _ in range(k):
                    T.append(v | (3 << i))
                    v = 1 << i
                    i += 2
                Y.append(v)
            T.extend((1 | X[0] | X[1], 1 | X[2] | X[3]))
            T.extend(2 | Y[a] | Y[b] for a, b in blue)
            yield i, tuple(T)


def profile(S):
    return dict(sorted(Counter(n for n, T in S).items()))


def cores():
    B6 = sift([(2, ()), (6, (13, 22, 56))])
    while extra := sift(join(B6, B6, 2)) - B6:
        B6 |= extra
    assert profile(B6) == {2: 1, 6: 2, 10: 2, 14: 3}
    A5 = sift(join(B6, B6, 3))
    assert profile(A5) == {7: 1, 11: 2, 15: 3}
    R = B6 | sift(four_ports()) | sift(attach(A5, A5))
    B7 = sift(b7base(B6, A5))
    stage = []
    while B7:
        stage.append(len(B7))
        R |= sift(join(B7, B6, 3))
        B7 = sift(join(B7, B6, 2))
    assert stage == [231, 177, 36]
    assert profile(R) == {2: 1, 6: 2, 10: 9, 14: 14, 18: 23, 22: 52, 26: 73, 30: 51}
    print("B6, A5:", profile(B6), profile(A5))
    print("B7 generations, A6:", stage, profile(R))
    return A5, R


def primitive_marks(n, T):
    H = T + (3,)
    low = [x for x in bits((1 << n) - 1) if degree(H, x) < 3]
    for sites in combinations(low, 3):
        f = sum(sites)
        if f in H or f & 3 == 3:
            continue
        M = [e for e in T if (e & f).bit_count() == 2]
        if not 1 <= len(M) <= 2:
            continue
        line = reduce(or_, M, f)
        if any((e & line).bit_count() >= 2 for e in H if e not in M):
            continue
        K = tuple(e for e in H if e not in M) + (f,)
        if allowed(K) and first(K):
            yield f


def twins(n, T):
    H = T + (3,)
    low = [x for x in bits((1 << n) - 1) if degree(H, x) < 3]
    for e in T:
        for x, y in combinations([z for z in low if z & e], 2):
            for b in low:
                if b & e:
                    continue
                line = e | b
                if any((h & line).bit_count() >= 2 for h in H if h != e):
                    continue
                f = x | y | b
                K = tuple(h for h in H if h != e) + (f,)
                if not all(any(response(H, v, w) and response(K, v, w)
                               for w in bits(line ^ v)) for v in (x, y)):
                    continue
                if allowed(K):
                    yield e, f


def shell_free_marks(n, T):
    H = T + (3,)
    need = (n-2) // 4
    options = {}
    for e, f in twins(n, T):
        options.setdefault(e, []).append(f)

    def search(order, seen=()):
        if len(seen) >= need:
            return True
        for i, e in enumerate(order):
            if len(order) - i + len(seen) < need:
                break
            for f in options[e]:
                if any(((e | f) & (p | q)).bit_count() > 1 for p, q in seen):
                    continue
                J = H + (f,) + tuple(q for p, q in seen)
                if any(degree(J, x) > 3 for x in bits(f)):
                    continue
                if search(order[i+1:], seen + ((e, f),)):
                    return True
        return False
    return search(sorted(options, key=lambda e: len(options[e])))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit("Use standard Python without -O.")
    shell()
    topologies()
    A5, A6 = cores()
    for n, T in A5:
        assert not list(primitive_marks(n, T))
    for n, T in A6:
        if n > 2:
            assert not shell_free_marks(n, T)
    print("No internal A5 mark; no shell-free A6 overpayment (except n=2)")
