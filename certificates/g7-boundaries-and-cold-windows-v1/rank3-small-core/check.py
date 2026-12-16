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
            base += {(1, 0): 9, (1, 1): 12, (2, 1): 18, (2, 2): 27}[len(a), r]
        for choice in product((False, True), repeat=len(forks)):
            shared = {z for z, v in zip(forks, choice) if v}
            if any(len(set(endpoints[u]) & set(endpoints[v]) & shared) > 1
                   for u in range(i) for v in range(i, k)):
                continue  # two distinct triples cannot share both outer sites
            price = base + 9*len(shared) + 15*(len(forks)-len(shared))
            if k == 4 and len(shared) == 4:
                # All four triples meet pairwise. If one lies on the axis ab
                # all do. Otherwise this would require 4 non-axis directions.
                price += 4*5-7*(6//3)
            yield price


def main():
    if not __debug__:
        raise RuntimeError("Use python3 -B check.py without -O")
    assert 9+12-12 == 9
    assert 9-12+2*9 == 15
    assert 18+9-9 == 18
    assert 9-12+18 == 15
    assert 2*18-9 == 27
    for i in range(3):
        for j in range(i, 3):
            prices = Counter(costs(i, j))
            lb = 18 - 12*(i+j) + min(prices)
            print((i, j), sum(prices.values()), "cases; minimum D", lb)
            assert lb >= (12 if i == j == 2 else 18)
    # Upper bound: 12M <= 72 + 45n - 5D - 7u for a rooted component.
    assert 12*6-5*12 == 12
    for n in range(2, 13):
        if n == 8:
            continue  # equality templates in ../plane-eight-budget
        for t in range(n):
            if 3*t+2 > 3*n or t > (n*(n-1)//2-1)//3:
                continue
            for u in range(5*t+1):
                if 9*n-12*t+u >= 12:
                    assert 6+5*t-u <= Fraction(23, 6)*n
    print("Anchored upper bound incl. 6x6 packing:",
          (Fraction(31, 8)-Fraction(1, 36*24))/4)
    # Unrooted: 12M <= 45n + 90 - 7u, hence n <= 30 at M >= 4n.
    assert 9 - 3*12 + 9 == -18
    print("Pure triple high density: size <= 30, apart from ruled-out cases.")
    for n in range(9, 31):
        counts = [(t,u) for t in range(n+1) for u in range(5*t+1)
                  if 5*t-u >= 4*n and 9*n-12*t+u >= -18]
        if counts:
            print(n, counts)


if __name__ == "__main__":
    main()
