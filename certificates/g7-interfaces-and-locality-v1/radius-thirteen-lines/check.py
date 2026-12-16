"""Finite lemmas for the 13-line obstruction. Python 3, no external packages."""
from collections import Counter
from itertools import combinations, combinations_with_replacement, product


def check_holes():
    # The pre-denied point is 0. Identify every other four-point set which
    # together with 0 leaves two incompatible vacancies in some real seven.
    offsets = sorted(set(range(-6, 7)) - {0})
    bad = set()
    for a in range(-6, 1):
        window = set(range(a, a+7))
        for x, y in combinations(sorted(window - {0}), 2):
            if y-x > 3:
                bad.add(frozenset(window - {0, x, y}))
    assert len(bad) == 30

    def group(S, hazards):
        if not hazards:
            r = sorted(S)
            return tuple(zip(r[::2], r[1::2]))
        target = min(hazards, key=lambda f: len(f & S))
        for x, y in combinations(sorted(target & S), 2):
            g = {x, y}
            child = group(S-g, [h for h in hazards if not g <= h])
            if child is not None:
                return ((x, y),) + child
        return None

    cases = binary = 0
    for eight in combinations(offsets, 8):
        S = set(eight)
        pairs = group(S, [h for h in bad if h <= S])
        assert pairs is not None and len(pairs) == 4
        assert sorted(v for e in pairs for v in e) == list(eight)
        # Independent scan of the 16 extremal assignments per matching.
        for denials in product(*pairs):
            D = {0, *denials}
            assert len(D) == 5
            for a in range(max(D)-6, min(D)+1):
                h = set(range(a, a+7))-D
                assert len(h) == 2 and max(h)-min(h) <= 3
            binary += 1
        cases += 1
    assert (cases, binary) == (495, 7920)
    return cases, binary


def incidences(a, b, c):
    """All labelled linear triple systems with one line in each class."""
    triples = list(product(*(tuple((d,i) for i in range(n))
                             for d,n in enumerate((a,b,c)))))

    def rec(T, pos):
        yield T
        for j in range(pos, len(triples)):
            e = triples[j]
            if all(len(set(e) & set(earlier)) <= 1 for earlier in T):
                yield from rec(T+(e,), j+1)
    return rec((), 0)


def choose(T, sizes):
    # Appoint one distinct denied line per residual triple. Compute the
    # number of extra ordinary intersections to secure in the worst case.
    degree = Counter(line for e in T for line in e)
    best = None
    for victims in product(*T):
        if len(set(victims)) != len(T):
            continue
        gifts = sum(max(0, 13-sizes[l[0]]-degree[l]-9) for l in victims)
        if best is None or gifts < best:
            best = gifts
        if best == 0:
            break
    assert best is not None
    return best


def check_families():
    out = Counter()
    incidence_types = 0
    for sizes in combinations_with_replacement(range(14), 4):
        if sum(sizes) != 13:
            continue
        a, b, c, d = sizes
        if d == 4:
            assert sizes in [(1,4,4,4), (2,3,4,4), (3,3,3,4)]
            continue
        incidence_types += 1
        for T in incidences(a,b,c):
            g = choose(T, sizes)
            if d >= 7:
                # A line needing a gift has >=10 distinct shared points.
                # At most 6 of them can have any other A/B/C role.
                assert g <= 2 and 10-(13-d) >= g and 13-d + 1 <= 8
            elif g:
                assert g == 1 and a == b == 2 and c in (3,4)
                assert len(T)==2 and T[0][2]==T[1][2]
                assert T[0][0]!=T[1][0] and T[0][1]!=T[1][1]
            out[(d>=7,g)] += 1
    return incidence_types, dict(sorted(out.items()))


def check_fractional():
    # Weights in sixths. At a triple in (2,3,4,4), the size-3 family
    # may raise its weight from 1/2 to 1 only on a triple missing A.
    records = 0
    for sizes in [(1,4,4,4), (2,3,4,4), (3,3,3,4)]:
        def weight(s, deg):
            if s <= 2:
                return 6
            if s == 4:
                return 3 if deg == 3 else 0
            return 4 if sizes == (3,3,3,4) and deg == 3 else 3
        for deg in (3,4):
            for I in combinations(range(4), deg):
                cost = sum(weight(sizes[i], deg) for i in I)
                if sizes == (2,3,4,4) and I==(1,2,3):
                    cost += 3
                assert cost <= 12
        for s in set(sizes):
            k = 13-s
            for t, q in product(range(k+1), repeat=2):
                if 2*t + 3*q > k:
                    continue
                # t triple points, q quadruple points. Distinct shared
                # points n <= k-t-2q. Round the retained demand down.
                w = t*weight(s, 3) + q*weight(s, 4)
                if sizes==(2,3,4,4) and s==3 and (t,q)==(3,0):
                    assert t > sizes[0]
                    w += 3
                f = t+q - w//6
                n = k-t-2*q
                assert 0 <= f <= n
                assert f == 0 or n+f <= 8 or (f == 1 and n<=9)
                records += 1
    return records


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit("run with assertions enabled")
    print('local placements, binary assignments:', check_holes())
    print('large family signatures, grants:', check_families())
    print('balanced family budgets:', check_fractional())
