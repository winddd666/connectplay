"""Two-round witnesses with one exceptional endpoint, or none near a boundary."""
from collections import Counter
from functools import lru_cache
from itertools import product, combinations
from pathlib import Path

assert __debug__
O = (0, 0)
NE, E = (1, 1), (1, 0)
D = ((1, 0), (0, 1), (1, 1), (1, -1))
ALPHABET = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHI'
OFFSETS = [(a, b) for a, b in combinations([i for i in range(-6, 7) if i], 2)
           if max(0, a, b)-min(0, a, b) <= 6]


def add(p, d, t=1):
    return p[0]+t*d[0], p[1]+t*d[1]


def distance(p, q):
    return max(abs(p[0]-q[0]), abs(p[1]-q[1]))


@lru_cache(None)
def through(p):
    return frozenset(frozenset(add(p, d, i-j) for i in range(7))
                     for d in D for j in range(7))


def holes(black, white, pairs, radius=4):
    assert len(black) == len(white) and not black & white
    ends = {a for p in pairs for a in p}
    assert len(ends) == 2*len(pairs) and not ends & (black | white)
    assert all(min(distance(p, b) for b in black) <= radius for p in ends)
    strong = set().union(*(through(w) for w in white),
                         *(through(a) & through(b) for a, b in pairs))
    return {e for p in black | ends for e in through(p) - strong
            if e & black or len(e & ends) > 2}


def star(p, swap):
    for j, d in enumerate(D):
        a, b = (1, 3) if j < 2 else (1, 2) if j == 2+swap else (2, 3)
        for t in (-1, 1):
            yield add(p, d, a*t), add(p, d, b*t)


def plain(q, w1):
    for r in product(range(-1, 2), repeat=2):
        w = add(q, r)
        if w in (q, O, w1):
            continue
        for i, j in product((0, 1), repeat=2):
            m = {tuple(sorted(p)) for p in list(star(O, i))+list(star(q, j))
                 if not set(p) & {O, w1, q, w}}
            if len({a for p in m for a in p}) != 2*len(m):
                continue
            if not holes({O, q}, {w1, w}, m):
                return w, m
    raise AssertionError(q)


def table(name):
    entries = {}
    lines = Path(__file__).with_name(name).read_text().splitlines()
    for line in lines:
        x, y, a, b, code = line.split()
        q = int(x), int(y)
        pairs = []
        assert len(code) % 2 == 0 and q not in entries
        for i in range(0, len(code), 2):
            j = int(code[i])
            assert 0 <= j < 8
            p = O if j < 4 else q
            u, v = OFFSETS[ALPHABET.index(code[i+1])]
            pairs.append((add(p, D[j%4], u), add(p, D[j%4], v)))
        entries[q] = add(q, (int(a), int(b))), pairs
    return entries


# Special cases for the NE policy.
CLOSE = {
    (-1, 0): ((-1, -1), [
        ((-5, 0), (-3, 0)), ((-5, 1), (-3, 1)), ((-4, -3), (-2, -1)),
        ((-4, 3), (-2, 1)), ((-4, 4), (-1, 1)), ((-1, 3), (-1, 4)),
        ((0, -4), (0, -1)), ((0, 1), (0, 2)), ((1, -2), (3, -4)),
        ((1, 0), (2, 0)), ((1, 2), (3, 4)), ((2, -2), (3, -3)),
    ]),
    (-2, 0): ((-3, -1), [
        ((-6, 1), (-5, 1)), ((3, -1), (4, -1)), ((4, -4), (3, -3)),
        ((-2, 1), (-2, 4)), ((-1, 1), (-2, 2)), ((-5, 3), (-6, 4)),
        ((-2, -2), (-2, -1)), ((-4, -4), (-3, -3)), ((0, -2), (-1, -1)),
        ((0, -4), (0, -1)), ((1, 3), (2, 4)), ((0, 1), (0, 2)),
        ((-4, 0), (-3, 0)), ((1, 0), (2, 0)),
    ]),
}
CORNER = ((-2, -2), [
    ((-3, 1), (-3, 2)), ((-2, 1), (1, 4)), ((1, 0), (2, 0)),
    ((-3, 3), (-4, 4)), ((0, 2), (0, 3)), ((-5, 0), (-4, 0)),
    ((-2, -1), (-7, 4)), ((-3, -2), (-3, -1)), ((3, -2), (4, -2)),
    ((3, -3), (2, -2)), ((0, -3), (-1, -2)), ((0, -4), (0, -2)),
    ((-6, -3), (-5, -2)),
])

# Special cases for the east policy.
EAST = {
    (-1, 0): ((-1, 1), [
        ((-5, -4), (-3, -2)), ((-5, 0), (-3, 0)), ((-4, -4), (-1, -1)),
        ((-4, -2), (-2, -2)), ((-4, 3), (-2, 1)), ((-1, -3), (-1, -2)),
        ((0, -2), (0, -1)), ((0, 1), (1, 2)), ((0, 2), (0, 4)),
        ((1, -2), (3, -2)), ((1, 1), (3, 3)), ((2, -3), (3, -4)),
        ((2, -2), (4, -4)),
    ]),
    (-3, 0): ((-2, 1), [
        ((-7, -4), (-5, -2)), ((-7, 4), (-6, 3)), ((-6, 0), (-5, 0)),
        ((-4, -4), (-1, -1)), ((-4, -1), (-2, -1)), ((-3, -3), (-3, -1)),
        ((-3, 1), (-3, 4)), ((-3, 3), (-2, 2)), ((-1, -2), (0, -3)),
        ((0, -4), (0, -1)), ((0, 1), (0, 2)), ((1, -1), (2, -1)),
        ((1, 1), (3, 3)), ((2, -2), (4, -4)),
    ]),
    (-2, 0): ((-1, 1), [
        ((-6, -4), (-5, -3)), ((-6, 0), (-5, 0)), ((-4, -4), (-1, -1)),
        ((-4, 2), (-3, 1)), ((-2, -3), (-1, -3)), ((-2, -2), (-2, -1)),
        ((-2, 1), (-2, 2)), ((0, -3), (0, -2)), ((0, 1), (0, 3)),
        ((1, -3), (2, -4)), ((1, 1), (3, 3)), ((2, -3), (4, -3)),
        ((3, -3), (4, -4)),
    ]),
    (3, 0): ((3, -1), [
        ((-4, -4), (-3, -3)), ((-4, 0), (-2, 0)), ((-4, 4), (-2, 2)),
        ((-1, 2), (0, 2)), ((-1, 4), (1, 2)), ((0, -4), (0, -1)),
        ((0, -3), (1, -2)), ((0, 1), (0, 3)), ((1, -1), (2, -2)),
        ((1, 1), (2, 2)), ((3, 2), (3, 3)), ((4, -1), (6, -3)),
        ((4, 2), (6, 2)), ((5, 0), (7, 0)), ((5, 2), (7, 4)),
    ]),
}
SIDE = ((1, -1), [
    ((-4, 0), (-3, 0)), ((-1, 1), (-4, 4)), ((0, 1), (0, 2)),
    ((1, 1), (-2, 4)), ((2, 2), (3, 3)), ((2, 1), (2, 3)),
    ((-3, 1), (-2, 1)), ((3, 1), (4, 1)), ((2, -2), (2, -1)),
    ((0, -4), (0, -1)), ((5, -3), (4, -2)), ((-4, -4), (-1, -1)),
])
FIFTH = ((1, 1), [
    ((-4, -4), (-3, -3)), ((-4, 0), (-3, 0)), ((-4, 4), (-1, 1)),
    ((-2, -4), (0, -2)), ((-2, -3), (-1, -3)), ((0, -3), (0, -1)),
    ((0, 1), (0, 4)), ((1, -1), (3, -3)), ((2, -3), (2, -2)),
    ((2, 1), (2, 2)), ((3, 0), (6, 0)), ((4, -3), (5, -3)),
    ((4, 2), (5, 3)), ((6, -4), (7, -5)),
])


def verify(w1, data, special, exceptional):
    assert not holes({O}, {w1}, [p for p in star(O, 0) if w1 not in p])
    used, tally = set(), Counter()
    for q in product(range(-12, 13), repeat=2):
        if q in (O, w1):
            continue
        if w1 == NE:
            flip = lambda p: p[::-1] if q[0] > q[1] else p
        else:
            flip = lambda p: (p[0], -p[1]) if q[1] < 0 else p
        key = flip(q)
        if key == exceptional:
            tally['boundary'] += 1
            continue
        if key in data:
            w, m = data[key]
            used.add(key)
            tally['table'] += 1
        elif key in special:
            w, m = special[key]
            tally['exception'] += 1
        else:
            w, m = plain(key, w1)
            tally['stars'] += 1
        w = flip(w)
        m = [(flip(a), flip(b)) for a, b in m]
        assert distance(w, q) == 1
        assert not holes({O, q}, {w1, w}, m)
    assert used == set(data) and sum(tally.values()) == 623
    assert tally['boundary'] == (2 if w1 == NE else 1)
    print('White', w1, dict(tally), 'table rows', len(data))


def main():
    assert len(ALPHABET) == len(OFFSETS) == 45
    verify(NE, table('four.txt'), CLOSE, (-3, 0))
    verify(E, table('east.txt'), EAST, (2, 0))

    q = (-3, 0)
    w, m = CORNER
    assert holes({O, q}, {NE, w}, m) == {frozenset((x, -3-x) for x in range(-9, -2))}
    q = (2, 0)
    w, m = SIDE
    assert holes({O, q}, {E, w}, m) == {frozenset((i+2, i*j) for i in range(7))
                                         for j in (0, 1)}
    w, m = FIFTH
    assert distance(w, q) == 1 and not holes({O, q}, {E, w}, m, 5)
    outer = {p for pair in m for p in pair if min(distance(p, b) for b in (O, q)) > 4}
    assert len(m) == 14 and outer == {(7, -5)}
    print('Corner: one omitted seven. Side: two. Plane: one fifth-shell endpoint.')


if __name__ == '__main__':
    main()

