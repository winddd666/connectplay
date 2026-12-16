"""Literal-coordinate pressure chains on the determinant-60 diagonal ledger."""
from functools import lru_cache
from pathlib import Path
import json

DIR = ((1, 0), (0, 1), (1, 1), (1, -1))
# Short duties in index order. An entry (x,y,n) starts at (x,y).
# n=0 means offsets 0,1,3; otherwise use offsets 0..n-1.
ROWS = (
    (0, [(3,3,3),(4,2,4),(5,1,0),(4,-3,3),(2,-2,4),(8,-1,3),(7,-2,3),
         (1,0,3),(0,-1,3),(6,-4,3),(5,-5,3),(6,0,3),(5,-1,3)]),
    (1, [(4,2,3),(5,0,4),(5,-4,3),(4,-3,4),(3,-2,0),(8,-3,3),(9,-2,3),
         (1,-2,3),(2,-1,3),(6,-6,3),(7,-5,3),(6,-2,3),(7,-1,3)]),
    (3, [(3,-3,2),(1,0,2),(0,2,2),(3,1,2),(3,2,2),(0,6,2),(2,5,2),(1,8,2)]),
    (2, [(4,2,2),(5,0,3),(4,-3,2),(2,-2,3),(8,-3,3),(7,-2,3),
         (1,-2,3),(0,-1,3),(6,-6,3),(5,-5,3),(6,-2,3),(5,-1,3)]),
    (3, [(4,4,3),(4,-1,3)]),
)
OLD = [(d,x,y,n) for d, row in ROWS for x,y,n in row]
KEEP = set(range(34)) - {1,5,6,16,22,23}


def pts(d, x, y, n=7):
    a, b = DIR[d]
    return tuple((x + t*a, y + t*b) for t in (range(n) if n else (0,1,3)))


def mirror(e):
    return tuple(sorted((y+7, x-2) for x, y in e))


def key(e):
    x, y = min(e)
    return ((x+y) % 10, (x-y) % 12, tuple(sorted((a-x,b-y) for a,b in e)))


SHORT = {key(pts(*e)): i for i, e in enumerate(OLD)}


def covered(e):
    # Match exact displacements, not just point residues.
    s = set(e)
    return any(key(t) in SHORT and set(t) <= s
               for x,y in e for d in range(4) for n in (0,2,3,4)
               for t in (pts(d,x,y,n),))


def geometry():
    assert len(SHORT) == 48
    assert {SHORT[key(mirror(pts(*OLD[i])))] for i in KEEP} == KEEP
    assert {SHORT[key(mirror(pts(*e)))] for e in OLD} == set(range(48))
    starts = [((r+s)//2, (r-s)//2) for r in range(10)
              for s in range(r % 2, 12, 2)]
    windows = [pts(d, x, y) for d in range(4) for x,y in starts]
    assert len({key(w) for w in windows}) == 240
    missing = {key(w) for w in windows if not covered(w)}
    assert len(missing) == 8
    return missing


def after(f, b, w=None):
    return frozenset(e - {b} for e in f if w not in e)


def must(f):
    return {next(iter(e)) for e in f if len(e) == 1}


@lru_cache(None)
def straight(f, budget):
    if frozenset() in f:
        return True
    if budget < 1:
        return False
    if must(f):
        return True
    for b in {u for e in f if len(e) == 2 for u in e}:
        g = after(f, b)
        ws = must(g)
        if len(ws) > 1:
            return budget >= 2
        if straight(after(g, None, next(iter(ws))), budget-1):
            return True
    return False


def force_prefix(f, seq):
    for b, w in seq:
        assert b in set().union(*f)
        assert must(after(f, b)) == {w}
        f = after(f, b, w)
    return f


def endings(residual):
    points = sorted(set().union(*residual))
    assert len(points) == 26
    f = frozenset(frozenset(points.index(p) for p in e) for e in residual)
    # Each number is a point index in lexicographic order within this residual.
    f = force_prefix(f, [(21,19),(18,14),(6,7)])
    assert points[20] == (6,1) and points[16] == (5,1) and points[13] == (5,-2)
    assert 20 in set().union(*f)
    g = after(f, 20)
    assert not must(g)
    a = set().union(*g) | {None}  # None = any reply outside the remaining support
    for w in a:
        u = after(g, None, w)
        if w != 16:
            assert straight(u, 6)
        else:
            z = force_prefix(u, [(0,2),(8,3),(22,23),(24,25)])
            assert 13 in set().union(*z)
            h = after(z, 13)
            assert not must(h)
            b = set().union(*h) | {None}
            assert all(straight(after(h, None, ww), 4) for ww in b)
    assert (len(a), len(b)) == (20, 9)


def case(data, name, gap):
    hard, real = set(), set()
    black, white = set(), set()

    def duty(i, x, y):
        assert 0 <= i < 52
        if i < 48:
            t = pts(OLD[i][0], x, y, OLD[i][3])
            assert i in KEEP and SHORT[key(t)] == i
            hard.add(i)
        else:
            t = pts(i-48, x, y)
            assert covered(t)
            real.add(key(t))
        return t

    for i,x,y,j in data[name]:
        t = duty(i,x,y)
        assert 0 <= j < len(t)
        b = t[j]
        assert b not in black | white and not (set(t) & white)
        black.add(b)
        pay = set(t) - black
        assert len(pay) == 1
        white.update(pay)
    assert not set(gap) & white
    if name == 'SE':
        assert len(black) == 53 and set(gap) <= black
    elif name == 'H6':
        assert len(black) == 7 and set(gap) - black == {(10,1)}
    else:
        assert len(black) == 43
        residual = []
        for i,x,y in data['end']:
            if (i,x,y) == (48,1,1):
                # H from (0,1) has one additional already charged point and
                # does not need (7,1). Prove the harder attack on the superset.
                t = pts(0,1,1)
                assert set(gap)-black <= set(t)-black
            else:
                t = duty(i,x,y)
            assert not set(t) & white
            residual.append(set(t)-black)
        endings(residual)
    print(name, gap[0], len(hard), 'short classes,', len(real), 'old true classes')
    return hard,real


def main():
    data = json.loads(Path(__file__).with_name('data.json').read_text())
    missing = geometry()
    hits = set()
    used = set()
    reals = set()
    for name,d,x,y in [('SE',3,5,3),('H6',0,6,1),('H1',0,1,1),('H1',0,0,1)]:
        g = pts(d,x,y)
        hard, real = case(data, name, g)
        hits.update((key(g), key(mirror(g))))
        used.update(hard)
        used.update(SHORT[key(mirror(pts(*OLD[i])))] for i in hard)
        reals.update(real)
        for r,s,delta in real:
            x0,y0 = (r+s)//2,(r-s)//2
            reals.add(key(mirror([(x0+dx,y0+dy) for dx,dy in delta])))
    print('short', sorted(used), 'old real', len(reals))
    assert hits == missing and used == KEEP and len(reals) == 16
    print('PASS')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    main()
