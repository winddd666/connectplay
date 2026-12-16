"""Complementary virtual ports on two disjoint sevens. Python 3, no packages."""
from collections import Counter
from functools import lru_cache
from itertools import combinations, product
from math import comb, factorial


def subsets(mask):
    """Singleton submasks."""
    while mask:
        b = mask & -mask
        yield b
        mask -= b


def game(n, targets):
    """No symmetry, dominance, or pass pruning other than playing a free White."""
    full = (1 << n) - 1
    assert all(0 <= t <= full for t in targets)

    @lru_cache(None)
    def win(b, w):
        assert not (b & w)
        if any(t & b == t for t in targets):
            return False
        free = full ^ (b | w)
        return all(answer(b, w, x) is not None for x in subsets(free))

    @lru_cache(None)
    def answer(b, w, x):
        assert not ((b | w) & x)
        bb = b | x
        free = full ^ (bb | w)
        for y in subsets(free):
            if win(bb, w | y):
                return y
        return 0 if not free and win(bb, w) else None

    return win(0, 0), answer


# Remove eight padding pairs. Coordinates on the left then on the right.
L = [(0, i) for i in range(4)]
R = [(6, 0), (5, 0), (6, 1), (5, 1), (7, 0), (6, 2)]
LINES = [[(x, y) for x in range(7)] for y in (0, 1)]
PADS = [((x, y), (x, -1 if y == 0 else 2)) for y in (0, 1) for x in range(1, 5)]
F = [(7, 14), (19, 37)]
ARMS = [(1, 2), (3, 12)]
N = [4, 6]


def geometry():
    all_cells = L + R + [p for e in PADS for p in e]
    assert len(all_cells) == len(set(all_cells)) == 26
    for line in LINES:
        assert len(line) == 7 and set(line) <= set(all_cells)
    assert not set(LINES[0]) & set(LINES[1])
    for h, side in enumerate((L, R)):
        for j, line in enumerate(LINES):
            assert sum(1 << k for k, p in enumerate(side) if p in line) == ARMS[h][j]
        for t in F[h]:
            u = [q for k, q in enumerate(side) if t >> k & 1]
            assert any(len({p[d] for p in u}) == 1 and
                       max(p[1-d] for p in u) - min(p[1-d] for p in u) == 2
                       for d in (0, 1))
    assert all(a[0] == b[0] and abs(a[1] - b[1]) == 1 for a, b in PADS)
    joint = F[0] + tuple(t << N[0] for t in F[1])
    joint += tuple(a | x << N[0] for a, x in zip(*ARMS))
    assert game(10, joint)[0]
    # A, B+p, and X+p together with Y:
    assert not game(4, F[0] + (1,))[0]
    assert not game(5, F[0] + (2 | 16,))[0]
    assert not game(7, F[1] + (3 | 64, 12))[0]


def true(g, s):
    return any(c & s == c for c in g)


def all_gates(n):
    """All antichains of subsets = all monotone functions; include constants."""
    def extend(row, m):
        yield row
        for c in range(m, 1 << n):
            if not true(row, c):
                yield from extend(row + (c,), c + 1)
    return list(extend((), 0))


def local(h, g, k):
    # Bits 0,1 are contact events; higher bits are the k virtual points.
    n = N[h]
    goals = list(F[h])
    for c in g:
        goal = (c >> 2) << n
        for j in range(2):
            if c >> j & 1:
                goal |= ARMS[h][j]
        goals.append(goal)
    return game(n + k, tuple(goals))


def certificate(g, u, k):
    for mask in range(1 << k):
        for bit in (1, 2):
            if not (true(g, bit | mask << 2) or
                    true(u, bit | (((1 << k) - 1) ^ mask) << 2)):
                return False
    return True


def compare(k):
    gates = all_gates(k + 2)
    assert len(gates) == (6, 20, 168)[k]
    sides = [[g for g in gates if local(h, g, k)[0]] for h in (0, 1)]
    good = [(g, u) for g, u in product(*sides) if certificate(g, u, k)]
    assert bool(good) == (k == 2)
    if k == 1:
        assert list(map(len, sides)) == [4, 12]
    if k == 2:
        assert set(good) == {((5, 14), (5, 6, 10)), ((9, 14), (6, 9, 10))}
        # If each contact uses just one port, either shared or distinct,
        # both ends must use the same port. Include constant choices too.
        masks = [set(), {0}, {1}, {2}]
        for x, y in product(masks, repeat=2):
            g = tuple((1 << i) | (t << 2) for i, a in enumerate((x, y)) for t in a)
            u = tuple((1 << i) | (t << 2) for i, a in enumerate((x, y))
                      for t in ({0} if not a else set() if a == {0} else a))
            assert certificate(g, u, 2)
            assert not (local(0, g, 2)[0] and local(1, u, 2)[0])
    print(k, 'ports;', len(gates), 'gates per side;', list(map(len, sides)),
          'locally safe;', len(good), 'compatible')


def replay():
    # Left A p, B p q ; right X p, Y p, Y q.
    g = ((5, 14), (5, 6, 10))
    assert certificate(*g, 2)
    games = [local(h, g[h], 2) for h in (0, 1)]
    assert all(w for w, _ in games)
    count = Counter()

    def walk(b, w):
        if sum(((b[i] | w[i]) & ((1 << N[i]) - 1)).bit_count() for i in range(2)) == 10:
            count['histories'] += 1
            return
        for home in (0, 1):
            for point in subsets(((1 << N[home]) - 1) & ~(b[home] | w[home])):
                bb, ww = b[:], w[:]
                x, h, hops = point, home, 0
                while True:
                    assert not ((bb[h] | ww[h]) & x)
                    y = games[h][1](bb[h], ww[h], x)
                    bb[h] |= x
                    assert all(t & bb[h] != t for t in F[h])
                    for a, u in zip(*ARMS):
                        assert not (a & bb[0] == a and u & bb[1] == u)
                    assert y and not ((bb[h] | ww[h]) & y)
                    ww[h] |= y
                    if y < 1 << N[h]:
                        break
                    hops += 1
                    assert hops <= 2
                    x, h = (y >> N[h]) << N[1-h], 1-h
                count[hops] += 1
                for i in (0, 1):
                    assert (bb[i] >> N[i]) == (ww[1-i] >> N[1-i])
                walk(bb, ww)

    walk([0, 0], [0, 0])
    assert count['histories'] == 3840
    paths = count['histories'] * comb(13, 5) * factorial(8) * 2**8
    assert paths == factorial(13) * 2**13
    print('core histories', count['histories'], 'moves by hops', [count[i] for i in range(3)])
    print('including padding by interleaving:', paths)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    geometry()
    for k in range(3):
        compare(k)
    replay()
    print('PASS')
