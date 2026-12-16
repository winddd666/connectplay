"""Reconstruct every size-12 answer to the adjacent two-Black challenge."""
from collections import Counter
from functools import lru_cache
from itertools import combinations, product

assert __debug__
O, Q = (0, 0), (-1, 0)
BLACK = {O, Q}
D = ((1, 0), (0, 1), (1, 1), (1, -1))


def step(p, d, i):
    return p[0] + i*d[0], p[1] + i*d[1]


@lru_cache(None)
def through(p):
    return frozenset(frozenset(step(p, d, j-i) for j in range(7))
                     for d in D for i in range(7))


def support(black, radius):
    return {step(p, v, 1) for p in black
            for v in product(range(-radius, radius+1), repeat=2)}


def verify_plane(black, white, pairs, radius):
    ends = {p for a in pairs for p in a}
    assert not black & white and not (black | white) & ends
    assert ends <= support(black, radius) and len(ends) == 2 * len(pairs)
    guarded = set().union(*(through(x) for x in white),
                          *(through(a) & through(b) for a, b in pairs))
    for p in black:
        assert through(p) <= guarded
    for p in ends:
        for e in through(p) - guarded:
            assert len(e & ends) <= 2


def first_turn(w):
    pairs = []
    for d, (a, b) in zip(D, ((1, 3), (1, 3), (1, 2), (2, 3))):
        for sign in (-1, 1):
            p = step(O, d, sign*a), step(O, d, sign*b)
            if w not in p:
                pairs.append(p)
    verify_plane({O}, {w}, pairs, 3)


RAYS = [(Q, (-1, 0)), (O, (1, 0))]
RAYS += [(p, (u, v)) for p in (Q, O) for v in (-1, 1) for u in (-1, 0, 1)]
RAYS = [{step(p, d, i) for i in range(1, 7)} for p, d in RAYS]
BOX = set(product(range(-7, 8), repeat=2))
ALL = support(BLACK, 4)
EDGES = sorted({e for p in ALL for e in through(p) if e <= BOX}, key=sorted)


def enumerate_twelve(w, z):
    white = {w, z}
    free = ALL - BLACK - white
    live = [r for r in RAYS if not white & r]
    assert len(live) == 11
    # Work in the y half not containing White's second stone.
    side = -1 if z[1] > 0 else 1
    rays = sorted(live, key=lambda r: -side*sum(p[1] for p in r))
    split = sum(all(side*p[1] > 0 for p in r) for r in rays)
    choices = [list(combinations(sorted(r & free), 2)) for r in rays]
    aux = [(a, b) for a, b in combinations(sorted(free), 2)
           if a[1] == b[1] and side*a[1] > 0 and b[0]-a[0] <= 6]
    choices.insert(split, aux)

    # Set bits represent actual windows in the inner 15 x 15 box.
    edges = [e for e in EDGES if not white & e]
    hot = sum(1 << i for i, e in enumerate(edges) if BLACK & e)
    hit = {p: sum(1 << i for i, e in enumerate(edges) if p in e) for p in free}
    site = {p: 1 << i for i, p in enumerate(sorted(free))}
    groups = [[((a, b), site[a] | site[b], hit[a] & hit[b], hit[a] | hit[b])
               for a, b in g] for g in choices]
    possible = [0] * (len(groups)+1)
    for i in reversed(range(len(groups))):
        possible[i] = possible[i+1]
        for _, _, same, _ in groups[i]:
            possible[i] |= same
    # At the lone spare pair, a still-unpaid window that all later
    # groups miss must be paid by the spare pair itself.
    lookup = {}
    for entry in groups[split]:
        m = entry[2]
        while m:
            bit = m & -m
            lookup.setdefault(bit, []).append(entry)
            m ^= bit
    answers = set()

    def visit(i, used, one, two, need, guarded, pairs):
        if i == len(groups):
            assert not need
            answers.add(tuple(sorted(pairs)))
            return
        options = groups[i]
        if i == split:
            owed = need & ~possible[i+1]
            if owed:
                options = lookup.get(owed & -owed, ())
        for pair, occupied, same, either in options:
            if used & occupied:
                continue
            paid = guarded | same
            due = (need | (two & either)) & ~paid
            if due & ~possible[i+1]:
                continue
            visit(i+1, used | occupied, one | either, two | (one & either),
                  due, paid, pairs + [pair])

    visit(0, 0, 0, 0, hot, 0, [])
    return answers


def main():
    f = Counter()
    for w in [(i, j) for i in range(1, 7) for j in (0, i)]:
        for z in product((-1, 0), (-1, 1)):
            for pairs in enumerate_twelve(w, z):
                f[w, z] += 1
                first_turn(w)
                verify_plane(BLACK, {w, z}, pairs, 4)
                extra = [p for p in pairs if not any(set(p) <= r for r in RAYS)]
                assert extra == [((-5, 1), (-3, 1)) if w == (1, 1)
                                 else ((-5, 2), (-4, 2))]
    assert f == {((1, 1), (-1, -1)): 3, ((2, 2), (-1, -1)): 1}
    print("48 response pairs tested, 15x15 to plane:", dict(f))


if __name__ == '__main__':
    main()
