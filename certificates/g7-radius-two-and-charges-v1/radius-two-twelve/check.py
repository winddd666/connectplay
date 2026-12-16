"""Check the two transverse configurations in the R=2, twelve-move proof."""
from itertools import product, permutations, combinations
from collections import Counter

DIRECTIONS = (1, 1j, 1+1j, 1-1j)
BAD = (0, 1, 3, 4)
WINGS = [frozenset(t-u for t in BAD if t != u) for u in BAD]


def wings(p, d):
    return [frozenset(p+d*x for x in w) for w in WINGS]


def integral(t):
    return t == int(t.real)


def crossing(x, a, y, b):
    if a == b:
        return None
    t = ((y-x)/b).imag / (a/b).imag
    if integral(t):
        return x + a*t
    return None


def main():
    if not __debug__:
        raise SystemExit('Enable assertions')
    # A normalized triple has at most one critical completion.
    assert len({frozenset(x-min(w) for x in w) for w in WINGS}) == 4
    counts = Counter()
    pair_shapes = set()
    for a, b in permutations(DIRECTIONS, 2):
        for L, M in product(wings(0, a), wings(0, b)):
            counts['ordered wings'] += 1
            sides = [(x, y, d) for x, y, d in product(L, M, DIRECTIONS)
                     if integral((x-y)/d)]
            for (x, y, d), (s, t, e) in combinations(sides, 2):
                if x == s or y == t or d == e:
                    continue
                counts['two transverse sides'] += 1
                q = crossing(x, d, s, e)
                if q is None:
                    continue
                counts['integer crossing'] += 1
                def offsets(u, v, direction):
                    w = tuple(sorted(int(((z-q)/direction).real) for z in (u, v)))
                    return min(w, tuple(-x for x in w[::-1]))
                pair_shapes.add(tuple(sorted([offsets(x,y,d), offsets(s,t,e)])))
                assert not (any({x,y} <= w for w in wings(q,d))
                            and any({s,t} <= w for w in wings(q,e)))
            for trip in combinations(sides, 3):
                x, y, directions = zip(*trip)
                if len(set(x)) == len(set(y)) == 3:
                    counts['three transverse sides'] += 1
                    assert len(set(directions)) == 1
    assert counts['ordered wings'] == 192 and len(pair_shapes) == 4
    print(dict(counts))
    print('two-side offset shapes', sorted(pair_shapes))
    print('no double critical crossing or mixed-direction triple')


if __name__ == '__main__':
    main()
