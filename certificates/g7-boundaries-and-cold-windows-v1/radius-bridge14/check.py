"""Literal W14 strip. The centre tiles are diameter four; responses are not."""
import json
from collections import Counter
from functools import lru_cache
from itertools import product
from pathlib import Path

def bits(m):
    while m:
        yield m & -m
        m &= m-1

POINTS = {1 << i: (i % 5, i // 5) for i in range(20)}
DIST = {(x,y): max(abs(u-a), abs(v-b))
        for x,(u,v) in POINTS.items() for y,(a,b) in POINTS.items()}


def ordered(F):
    cost = {}
    for e in F:
        gain = 32 >> e.bit_count()
        for i in bits(e):
            cost[i] = cost.get(i,0) + gain
    return sorted(cost, key=lambda i: (-cost[i], i))


@lru_cache(None)
def policy(F):
    """White response map for the union of live guards; 0 means no duty."""
    if not F:
        return ()
    if any(e.bit_count() < 2 for e in F):
        return None
    reply = []
    for x in ordered(F):
        G = tuple(e & ~x for e in F)
        choices = [y for y in ordered(G) if DIST[x,y] <= 3]
        for y in choices or [0]:
            remaining = tuple(e for e in G if not e & y)
            if policy(remaining) is not None:
                reply.append((x,y))
                break
        else:
            return None
    return tuple(reply)


def replay(F, seen, stats):
    if not F or F in seen:
        return
    seen.add(F)
    table = policy(F)
    assert table is not None
    live = set().union(*(set(bits(g)) for g in F))
    assert len(table) == len(live) and {x for x,y in table} == live
    for x,y in table:
        if y:
            assert y in live and y != x
            a,b = POINTS[x]
            c,d = POINTS[y]
            r = max(abs(a-c),abs(b-d))
            assert 1 <= r <= 3
        else:
            assert not any(z != x and DIST[x,z] <= 3 for z in live)
            r = 0
        stats[r] += 1
        new = []
        for g in F:
            h = g ^ (g & x)
            assert h
            if not h & y:
                new.append(h)
        replay(tuple(new), seen, stats)


def geometry(T):
    # The y period of the full tiles is four. No individual cell is folded.
    directions = ((1,0),(0,1),(1,1),(1,-1))
    counts, plain = [], []
    for a,b in directions:
        internal = full = 0
        for x,y in product(range(14), range(4)):
            S = {(x+j*a,y+j*b) for j in range(7)}
            blocks = {(i//14,j//4) for i,j in S}
            owners = {u for u,E in T for k,l in blocks
                      if {(i+14*k,j+4*l) for i,j in E} <= S}
            if all(0<=i<14 for i,j in S):
                assert owners, (x,y,a,b)
                if a:  # No nonvertical internal guard needs the outside columns.
                    assert owners & {2,7}
                internal += 1
            full += bool(owners)
        counts.append(internal)
        plain.append(full)
    assert counts == [32,56,32,32] and plain == [32,56,36,38]
    print('strip',counts,sum(counts),'plain repetition',plain,sum(plain),'/224')
    # Every seven on each margin column contains a pair (6k,6k+1).
    for y in range(6):
        assert any(y <= 6*k and 6*k+1 <= y+6 for k in (0,1))
    print('six-row margin pairing leaves',4*8,'unused margin cells per 14x12')


def main():
    if not __debug__:
        raise SystemExit('assertions required')
    data = json.loads(Path(__file__).with_name('blocks.json').read_text())
    assert [x for x,F in data] == [-3,2,7,12]
    taken, T = set(), []
    for x0, guards in data:
        tile = {(x0+i,j) for i,j in POINTS.values() if 0<=x0+i<14}
        assert not tile & taken
        taken |= tile
        assert len(guards) == (17 if x0 in (2,7) else 2)
        assert len(set(guards)) == len(guards)
        for g in guards:
            assert 0 < g < 1<<20 and g.bit_count() >= 2
            E = {(x0+POINTS[z][0], POINTS[z][1]) for z in bits(g)}
            assert E <= tile
            T.append((x0,E))
        stats, seen = Counter(), set()
        replay(tuple(guards),seen,stats)
        print('tile',x0,'policy states',len(seen),'arc distances',sorted(stats.items()))
    assert taken == set(product(range(14),range(4)))
    geometry(T)

if __name__ == '__main__':
    main()
