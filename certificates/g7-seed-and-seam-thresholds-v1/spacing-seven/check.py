"""Exact matched-endpoint transfer, including the three-packet intersections at height 7."""
from collections import defaultdict
from functools import lru_cache, reduce
from itertools import combinations
from operator import and_
from pathlib import Path

assert __debug__
D = ((1, 0), (0, 1), (1, 1), (1, -1))
RAYS = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1))
O, W = (0, 0), (1, 1)
X = range(-16, 17)
DOWN, UP = (-4, 0, 4), (-4, 0)


def windows(p):
    x, y = p
    return {(j, x - u * i, y - v * i) for j, (u, v) in enumerate(D) for i in range(7)}


def menu(west):
    # One support bit per packet. Count threshold >=1 and >=2 on each unguarded seven.
    choices = [[((i*x, i*y), (j*x, j*y))
                for i, j in combinations(range(1, 1 + (west if k == 0 else 4)), 2)]
               for k, (x, y) in enumerate(RAYS)]
    universe = set().union(*(windows(p) for ray in choices for pair in ray for p in pair))
    ids = {e: i for i, e in enumerate(sorted(universe))}
    b = lambda es: sum(1 << ids[e] for e in es)
    hot = windows(O) - windows(W)
    hit, exposed, bits = {}, {}, defaultdict(int)
    for ray in choices:
        for a, c in ray:
            hit[a, c] = b(windows(a) & windows(c) & hot)
            exposed[a, c] = (windows(a) ^ windows(c)) - windows(O) - windows(W)
    use = {p: b(t) for p, t in exposed.items()}
    n = 0

    def extend(path, need, low, high):
        nonlocal n
        if len(path) == 7:
            if not need:
                for p in path:
                    bits[p] |= 1 << n
                n += 1
            return
        for p in choices[len(path)]:
            z = use[p]
            if not high & z:
                extend(path + (p,), need & ~hit[p], low | z, high | (low & z))

    extend((), b(hot), 0, 0)
    full = (1 << n) - 1
    lo, hi = [defaultdict(int) for _ in range(5)], [defaultdict(int) for _ in range(5)]
    lo[4][O] = lo[4][W] = full
    for p, mask in bits.items():
        for v in p:
            lo[4][v] |= mask
        for j, x, y in exposed[p]:
            hi[j][x, y] |= lo[j][x, y] & mask
            lo[j][x, y] |= mask
    hi[4] = lo[4]
    return full, lo, hi


def partition(full, cuts):
    # Split source into classes with identical union of labels.
    classes = {0: full}
    for mask, label in cuts:
        out = defaultdict(int)
        for z, s in classes.items():
            if s & mask:
                out[z | label] |= s & mask
            if s & ~mask:
                out[z] |= s & ~mask
        classes = out
    return classes


def contacts(full, lo, hi):
    rules = defaultdict(lambda: defaultdict(int))
    for p, q in ((lo, hi), (hi, lo)):
        for a, b in zip(p, q):
            for (x, y), m in a.items():
                for (u, v), n in b.items():
                    if n and m and y-v <= -7:
                        d = x-u, y-v
                        assert d[0] in X and d[1] >= -14
                        rules[d][m] |= n
    for dx in X:
        rules[dx, -7]  # include even pairwise-complete interfaces
    return {d: [(m, full ^ n) for n, m in partition(full, z.items()).items() if n != full]
            for d, z in rules.items()}


def image(s, edges, full):
    t = 0
    for m, n in edges:
        if m & s:
            t |= n
            if t == full:
                break
    return t


class Transfer:
    def __init__(self, west):
        full, low, high = menu(west)
        self.initial = (None, (full,))
        self.full = full
        self.R = contacts(full, low, high)
        sites = low[4]
        self.up = partition(full, [(sites[x, 4], 1 << i) for i, x in enumerate(UP)])
        self.avoid = [reduce(and_, (~sites[x, -4] for i, x in enumerate(DOWN)
                                   if mask >> i & 1), full) for mask in range(8)]
        self.risk = {}
        self.keys = {None: (0,)}
        for a in X:
            need = {0}
            for b in X:
                for v in self.up:
                    cuts = []
                    for i, u in enumerate(DOWN):
                        for j, x, y, s in ((3, u-a, 3, 1), (1, u-a, -3, 0), (2, u-a-6, -3, -1)):
                            if any(v >> k & 1 and u+6*s == a+b+r for k, r in enumerate(UP)):
                                cuts.append((low[j].get((x, y), 0), 1 << i))
                    labels = self.risk[a, b, v] = partition(full, cuts)
                    need.update(labels)
            self.keys[a] = tuple(sorted(need))

    @lru_cache(5000)
    def transfer(self, candidates, d):
        a = d[0] if d[1] == -7 else None
        return tuple(image(candidates & self.avoid[z], self.R[d], self.full)
                     for z in self.keys[a])

    def step(self, state, d):
        a, q = state
        b = d[0] if d[1] == -7 else None
        incoming = defaultdict(int)
        if a is None or b is None:
            incoming[q[0]] = self.full
        else:
            for v, packets in self.up.items():
                candidates = 0
                for mask, m in self.risk[a, b, v].items():
                    candidates |= m & q[self.keys[a].index(mask)]
                incoming[candidates] |= packets
        if len(self.keys[b]) == 1:
            b = None
        if len(incoming) == 1:
            return b, self.transfer(next(iter(incoming)), d)
        out = [0] * len(self.keys[b])
        for candidates, targets in incoming.items():
            if candidates:
                for i, z in enumerate(self.transfer(candidates, d)):
                    out[i] |= z & targets
        return b, tuple(out)

    def trace(self, word):
        state = self.initial
        for d in word:
            state = self.step(state, d)
        return state


def check4():
    t = Transfer(4)
    assert t.full.bit_count() == 16713
    word = [(x, -7) for x in (3,-1,-2,3,3,-1,3,-2,3,-1,3,-2,3,-3,-3,3)]
    pairwise = t.full
    for d in word:
        pairwise = image(pairwise, t.R[d], t.full)
    assert pairwise.bit_count() == 3241 and t.trace(word[:-1])[1][0].bit_count() == 137 and not t.trace(word)[1][0]
    print('R4, 17 anchors: pairwise', pairwise.bit_count(), 'triple-aware 0')
    t.transfer.cache_clear()


def check5():
    t = Transfer(5)
    assert t.full.bit_count() == 20835
    # Irreversible initial packet impossible, even if a second is retried.
    f = seed = t.full
    for x, y in ((-1,-7), (-2,7), (-4,-7), (3,-7), (8,7), (1,7)):
        exist = 0
        for m, n in t.R[(x,y) if y < 0 else (-x,-y)]:
            if m and n:
                exist |= m if y < 0 else n
        seed &= exist
    assert seed.bit_count() == 1
    options = image(seed, t.R[1,-7], f)
    assert options.bit_count() == 54 and not image(options, t.R[8,-7], f)
    print('six displacements leave one first packet; two more contacts eliminate it')
    shifts = [(-9,-7),(-8,-7),(-7,-8),(-6,-8),(-6,-7),(-5,-8),(-5,-7),(-4,-8),
              (-4,-7),(-3,-9),(-3,-8),(-3,-7),(-2,-9),(-2,-8),(-2,-7),(-1,-9),
              (-1,-8),(-1,-7),(0,-8),(0,-7),(1,-8),(1,-7),(2,-8),(2,-7),(3,-9),
              (3,-8),(3,-7),(4,-8),(4,-7),(5,-8),(5,-7),(6,-7),(7,-8),(8,-7),(9,-7)]
    code = dict(zip('abcdefghijklmnopqrstuvwxyz012345678', shifts))
    states = defaultdict(set)
    for spec in Path(__file__).with_name('generators.txt').read_text().split():
        a, q = t.trace([code[c] for c in spec])
        states[a].add(q)
    assert sum(map(len, states.values())) == 433 and states[None]
    assert min(v[0].bit_count() for bucket in states.values() for v in bucket) == 1652

    # One-step inductivity, testing the set directly; no trust in its origin.
    @lru_cache(3000)
    def reset(s):
        return any(not z & ~s for z, in states[None])

    def covers(a, q):
        if reset(reduce(and_, q)):
            return True
        return a is not None and any(all(not b & ~z for b, z in zip(v, q))
                                     for v in states.get(a, ()))

    assert covers(*t.initial)
    for a, bucket in states.items():
        for q in bucket:
            for d in t.R:
                assert covers(*t.step((a, q), d)), d
    print('R4 + western fifth: 20835 packets; 433 states x', len(t.R), 'contacts; >=1652 endings')


if __name__ == '__main__':
    check4()
    check5()
