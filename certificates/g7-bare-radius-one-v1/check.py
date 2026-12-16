"""Pure Python certificate: on the empty integer plane Black wins vs R=1."""
from itertools import product, combinations
from collections import Counter, defaultdict

# Coarse integer coordinates; a physical anchor is twice these coordinates.
UNIT = tuple(product(range(2), repeat=2))
MIX = [
    [(1, 2), (1, 3), (1, 4), (1, 5), (2, 3), (2, 4)],
    [(2, 3), (3, 2), (3, 3), (4, 2), (4, 3), (4, 4)],
    [(3, 3), (3, 4)],
    [(4, -1), (4, 0), (4, 1), (4, 2), (5, 0), (5, 1)],
    [(0, -1), (0, 0), (0, 1), (1, -1), (1, 0), (1, 1)],
    [(2, 4), (3, 4), (3, 5), (4, 3), (4, 4), (4, 5)],
    [(0, 4), (1, 4)],
    [(0, 3), (1, 3)],
    [(4, -1), (4, 0), (4, 1), (4, 2), (4, 3), (5, 3)],
    [(2, 3), (3, -1), (3, 0), (3, 1), (3, 2), (3, 3)],
    [(-1, 1), (0, 1), (1, 1), (2, 1), (3, 1), (3, 2)],
    [(4, 3), (4, 4)],
    [(3, 4), (3, 5), (4, 4), (4, 5), (5, 4)],
    [(-1, 3), (-1, 4), (0, 2), (0, 3), (0, 4), (0, 5)],
    [(-1, 0), (0, 0), (1, 0), (2, 0), (3, -1), (3, 0)],
    [(1, 2), (1, 3), (2, 3), (3, 3), (4, 3), (5, 3)],
    [(2, 2), (2, 3), (3, 1), (3, 2), (3, 3), (4, 1)],
    [(1, 0), (1, 1)],
    [(3, 0), (4, 0)],
    [(0, 1), (0, 2), (1, 1), (1, 2), (2, 1), (2, 2)],
    [(-1, 1), (0, 1), (0, 2), (1, 1), (1, 2)],
    [(1, 1), (2, 1), (2, 2), (3, 1), (3, 2)],
    [(3, 1), (4, 1), (4, 2), (4, 3), (5, 2), (5, 3)],
    [(1, 2), (1, 3), (2, 2), (2, 3), (3, 3)],
    [(1, 1), (1, 2), (1, 3), (2, 1), (2, 2)],
    [(2, 4), (2, 5), (3, 4), (3, 5), (3, 6)],
    [(1, 1), (1, 2), (1, 3), (1, 4), (1, 5), (2, 1)],
    [(2, 2), (2, 3), (3, 2), (3, 3), (4, 3), (5, 3)],
    [(1, 4), (1, 5), (2, 4), (2, 5), (3, 4)],
    [(4, 1), (4, 2), (5, 1), (5, 2), (6, 1)],
]


def marked(d, i, j):
    """D=(2i+1,2j+1); d gives one coordinate residue for each parity."""
    r = d[(i+j) % 2]
    return (i if r < 3 else j) % 3 == r % 3


def add(a, b):
    return tuple(x+y for x, y in zip(a, b))


def check_patterns():
    # Each 3x3 diagonal permutation is realized exactly once per parity.
    for parity in range(2):
        perms = set()
        for color in range(6):
            q = {(u, v) for u, v in product(range(3), repeat=2)
                 if marked((color, color), u+v+parity, u-v)}
            assert len(q) == 3 and all(len(set(t)) == 3 for t in zip(*q))
            perms.add(frozenset(q))
        assert len(perms) == 6
    # Read the 6x6 D representative, normalize strictly inside [7,24]^2.
    def word(d, x=0, y=0, swap=False):
        return tuple(marked(d, x+i, y+j)
                     for r, s in product(range(6), repeat=2)
                     for i, j in [(s, r) if swap else (r, s)])
    found = Counter()
    for d in product(range(6), repeat=2):
        images = {word(d, i, j, t) for i, j in product(range(11, 17), repeat=2)
                  for t in (False, True)}
        (canonical,) = [k for k in ((0, 0), (0, 1), (0, 3)) if word(k) in images]
        found[canonical] += 1
    assert list(found.values()) == [6, 12, 18]
    return found


def schedulable(orders):
    """Topological sort on anchors. Each test follows its six prerequisites."""
    todo = {a for early, late in orders for a in early | late}
    while todo:
        forbidden = set().union(*(late for early, late in orders if early & todo))
        ready = todo - forbidden
        if not ready:
            return False
        todo -= ready
    return True


def deadline_options(p, T):
    corners = {add(p, r) for r in UNIT}
    for a, b in combinations(sorted(corners & T), 2):
        if sum(abs(x-y) for x, y in zip(a, b)) != 1:
            continue
        late = corners - {a, b}
        early = set()
        for z in (a, b):
            e = tuple(2*(x-y)-1 for x, y in zip(z, p))
            assert tuple(x-s for x, s in zip(z, e)) in late
            early.update(tuple(x+k*s for x, s in zip(z, e)) for k in range(3))
        assert not early & late and len(early) == 6
        assert all(-4 <= x <= 8 for u in early | late for x in u)
        yield early, late


def obligation(d, tile):
    T = set(tile)
    assert len(tile) == len(T) and all(-2 <= x <= 6 for p in T for x in p)
    # For each distinct D, count all wholly internal D or one feasible deadline.
    D = {(x-i, y-j) for x, y in T for i, j in UNIT if marked(d, x-i, y-j)}
    full = 0
    options = []
    for p in sorted(D):
        if all(add(p, e) in T for e in UNIT):
            full += 1
        else:
            options.append([None, *deadline_options(p, T)])
    need = full + max(len(o) for choices in product(*options)
                      if schedulable(o := [z for z in choices if z is not None]))
    # Encode obligations on H rows 0..5 (variables 0..5) and V columns 0..5
    # (variables 6..11). Ignoring any other payments only helps White.
    score = defaultdict(Counter)
    for i, j in T:
        if (i+1, j) in T and 0 <= j < 6:
            score[j][i % 3] += 1
        if (i, j+1) in T and 0 <= i < 6:
            score[6+i][j % 3] += 1
    return len(T)-need, score


def cover(d, tiles):
    checks = [obligation(d, T) for T in tiles]
    # Every prefix of the 12 labels yielding an overload covers all its suffixes.
    def count(k, budgets):
        if min(budgets) < 0:
            return 3**(12-k)
        if k == 12:
            return 0
        return sum(count(k+1, [b-row.get(k, {}).get(v, 0)
                               for b, (_, row) in zip(budgets, checks)])
                   for v in range(3))
    covered = count(0, [cap for cap, row in checks])
    assert covered == 3**12
    print('D phase', d, 'witnesses', len(tiles), 'overloaded H/V words', covered)


def main():
    assert __debug__, 'checks require Python assertions'
    print('D normalizations', dict(check_patterns()))
    cover((0, 0), [[(0, j+k) for k in range(5)] for j in (-2, -1, 0)])
    cover((0, 1), [[(1, j), (1, j+1)] for j in (-2, 0, 2)])
    cover((0, 3), MIX)
    n = 15000
    needed = 2*n*(n-3) + (n-3)**2
    bad_bound = 2*(3*n*n-needed)
    blocks = (n//25)**2
    assert blocks == 360000 > bad_bound == 359982
    print('imperfect blocks required', blocks, 'excess-hit bound', bad_bound)
    print('Black horizon', n*n+4)


if __name__ == '__main__':
    main()
