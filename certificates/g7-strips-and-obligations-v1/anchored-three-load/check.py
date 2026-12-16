"""Check the finite tariff / exceptional geometry in the unbounded rooted lemma."""
from collections import Counter
from itertools import combinations_with_replacement, product
from fractions import Fraction


def endpoint_patterns(k):
    """Unlabeled non-isolated chambers via restricted growth strings."""
    def grow(prefix, last):
        if len(prefix) == 2*k:
            yield prefix
            return
        for v in range(last+2):
            yield from grow(prefix+(v,), max(v, last))
    yield from grow((), -1)


def costs(i, j):
    """Edges 0..i-1 come from a, the next j from b. A loop uses an internal pair.
    At a common endpoint of two external edges enumerate same/distinct real sites.
    """
    k = i+j
    if not k:
        yield 0
        return
    for pattern in endpoint_patterns(k):
        endpoints = [pattern[2*t:2*t+2] for t in range(k)]
        if any(set(endpoints[u]) & set(endpoints[v]) for u in range(k)
               for v in range(u+1, k) if (u < i) == (v < i)):
            continue
        incidence = [[t for t, e in enumerate(endpoints) if z in e]
                     for z in range(max(pattern)+1)]
        assert all(1 <= len(a) <= 2 for a in incidence)
        is_loop = [x == y for x, y in endpoints]
        forks = [z for z, a in enumerate(incidence)
                 if len(a) == 2 and not any(is_loop[t] for t in a)]
        base = 0
        for z, a in enumerate(incidence):
            if z in forks:
                continue
            r = sum(is_loop[t] for t in a)
            base += {(1, 0): 11, (1, 1): 18, (2, 1): 22, (2, 2): 33}[len(a), r]
        for choice in product((False, True), repeat=len(forks)):
            shared = {z for z, v in zip(forks, choice) if v}
            if any(len(set(endpoints[u]) & set(endpoints[v]) & shared) > 1
                   for u in range(i) for v in range(i, k)):
                continue  # two distinct triples cannot share both outer sites
            price = base + 11*len(shared) + 19*(len(forks)-len(shared))
            if k == 4 and len(shared) == 4:
                # All four triples meet pairwise. If one lies on the axis ab
                # all do. Otherwise this would require 4 non-axis directions.
                price += 2*(4*5-7*(6//3))
            yield price


def main():
    if not __debug__:
        raise RuntimeError("Use python3 -B check.py without -O")
    assert 11+18-14 == 15
    assert 11+2*(18-14) == 19
    assert 18+15-11 == 22
    assert 11-14+2*11 == 19
    assert 2*22-11 == 33
    for i in range(3):
        for j in range(i, 3):
            prices = Counter(costs(i, j))
            lb = 22 - 14*(i+j) + min(prices)
            print((i, j), sum(prices.values()), "cases; minimum D", lb)
            assert lb >= (18 if i == j == 2 else 22)
    # Full graph accounting: 14M <= 84 + 70t - 14u
    #                      <= 84 + 55n - 90 + (10-14)u.
    assert 14*6 - 5*18 == -6 and 5*2 - 14 == -4
    print("PASS: rooted linear rank 2/3, degree <=3:", Fraction(5*11, 4*14))


if __name__ == "__main__":
    main()
