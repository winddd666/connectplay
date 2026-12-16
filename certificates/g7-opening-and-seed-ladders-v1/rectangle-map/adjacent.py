"""Exact adjacency supplement. Run python3 -B adjacent.py."""
from pathlib import Path
from itertools import product
from upper import Board, NE, O, boards, distance
from lower import feasible

assert __debug__


def read(name):
    data = {}
    for row in Path(__file__).with_name(name).read_text().splitlines():
        i, x, y, dx, dy, code = row.split()
        key = int(i), (int(x), int(y))
        assert key not in data
        data[key] = int(dx), int(dy), [] if code == '-' else [int(c, 16) for c in code]
    return data


def positive():
    base, patch = read('hints.txt'), read('adjacent.txt')
    total = 0
    # Drop only the centered opening of W11. Replace it by a one-sided box.
    cases = list(boards())
    assert cases.pop() == ((5, 5, 21, 21), NE, 3)
    cases.append(((5, 5, 8, 21), (0, -1), 3))
    for i, (h, w, r) in enumerate(cases):
        board = Board(h)
        assert distance(w, O) == 1
        assert board.solve([O], [w], r, 10000) is not None
        for q in board.xy:
            if q in (O, w) or distance(O, q) > 12:
                continue
            # Do not reuse old hints for the replaced board.
            guide = patch.pop((i, q), None)
            if guide is None and i < 80:
                guide = base.get((i, q))
            p = board.answer(q, w, r, guide)
            assert distance(p, q) == 1
            total += 1
    print(len(cases), 'openings and', total, 'adjacent replies')

    # On the centered infinite strip there is exactly one unavoidable
    # nonadjacent continuation for this first White.
    board = Board((5, 5, 21, 21))
    assert board.solve([O], [NE], 3, 10000) is not None
    extra = 0
    for q in board.xy:
        if q in (O, NE) or distance(O, q) > 12:
            continue
        if q == (-1, 0):
            assert board.solve([O, q], [NE, (1, -1)], 3, 100000) is not None
            continue
        guide = patch.pop((81, q), base.get((80, q)))
        assert distance(board.answer(q, NE, 3, guide), q) == 1
        extra += 1
    assert not patch and extra == 272
    print('Centered W11: 272 adjacent + one distance-two continuation.')
    legal, n = feasible(Board((5, 5, 6, 6)), [O, (-1, 0)], NE, 3, True,
                        exclude=[(1, -1)])
    assert not legal
    print('The only possible White in the exceptional case is (1,-1). Nodes:', n)


def corner():
    # Alternative to the unique nonadjacent reply in two-exact and its transpose.
    q, p = (-3, 0), (-2, -1)
    pairs = [
        ((-6, -3), (-4, -1)), ((3, -3), (1, -1)), ((-3, 1), (-3, 3)),
        ((-2, 2), (-4, 4)), ((-3, -3), (-3, -2)), ((-4, -4), (-2, -2)),
        ((0, 3), (1, 4)), ((0, -4), (0, -1)), ((0, 1), (0, 2)),
        ((-7, 0), (-6, 0)), ((-2, 0), (-1, 0)), ((1, 0), (2, 0)),
    ]
    black, white = {O, q}, {NE, p}
    assert distance(q, p) == 1
    ends = {x for pair in pairs for x in pair}
    assert len(ends) == 2*len(pairs) and not ends & (black | white)
    assert all(min(distance(x, b) for b in black) <= 4 for x in ends)
    misses = set()
    for x, y in black | ends:
        for (u, v), t in product(((1, 0), (0, 1), (1, 1), (1, -1)), range(7)):
            e = frozenset((x+i*u, y+i*v) for i in range(-t, 7-t))
            if e & white or any(a in e and b in e for a, b in pairs):
                continue
            if e & black or len(e & ends) > 2:
                misses.add(e)
    assert misses == {frozenset((-3-i, i) for i in range(7))}
    print('Adjacent CORNER leaves only the seven ending at (-9,6).')


def negative():
    board = Board((5, 5, 9, 9))
    for p, q in [(NE, (-1, 0)), ((1, 0), (-3, 0)), ((0, 1), (1, 3))]:
        # All neighbors of the second Black are internal to this box.
        assert len(board.near(q, 1)) == 9
        valid, n = feasible(board, [O, q], p, 3, True, adjacent=True)
        assert not valid
        print('First White', p, 'second Black', q, ': rejected in', n, 'nodes')


if __name__ == '__main__':
    positive()
    corner()
    negative()
