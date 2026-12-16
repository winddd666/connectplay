"""Exact cost of changing the W11 gate matching; standard library only."""
from itertools import combinations, product
from pathlib import Path

assert __debug__
O, Q, E, N = (0, 0), (-1, 0), (1, 0), (0, 1)
BLACK, WHITE = {O, Q}, {E, N}
CORE = {(-1, -1), (0, -1), (1, -1)}
SHORT = set(product(range(-5, 6), range(-6, 8)))
TALL = list(product(range(-5, 6), range(-7, 8)))
MAX = set(TALL)-{(1, -7)}


def distance(p, q):
    return max(abs(p[0]-q[0]), abs(p[1]-q[1]))


def all_edges(points):
    for x, y in sorted(points):
        for u, v in ((1, 0), (0, 1), (1, 1), (1, -1)):
            e = {(x+i*u, y+i*v) for i in range(7)}
            if e <= points:
                yield e


def decode(code):
    marks = [TALL[i] for i in bytes.fromhex(code)]
    assert len(marks) % 2 == 0 and len(set(marks)) == len(marks)
    return frozenset(tuple(sorted(p)) for p in zip(marks[::2], marks[1::2]))


def replay():
    lines = Path(__file__).with_name('payments.txt').read_text().splitlines()
    edges = list(all_edges(MAX))
    seen = set()
    costs = set()
    old = None
    for row in lines:
        *args, code = row.split()
        pairs = decode(code)
        if args == ['OLD']:
            assert old is None and len(pairs) == 10
            old = pairs
            black, white = BLACK, WHITE
        else:
            x, y, a, b = map(int, args)
            t, p = (x, y), (a, b)
            assert t in MAX-(BLACK | WHITE) and p in CORE and t != p and t not in seen
            seen.add(t)
            black, white = BLACK | {t}, WHITE | {p}
            deleted = old-pairs
            active = {r for r in deleted if t not in r and p not in r}
            assert len(deleted) <= 7 and len(active) <= 6
            costs.add((len(deleted), len(active)))
        marks = {x for r in pairs for x in r}
        assert marks <= MAX-(black | white)
        assert all(min(distance(p, b) for b in black) <= 3 for p in marks)
        for e in edges:
            if e & white or any(a in e and b in e for a, b in pairs):
                continue
            assert not e & black and len(e & marks) <= 2
    assert seen == MAX-(BLACK | WHITE)
    assert {(6, 6), (7, 6)} <= costs
    print('Reachable third moves:', len(seen), 'at most 7 total deletions, 6 active.')
    return old


def indices(m):
    while m:
        t = m & -m
        yield t.bit_length()-1
        m ^= t


class Search:
    """Explore all obligation-driven witnesses extending disjoint seed pairs."""

    def __init__(self, black, white):
        self.pts = sorted(p for p in SHORT-(black | white)
                          if min(distance(p, b) for b in black) <= 3)
        self.id = {p: i for i, p in enumerate(self.pts)}
        self.hot = 0
        self.edges = []
        self.hit = [0]*len(self.pts)
        for e in all_edges(SHORT):
            if e & white:
                continue
            j = 1 << len(self.edges)
            if e & black:
                self.hot |= j
            self.edges.append(sum(1 << self.id[p] for p in e if p in self.id))
            for p in e:
                if p in self.id:
                    self.hit[self.id[p]] |= j
        self.nodes = 0

    def witnesses(self, seed=()):
        hit, edges = self.hit, self.edges
        trail = list(seed)

        def rec(free, due, one, two, paid):
            self.nodes += 1
            if not due:
                yield frozenset(trail)
                return
            size, candidates = 8, 0
            for j in indices(due):
                c = edges[j] & free
                if c.bit_count() < 2:
                    return
                if c.bit_count() < size:
                    size, candidates = c.bit_count(), c
            for i, k in combinations(indices(candidates), 2):
                touch = hit[i] | hit[k]
                guarded = paid | (hit[i] & hit[k])
                trail.append((self.pts[i], self.pts[k]))
                yield from rec(free ^ (1 << i) ^ (1 << k),
                               (due | (two & touch)) & ~guarded,
                               one | touch, two | (one & touch), guarded)
                trail.pop()

        f = (1 << len(self.pts))-1
        due = self.hot
        one = two = paid = 0
        for a, b in seed:
            i, k = self.id[a], self.id[b]
            assert i != k and f & (1 << i) and f & (1 << k)
            f ^= (1 << i) ^ (1 << k)
            touch = hit[i] | hit[k]
            paid |= hit[i] & hit[k]
            due = (due | (two & touch)) & ~paid
            one, two = one | touch, two | (one & touch)
        yield from rec(f, due, one, two, paid)


def uniqueness(old):
    game = Search(BLACK, WHITE)
    assert list(game.witnesses()) == [old]
    print('Only one obligation-driven witness at', game.nodes, 'nodes.')
    spare = sorted(set(game.pts)-{x for p in old for x in p})
    assert len(spare) == 32
    for p in combinations(spare, 2):
        assert next(game.witnesses([*old, p]), None) is None
    print('All 496 extra-pair seeds rejected; unique even with optional pairs.')


def forced(old, x, p, limit):
    t = x, 0
    black = BLACK | {t}
    for w in [None]+sorted(SHORT-(black | WHITE | {p})):
        # None represents a reply outside the short rectangle.
        assert next(Search(black, WHITE | {w}).witnesses(), None) is None
    game = Search(black, WHITE | {p})
    intact = sorted(e for e in old if t not in e and p not in e)
    assert len(intact)-limit == 6
    for seed in combinations(intact, limit+1):
        assert next(game.witnesses(seed), None) is None
    best = [seed for seed in combinations(intact, limit)
            if next(game.witnesses(seed), None) is not None]
    expected = {((-1, 1), (1, -1)), ((-1, 2), (-1, 3))}
    if x == -2:
        expected.update([((1, -3), (3, -3)), ((1, -2), (2, -3))])
    else:
        expected.add(((-1, -3), (-1, -2)))
    assert len(best) == 1 and set(best[0]) == expected
    print(t, 'forces', p, ':', len(intact), 'intact,', limit, 'retained optimally;',
          'unique retained subset')


if __name__ == '__main__':
    initial = replay()
    uniqueness(initial)
    forced(initial, -2, (-1, -1), 4)
    forced(initial, -3, (0, -1), 3)
