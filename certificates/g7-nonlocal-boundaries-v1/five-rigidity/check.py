"""Classify the finite phase graph. No solver, data files or network."""
from collections import Counter
from itertools import permutations, product

if not __debug__:
    raise SystemExit("Assertions required")
Z = range(5)
R = (-1, 0, 1)
P = list(permutations(Z))


def short(v):
    return (v + 2) % 5 - 2


def admissible(a, b):
    """No simultaneous holes in the row and column interval systems."""
    return all(abs(short(x - a[y])) < 2 or abs(short(y - b[x])) < 2
               for x, y in product(Z, repeat=2))


def classify(a, b):
    positions = {}
    shape, centers = [], []
    for y, h in enumerate(a):
        k, = [r for r in R if abs(short(y - b[(h+r) % 5])) < 2]
        x = h + k
        ell = short(y - b[x % 5])
        centers.append((x, y))
        shape.append(int(k != 0) + int(ell != 0))
        tile = {(h+r, y) for r in R} | {(x, y-ell+r) for r in R}
        assert len(tile) == 5
        for i, j in tile:
            assert (i % 5, j % 5) not in positions
            positions[i % 5, j % 5] = (i-x, j-y)
    assert len(positions) == 25
    # Return an actual physical intersection, *not* its residue.
    def owner(i, j):
        dx, dy = positions[i % 5, j % 5]
        return i-dx, j-dy
    def singles(slope):
        return sum(len({owner(i+t, j+slope*t) for t in range(7)}) == 7
                   for i, j in product(Z, repeat=2))
    lost = (singles(1), singles(-1))
    if sorted(shape) == [0]*5:
        assert lost == (0, 0)
        assert any(len({(x + k*y) % 5 for x, y in centers}) == 1
                   for k in (-2, 2))
        return 'Lee'
    if sorted(shape) == [0, 1, 1, 1, 1]:
        assert lost == (5, 5)
        return 'mixed'
    assert shape == [2]*5
    assert lost in ((0, 25), (25, 0))
    slope = 1 if lost[0] else -1
    for x, y in centers:
        tile = [(x+i, y+j) for i, j in product(range(-2, 3), repeat=2)
                if owner(x+i, y+j) == (x, y)]
        assert len(tile) == len({j-slope*i for i, j in tile}) == 5
    return 'L+' if slope == 1 else 'L-'


def graph():
    edges = {(a, b): classify(a, b) for a, b in product(P, repeat=2)
             if admissible(a, b)}
    counts = Counter(edges.values())
    assert counts == dict(Lee=10, mixed=50, **{'L+': 10, 'L-': 10})
    for (a, b), label in edges.items():
        across = [v for (p, q), v in edges.items() if a == p or b == q]
        assert set(across) == {label}
        if label in ('Lee', 'mixed'):
            assert len(across) == 1
    print('PASS 120 x 120: isolated 10 Lee, 50 mixed; 20 L, common slope per component')


def charge():
    # Tiles use H = 012 and V = 034; the additional pair is 13.
    # Each script must force every White reply, even its last one.
    duties = [{0, 1, 2}, {0, 3, 4}, {1, 3}]
    scripts = [[(1, 3), (0, 2)], [(1, 3)], [(1, 3), (2, 0)],
               [(3, 1)], [(3, 1), (4, 0)]]
    for p, script in enumerate(scripts):
        B, W = set(), set()
        for b, w in script:
            assert b != w and not {b, w} & (B | W)
            B.add(b)
            assert any(not D & W and D-B == {w} for D in duties)
            W.add(w)
        assert p in B
    print('PASS all five single-site charges by at most two forced moves')


if __name__ == '__main__':
    charge()
    graph()
