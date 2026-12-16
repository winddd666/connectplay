"""Empty-start, radius-three certificates. All arithmetic is on real cells."""
import json
from collections import Counter
from functools import lru_cache
from itertools import product
from pathlib import Path

DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))
EXPECT = {
    "W11": ((20, 44, 20, 20), 144),
    "W12": ((24, 48, 24, 24), 171),
    "B19x16": ((208, 190, 130, 130), None),
}


def bits(m):
    while m:
        yield m & -m
        m &= m-1


def support(F):
    v = 0
    for g in F:
        v |= g
    return v


def ordered(F, S):
    # Only a search order, not a reduction of legal Black moves.
    return sorted(bits(S), key=lambda x:
                  -sum(16 >> g.bit_count() for g in F if g & x))


def after(F, x, y):
    return tuple((g & ~x) for g in F if not g & y)


@lru_cache(None)
def policy(F, u):
    """Map each active Black bit, or 0 for any inactive one, to a White bit.

    u is the total number of free cells in this tile (including inactive).
    Empty F needs no map: take any remaining tile cell.
    """
    if not F:
        return ()
    if any(g.bit_count() < 2 for g in F):
        return None
    live = support(F)
    assert u >= live.bit_count() and u % 2 == 0
    black = ordered(F, live)
    if u > live.bit_count():
        black.append(0)
    answers = []
    for x in black:
        for y in ordered(after(F, x, 0), live & ~x):
            if policy(after(F, x, y), u-2) is not None:
                answers.append((x, y))
                break
        else:
            return None
    return tuple(answers)


def coord(bit):
    j = bit.bit_length()-1
    return j % 4, j // 4


def replay(F, u, visited, stats):
    if not F or (F, u) in visited:
        return
    visited.add((F, u))
    reply = policy(F, u)
    assert reply is not None
    live = set(bits(support(F)))
    assert len(live) <= u and u >= 2 and u % 2 == 0
    assert {x for x, _ in reply} == live | ({0} if len(live)<u else set())
    assert len(reply) == len(set(x for x, _ in reply))
    for x, y in reply:
        assert y in live and y != x
        if x:
            a,b = coord(x)
            c,d = coord(y)
            r = max(abs(a-c), abs(b-d))
            assert 1 <= r <= 3
            stats[r] += 1
        else:
            # All remaining choices are in this same physical <=4x4 tile.
            stats[0] += 1
        rest = []
        for g in F:
            remnants = g ^ (x & g)
            assert remnants
            if not (y & remnants):
                rest.append(remnants)
        replay(tuple(rest), u-2, visited, stats)


def verify(name, spec):
    w, h, p = spec["width"], spec["height"], spec["period_y"]
    assert (h is None) != (p is None)
    rows = p or h
    box = set(product(range(w), range(rows)))
    taken, targets, visited, stats = set(), [], set(), Counter()
    for x0, y0, masks in spec["tiles"]:
        tile = box & set(product(range(x0,x0+4), range(y0,y0+4)))
        assert tile and len(tile)%2 == 0 and tile.isdisjoint(taken)
        taken |= tile
        F = tuple(masks)
        assert len(set(F)) == len(F)
        for g in F:
            assert 0 < g < 65536 and g.bit_count() >= 2
            E = {(x0+a,y0+b) for x in bits(g) for a,b in [coord(x)]}
            assert E <= tile
            targets.append(E)
        replay(F, len(tile), visited, stats)
    assert taken == box

    by_dir = []
    plane = 0
    for a,b in DIRECTIONS:
        total = 0
        for x,y in box:
            S = {(x+j*a, y+j*b) for j in range(7)}
            if h and not S <= box:
                continue
            is_internal = all(0 <= i < w for i,_ in S)
            # Translate complete guard sets, never individual cells modulo P.
            blocks = {(i//w, j//rows) for i,j in S}
            hit = any({(i+cx*w,j+cy*rows) for i,j in E} <= S
                      for cx,cy in blocks for E in targets)
            if is_internal:
                assert hit, (name, a,b,x,y)
                total += 1
            plane += hit
        by_dir.append(total)
    assert (tuple(by_dir), plane if p else None) == EXPECT[name]
    print(name, 'tiles',len(spec['tiles']), 'guards',len(targets),
          'inside',by_dir,sum(by_dir),
          'replicated' if p else 'finite',plane,
          'policy nodes',len(visited),
          'arcs by radius (0=inactive class)',sorted(stats.items()))


def main():
    if not __debug__:
        raise SystemExit("assertions required")
    data = json.loads(Path(__file__).with_name('templates.json').read_text())
    assert data.keys() == EXPECT.keys()
    for name, spec in data.items():
        verify(name, spec)


if __name__ == '__main__':
    main()
