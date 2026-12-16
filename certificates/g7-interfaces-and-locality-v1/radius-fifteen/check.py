"""Two missed replies per line: finite checks complementing the proof in README.
No input, board databases, extensions or solvers. Python 3.10+.
"""
from collections import Counter
from itertools import combinations, permutations, product


def admissible(n, marks, strikes):
    """Hypothetical white walls at -1,n. Ignore closed intervals of size <7."""
    return (n < 7 or len(marks) <= 2 + strikes or
            len(marks) == 3 + strikes and
            (set(range(3)) <= marks or set(range(n-3, n)) <= marks))


def response(n, b, x, strikes):
    a = b | {x}
    if admissible(n, a, strikes):
        return None
    if len(a) == 3 + strikes:
        interior = set(range(min(a), max(a))) - a
        return min(interior or {min(a)-1, max(a)+1}, key=lambda j: abs(j-x))
    assert len(a) == 4 + strikes
    if not {0, 1, 2} <= b:
        return n-1-response(n, {n-1-u for u in b}, n-1-x, strikes)
    others = sorted(a - {0, 1, 2})
    if not strikes:
        return 4 if x == 3 else x-1
    d, e = others
    if e == d+1:
        return 5 if d == 3 else d-1
    return x+1 if x == d else x-1


def independent_matching_test(n, b):
    """Exact interval hitting, not the constructive matching rule of the proof."""
    free = set(range(n))-b
    choices = [{(i, j) for i in row for j in row if i < j <= i+3}
               for z in range(n-6)
               for row in [free.intersection(range(z, z+7))]]

    def visit(todo):
        if not todo:
            return True
        for p in min(todo, key=len):
            left = [{q for q in h if not set(q).intersection(p)}
                    for h in todo if p not in h]
            if visit(left):
                return True
        return False
    return visit(choices)


def intervals():
    count = 0
    for n in range(7, 19):
        matched = set()
        for s in range(2):
            for m in range(4+s):
                for a in combinations(range(n), m):
                    b = set(a)
                    if not admissible(n, b, s):
                        continue
                    for x in set(range(n))-b:
                        count += 1
                        z = b | {x}
                        y = response(n, b, x, s)
                        if y is None:
                            assert admissible(n, z, s)
                        else:
                            assert 0 <= y < n and y not in z and 1 <= abs(x-y) <= 3
                            assert admissible(y, {i for i in z if i < y}, s)
                            assert admissible(n-y-1, {i-y-1 for i in z if i > y}, s)
                        # Skip this reply instead.
                        assert admissible(n, z, s+1)
                        if s and frozenset(z) not in matched:
                            assert independent_matching_test(n, z)
                            matched.add(frozenset(z))
    return count


def ledgers():
    """Abstract instant before the M service; allow even non-realizable incidences.

    L,M have directions 0,1 by relabeling. A high auxiliary line is encoded
    by its off-axis set, actual Black intersections with L,M and direction.
    """
    totals = Counter()
    for k in range(5):
        lines = []
        for size in range(2, k+1):
            for ext in combinations(range(k), size):
                for l, m in product(range(2), repeat=2):
                    for d in range(4):
                        if l and d == 0 or m and d == 1:
                            continue
                        if size+l+m >= 4:
                            lines.append((frozenset(ext), l, m, d))

        def num(a):
            E,l,m,_ = a
            return len(E)+l+m

        def distinct(a,b):
            common = a[0] & b[0]
            return len(common) <= 1 and (not common or a[3] != b[3])

        for D in lines:
            if not D[2]:
                continue
            # B serves the earlier L event; it can be D only if D has
            # already been served at its own fourth stone or later.
            earlier = [u for u in lines if u[1] and distinct(u,D)]
            if D[1] and num(D) >= 5:
                earlier.append(D)
            for B in earlier:
                others = [Z for Z in lines if distinct(D,Z) and distinct(B,Z)]
                if num(D) >= 5:
                    # If D has already missed twice, who won its second miss?
                    if B == D:
                        if num(D) == 5:
                            # D took both its fourth and fifth turns, so had
                            # no rank-4 occasion for a second strike.
                            totals['D twice: insufficient turns'] += 1
                        else:
                            assert not others and num(D) == 6
                            # Both intersections were wins for D.
                            totals['D twice: same helper'] += 1
                    else:
                        assert k == 4 and num(B) == 4 and num(D) == 5 and not others
                        assert D[1] and D[0] & B[0]
                        # Both L and B have only the earlier joint fourth
                        # event; D meets B at an exterior point, not on L.
                        totals['D twice: distinct helpers'] += 1
                # If D has missed only once it needs a doubly missed ally C.
                if not D[1] and D[3] != 0:      # possibly C=L
                    assert k == 4 and B != D and num(B) == num(D) == 4
                    assert not others and {B[3], D[3]} == {2,3} and D[0] & B[0]
                    # All four helpers/axes expend their only rank-4
                    # service at the two indicated events. No rank-3 loss
                    # of the top-ranked direction is possible.
                    for order in permutations(range(4)):
                        assert not all(any(order.index(j) < order.index(h)
                                           for j in range(4))
                                       for h in (0,1,B[3],D[3]))
                    totals['C is L'] += 1
                for C in [B] + others:
                    if C[0] & D[0] or C[3] == D[3]:
                        continue
                    assert k == 4 and C == B and C != D and num(C) == 4
                    # C's own fourth event received service. It cannot
                    # already have missed twice at T.
                    totals['C different'] += 1
    return dict(totals)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    print('states x next stone', intervals())
    print('priority exclusions', ledgers())
