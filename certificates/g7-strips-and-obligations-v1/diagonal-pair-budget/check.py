"""A nonperiodic obstruction for the 232 geometry. Only exact integer tests."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
import geometry as g


def bits(n):
    while n:
        b = n & -n
        yield b
        n -= b


def live(f):
    m = 0
    for e in f:
        m |= e
    return m


def play(f, black, white=0):
    return frozenset(e & ~black for e in f if not e & white)


@lru_cache(None)
def safe(f):
    """Finite Black-turn minimax. The White reply may ignore inactive cells."""
    if not f:
        return True
    if any(e.bit_count() < 2 for e in f):
        return False
    m = live(f)
    return all(any(safe(play(f, b, w)) for w in bits(m ^ b)) for b in bits(m))


@lru_cache(None)
def pinned(f, arm):
    """Black can fill arm with every reply forced inside, or win on f."""
    if not arm or not safe(f):
        return True
    m = live(f) | arm
    for b in bits(m):
        after = play(f, b)
        if safe(after):  # an external reply would not yet lose on f
            continue
        for w in bits(m ^ b):
            fw = play(after, 0, w)
            if not safe(fw):
                continue
            if w & arm or not pinned(fw, arm & ~b):
                break
        else:
            return True
    return False


@lru_cache(None)
def score(f, arm):
    if pinned(f, arm):
        return 0
    return 2 if safe(f | {arm}) else 1


def axial(q, m):
    e = g.points(q, m)
    return len({x for x, y in e}) == 1 or len({y for x, y in e}) == 1


def components():
    cells, games, slots, other = {}, {}, {}, set()
    for q, duties in g.W10:
        triples = [m for m in duties if axial(q, m) and m.bit_count() == 3]
        other.update(g.shape(g.points(q, m)) for m in duties
                     if axial(q, m) and m.bit_count() == 4)
        left = (1 << len(q)) - 1
        while left:
            region = left & -left
            while True:
                new = region | live(m for m in triples if m & region)
                if new == region:
                    break
                region = new
            a = len(cells)
            cells[a] = g.points(q, region)
            order = list(bits(region))
            games[a] = frozenset(sum(1 << k for k, b in enumerate(order) if m & b)
                                 for m in triples if m & region)
            for j, p in enumerate(cells[a]):
                slots[g.tag(p)] = (a, j, p)
            left ^= region
    return cells, games, slots, other


CELLS, GAMES, SLOTS, QUADS = components()
SE = (1, -1)


def locate(p):
    a, j, q = SLOTS[g.tag(p)]
    return (a, g.sub(p, q)), 1 << j


def joined(p, q):
    (a, u), first = locate(p)
    (b, v), second = locate(q)
    offset = 0 if (a, u) == (b, v) else len(CELLS[a])
    new = GAMES[a] | {m << offset for m in GAMES[b]} | {first | second << offset}
    return new, offset


def pair_key(p, k):
    return (*g.tag(p), k)


def pressure(target, elig):
    pieces = defaultdict(int)
    for p in target:
        key, bit = locate(p)
        pieces[key] |= bit
    base = {key: score(GAMES[key[0]], piece) for key, piece in pieces.items()}
    budget = sum(base.values()) - 2
    assert budget >= 0
    candidates = set()
    for a, u in pieces:
        for origin in CELLS[a]:
            x = g.add(origin, u)
            for k in range(1, 7):
                candidates.add((x, k))
                candidates.add((g.step(x, SE, -k), k))
    loss = Counter()
    for p, k in candidates:
        label = pair_key(p, k)
        if label not in elig:
            continue
        q = g.step(p, SE, k)
        h, off = joined(p, q)
        s, t = locate(p)[0], locate(q)[0]
        old = sum(base.get(j, 0) for j in {s, t})
        new = score(h, pieces.get(s, 0) | pieces.get(t, 0) << off)
        assert old >= new
        # Distinct physical pair locations are summed before price comparison.
        loss[label] += old - new
    return budget, loss


# NE starts, followed by two optional four-point targets.
P = [(0, -2), (0, -7), (3, -7), (1, -10), (2, 0), (2, -5)]
NE = [g.line(p, (1, 1)) for p in P]
EXTRA = [tuple(g.step(p, d, i) for i in range(4))
         for p, d in [((4, 2), (1, 0)), ((4, -3), (0, 1))]]


def verify(rows, elig, weights, tariffs, scale, goal):
    costs = Counter()
    used = 0
    for weight, (budget, coeff) in zip(weights, rows):
        used += weight * budget
        costs.update({pair: weight * val for pair, val in coeff.items()})
    prices = [[int(i) for i in row] for row in tariffs.split()]
    assert len(prices) == 10 and all(len(row) == 6 for row in prices)
    assert max(map(max, prices)) <= scale
    for (r, h, k) in elig:
        billed = sum(prices[r][(h-j) % 6] for j in range(7-k))
        assert costs[r, h, k] >= billed, (r, h, k, costs[r, h, k], billed)
    unused = sum(scale - t for row in prices for t in row)
    assert used + unused == scale * goal
    print('pair-witnessed SE upper:', used, '+', unused, 'over', scale, '=', goal, '/60')


def main():
    g.check()
    assert all(safe(frozenset(duties)) for q, duties in g.W10)
    old = set()
    for q, duties in g.W10:
        for m in duties:
            if m.bit_count() != 2:
                continue
            a, b = sorted(g.points(q, m))
            if g.sub(b, a) == SE:
                old.add(pair_key(a, 1))
    assert len({r for r, h, k in old}) == len(old) == 8
    assert len(GAMES) == 20 and sum(map(len, GAMES.values())) == 22
    assert len(SLOTS) == 60 and all(map(safe, GAMES.values()))
    assert all(g.shape(e) in QUADS for e in EXTRA)
    assert len({g.shape(e) for e in NE}) == 6
    elig = set()
    for r, h, k in product(range(10), range(6), range(1, 7)):
        p = (h, r-h)
        if safe(joined(p, g.step(p, SE, k))[0]):
            elig.add(pair_key(p, k))
    assert len(elig) == 212
    rows = [pressure(e, elig) for e in NE + EXTRA]
    print('base pressure budgets:', [b for b, _ in rows])
    verify(rows, elig, (5, 5, 1, 1),
           '000000 222202 002200 222202 012002 000000 022222 002200 022222 202100', 2, 55)
    verify(rows, elig, (2, 2, 1, 1, 1, 1, 1, 1),
           '000000 111111 001111 111111 111101 000000 111111 011101 111111 111110', 1, 54)
    # A lattice-periodic selection cannot join a component to another
    # translate of itself: a translated second pair would touch it again.
    periodic = set()
    for r, h, k in elig:
        p = (h, r-h)
        a, u = locate(p)[0]
        b, v = locate(g.step(p, SE, k))[0]
        if a != b or u == v:
            periodic.add((r, h, k))
    assert len(periodic) == 156 and old <= periodic
    prows = []
    for start, divisor in [((0, -11), 1), ((3, 1), 2), ((3, -4), 2)]:
        b, ds = pressure(g.line(start, (1, 1)), elig)
        prows.append((b // divisor, Counter({e: v // divisor for e, v in ds.items()})))
    assert [b for b, _ in prows] == [3, 2, 2]
    verify(prows, periodic, (3, 6, 6),
           '000000 111111 111111 111111 111111 000000 111111 111000 111111 111111', 1, 48)
    print('PASS')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    main()
