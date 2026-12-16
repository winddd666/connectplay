"""Check the physical continuations and coefficient arithmetic, not by simulation."""
from itertools import product
from collections import Counter
from fractions import Fraction as F

L = 12
DIR = [(1, 0), (0, 1), (1, 1), (1, -1)]


def step(p, d, k):
    return (p[0]+k*d[0], p[1]+k*d[1])


def dist(p, q):
    return max(abs(x-y) for x, y in zip(p, q))


def anchor(p):
    return not any(x % 2 for x in p)


def check_costs():
    # Count in half units. The checker distinguishes every physical window.
    for x, y in product(range(2), repeat=2):
        point = x, y
        hits = {}
        for dx, dy in DIR:
            for k in range(7):
                start = step(point, (dx, dy), -k)
                if anchor(start):
                    hits[start, dx, dy] = 1 if dx*dy else 2
        assert sum(hits.values()) == (24 if anchor(point) else 6)
    # Numbers of windows, respectively 2n(n-3) and 2(n-3)^2.
    for n in (L, 2*L, 3*L, 4*L):
        counts = Counter()
        for i, j in product(range(n), repeat=2):
            for dx, dy in DIR:
                if all(0 <= u < n for u in step((i, j), (dx, dy), 3)):
                    counts[abs(dx*dy)] += 1
        assert counts == {0: 2*n*(n-3), 1: 2*(n-3)**2}
        assert 6*n*n-2*counts[0]-counts[1] == 24*n-18


def resolve(p, gaps, early_costs, maximum, kind):
    # After Black p only two gaps remain. Every White move is a hit in
    # one of them or the "other" case (including a pass, or off-board).
    x, y = gaps
    assert not anchor(x) and not anchor(y)
    assert x != y and p not in gaps
    for white in [x, y, None]:
        if white is None:
            # Take x. The only saving White is y now.
            cost = early_costs + 1
            distance = dist(x, y)
            assert distance == (2 if kind == 'D' else 4)
        else:
            cost = early_costs
            distance = dist(p, white)
            assert distance in ((3, 5) if kind == 'D' else (2,))
        assert 2 <= distance <= 5 and cost <= maximum
        for r in [2, 3]:
            if distance <= r:
                if kind == 'C':
                    assert white and distance == 2
                elif r == 2:
                    assert white is None and distance == 2
                else:
                    assert distance in [2, 3]


def check_finishes():
    # The chosen D is between two adjacent early corners and two late ones.
    center = (1, 1)
    for side in range(4):
        d = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        arms = []
        for v in (d[side], d[(side+1) % 4]):
            line = [step(center, v, k) for k in range(-1, 6)]
            late, z, early, x, a1, y, a2 = line
            assert z == center and all(map(anchor, [late, early, a1, a2]))
            arms.append((late, x, y))
        assert not set(arms[0]) & set(arms[1])
        # After playing D, *any* initial White response leaves a clean arm.
        for white in [*arms[0], *arms[1], None]:
            late, x, y = next(row for row in arms if white not in row)
            resolve(late, (x, y), 1, 2, 'D')
    for d in DIR:
        line = [step((0, 0), d, k) for k in range(7)]
        assert all(map(anchor, line[::2]))
        x, p, y = line[1::2]
        assert not anchor(p)
        resolve(p, (x, y), 1, 2, 'C')
        # If exactly two gaps were open, take one. If fewer, already won
        # or win outright. The two-gap defense costs one aligned far reply.
        for a, b in [(x, p), (p, y), (x, y)]:
            assert dist(a, b) in [2, 4]
            if dist(a, b) <= 3:
                assert dist(a, b) == 2


def accounting():
    # P=far anchor; D,C=terminal midpoint replies to the two tactics;
    # M=any other far reply; each row is one unit of that category.
    for spatial, target in [(False, [13, 25, 13, 1]), (True, [19, 25, 13, 7])]:
        totals = []
        for kind in 'PDCM':
            A = int(kind in 'PD')  # at most one near preemption per D
            Q = int(kind in 'DC')
            W_excess = -A + (Q+1 if spatial else 2*Q)
            # Max 6 half units per White, 18 extra if at an anchor,
            # and at most one exceptional block for this far arrival.
            totals.append(6*W_excess + 18*A + 1)
        assert totals == target
    # For translated patches, crossing tactics are within an inner strip
    # of width 6. Outside Black moves paying nearby are in a one-point ring.
    for n in [L, 2*L, 3*L]:
        s = 2*n-1
        assert s*s-(s-12)**2 == 48*n-168
        assert (s+2)**2-s*s == 8*n
    assert 24+6*(48+8) == 360
    rate = F(1, 25*L**2+2)
    space = F(1, 100*L**2)
    assert (rate, space) == (F(1, 3602), F(1, 14400))
    print('liminf(time) >=', rate, 'lower spatial density >=', space)
    for m in [301, 601, 1001]:
        n = L*m
        required = (m*m-24*n+18+24)//25
        print('side', n, 'forced far replies', required,
              'or seven by Black', n*n+2*required+4)


if __name__ == '__main__':
    assert __debug__, 'run with assertions enabled'
    check_costs()
    check_finishes()
    accounting()
