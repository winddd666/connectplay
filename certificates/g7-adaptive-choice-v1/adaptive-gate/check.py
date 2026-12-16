"""Literal 18 x 17 separation for adaptive cold-window cleanup."""
from collections import Counter
from itertools import combinations, product

if not __debug__:
    raise SystemExit("Please enable assertions")

ROWS = """......oo...o..X.o.
....o....o.o.XoX.o
..o.....o..oX.X.X.
.o..ooo.o...oX.X.X
o..o....o.X..oXoX.
XXX.XX...XoXo..X..
XXXX.X.X..XoX.X...
XXX.XX.oo..X...ooo
..o.oo.o.o..X.o...
XXX.XX.o..o.oo....
oo.o.o.......o...o
...o..oXXXXoXo....
......o.X.Xo.X....
..o..o.X.X.o...o..
......oXXXXo...Xo.
.o..o..XXXXo..o.X.
.....o.XXXX.o....X""".splitlines()


def dist(p, q):
    return max(abs((p-q).real), abs((p-q).imag))


def full(lines, black, white, pairs):
    used = frozenset().union(*pairs)
    assert len(used) == 2*len(pairs) and not used & (black | white)
    return all(e & white or any(m <= e for m in pairs) for e in lines)


def main():
    assert len(ROWS) == 17 and all(len(row) == 18 for row in ROWS)
    grid = {x-6 + (10-y)*1j: v for y, row in enumerate(ROWS)
            for x, v in enumerate(row)}
    assert set(grid.values()) == {'X', 'o', '.'}
    black = {p for p in grid if grid[p] == 'X'}
    white = {p for p in grid if grid[p] == 'o'}
    assert len(black) == len(white) == 66
    lines = {frozenset(p+k*d for k in range(7))
             for p, d in product(grid, (1, 1j, 1+1j, 1-1j)) if p+6*d in grid}
    assert len(lines) == 666
    assert all(not e <= black and not e <= white for e in lines)
    live = {e for e in lines if not e & white}
    assert Counter(len(e & black) for e in live) == {0: 3, 3: 7, 4: 10, 5: 14}

    # Recover every forced pair from the board, not a proposed matching.
    match = {e-black for e in live if len(e & black) == 5}
    ends = frozenset().union(*match)
    assert len(match) == 13 and len(ends) == 26
    assert all(dist(*m) in (2, 3) for m in match)
    residual = {e for e in live if not any(m <= e for m in match)}
    a, b, c, d, f = 0, 6, 6j, 2j, 1+5j
    side = [frozenset(k*s+r for k in range(7))
            for s, r in [(1, 0), (1j, 0), (1-1j, c)]]
    assert residual == set(side) and not any(e & black for e in side)
    tri = frozenset().union(*side)
    inside, outside = ends & tri, ends - tri
    assert all(len(m & tri) == 1 for m in match)
    assert all(min(dist(p, q) for q in black) == 1 for p in ends | tri)
    deficit = [e-ends for e in side]
    assert deficit == [{a, b}, {a, c, d}, {b, c, f}]
    assert all(len(x & y) == 1 for x, y in combinations(deficit, 2))
    free = tri - ends
    assert len(free) == 5
    good = {frozenset((p, q)) for p, q in combinations(free, 2)
            if all({p, q} & e for e in deficit)}
    assert good == {frozenset(pair) for pair in
                    [(a, b), (a, c), (a, f), (b, c), (b, d)]}
    print('666 windows, 34 live, 13 forced pairs, remaining slot counts 2/3/3')

    # One free Black move suffices for the switch. Previous mate exchanges
    # may be suppressed: no additional free site could yet have been used.
    options = set(grid)-black-white-ends
    assert len(options) == 148
    for p in options:
        reply = b if p == a else a
        last = deficit[1] if p == a else deficit[2]
        assert reply != p
        pair = frozenset(sorted(last-{p}, key=abs)[:2])
        assert len(pair) == 2 and pair <= free
        assert full(lines, black | {p}, white | {reply}, match | {pair})
    print('All 148 first-free choices lead to a full static guard')

    # A hostile order can postpone that free turn for 13 full rounds.
    # Before replying, not even adding any one White can make a White seven.
    assert max(len(e & (white | outside)) for e in lines if not e & black) <= 5
    assert max(len(e & (black | inside)) for e in live) <= 6
    pending = set(match)
    for p in sorted(inside, key=lambda z: (z.imag, z.real)):
        m, = [m for m in pending if p in m]
        q, = m - {p}
        assert p not in black | white and q not in black | white
        assert any(e-black == m and not e & white for e in live)
        black.add(p)
        assert any(e-black == {q} and not e & white for e in live)
        white.add(q)
        pending.remove(m)
        assert all(any(e-black == pair and not e & white for e in live)
                   for pair in pending)
        now = frozenset().union(*pending)
        assert not tri & white and [e-black-now for e in side] == deficit
    assert not pending
    black.add(a)
    assert side[0]-black == {b} and dist(a, b) == 6
    assert all(not e <= black for e in live)
    assert full(lines, black, white | {b}, {frozenset((c, d))})
    print('13 forced outside replies, then distance 6; exact static switch 14')


if __name__ == '__main__':
    main()
