"""Empty-board W15, true Chebyshev radius 3 via one virtual relay per four rows."""
from collections import Counter
from functools import lru_cache
from itertools import product
from pathlib import Path
import json


def bits(v):
    while v:
        yield v & -v
        v &= v-1


def dist(a,b):
    return max(abs(x-y) for x,y in zip(a,b))


def cells(P,g):
    return {p for i,p in enumerate(P) if g >> i & 1}


def policy(P,F,contact,port):
    """Ordinary choices use geometric edges. The marker only uses its real port."""
    n = len(P)
    p = 1 << n
    nbr = {1<<i: sum(1<<j for j,b in enumerate(P) if 1 <= dist(a,b) <= 3)
           for i,a in enumerate(P)}
    if contact:
        F = F + [contact | p]
        nbr[p] = port
        for z in bits(port):
            nbr[z] |= p

    def order(G):
        score = Counter()
        for g in G:
            w = 32 >> g.bit_count()
            for x in bits(g):
                score[x] += w
        return sorted(score, key=lambda x: (-score[x], x))

    @lru_cache(None)
    def solve(G):
        if any(g.bit_count()<2 for g in G):
            return None
        replies = []
        for x in order(G):
            H = tuple(g & ~x for g in G)
            choices = [z for z in order(H) if nbr[x] & z]
            for z in choices or [0]:
                J = tuple(h for h in H if not z & h)
                if solve(J) is not None:
                    replies.append((x,z))
                    break
            else:
                return None
        return tuple(replies)

    visited, stats = set(), Counter()
    def replay(G):
        if not G or G in visited:
            return
        visited.add(G)
        decisions = solve(G)
        assert decisions is not None
        live = set().union(*(set(bits(g)) for g in G))
        assert len(decisions) == len(live) and {x for x,z in decisions} == live
        for x,z in decisions:
            if not z:
                assert not any(nbr[x]&q for q in live)
                stats['unused'] += 1
            else:
                assert z in live and z != x
                if x == p:
                    assert z & port and contact
                    stats['receive'] += 1
                elif z == p:
                    assert x & port and contact
                    stats['send'] += 1
                else:
                    r = dist(P[x.bit_length()-1],P[z.bit_length()-1])
                    assert 1 <= r <= 3
                    stats[str(r)] += 1
            H = [g ^ (x & g) for g in G]
            assert all(H)
            replay(tuple(h for h in H if not z & h))
    replay(tuple(F))
    print('states',len(visited),'arcs',sorted(stats.items()))
    solve.cache_clear()



def attack(F, moves):
    """Reject the fixed hard duties plus the contact alone, even with free-ranging replies."""
    def reduce(H):
        L = []
        for g in sorted(set(H)):
            if not any(g & e == e for e in L):
                L.append(g)
        return tuple(L)

    stream = iter(bytes.fromhex(moves))
    @lru_cache(None)
    def visit(G):
        assert G and min(G) > 0
        if any(q.bit_count()==1 for q in G):
            return 1
        x = 1 << next(stream)
        assert any(e & x for e in G)
        H = reduce(e & ~x for e in G)
        forced = [e for e in H if e.bit_count()==1]
        if len(forced) >= 2:
            return 2
        live = 0
        for e in H:
            live |= e
        return 1 + max(visit(reduce(q for q in H if not q & y)) for y in forced or bits(live))

    h = visit(reduce(F))
    assert next(stream,None) is None
    return h


def geometry(hard,bridge):
    lengths, tiled, holes = [], [], []
    for a,b in [(1,0),(0,1),(1,1),(1,-1)]:
        h = total = 0
        for x,y in product(range(-2,13),range(4)):
            E = {(x+i*a,y+i*b) for i in range(7)}
            # Test actual translates of complete sets, never a projection of cells.
            keys = {((u+2)//15,v//4) for u,v in E}
            paid = set()
            for k,j in keys:
                P = {(u-15*k,v-4*j) for u,v in E}
                if any(q<=P for q in hard):
                    paid.add('hard')
                if bridge <= P:
                    paid.add('bridge')
            total += bool(paid)
            if all(-2<=u<=12 for u,v in E):
                assert paid
                if 'hard' not in paid:
                    holes.append((x,y,a,b))
                h += 1
        lengths.append(h)
        tiled.append(total)
    assert lengths == [36,60,36,36] and holes == [(6,1,1,0)]
    assert tiled == [48,60,44,46]
    print('strip',lengths,sum(lengths),'only relay',holes,'plane copies',tiled,sum(tiled),'/240')


def main():
    if not __debug__:
        raise SystemExit('assertions required')
    A,B,C = json.loads(Path(__file__).with_name('guards.json').read_text())
    left = [(x,y) for y in range(4) for x in range(5)]
    mid = [(x+5,y) for x,y in left]
    right = [(x,y) for x in range(10,13) for y in range(4)]
    hard = [{(x,y) for y in range(4)} for x in (-2,-1)]
    # On each margin quartet, pair rows 0,1 and 2,3.
    occupied = set.union(*hard)
    inputs = [(left,A,0,0),(mid,B,960,541200),(right,C,546,4095)]
    for P,F,g,t in inputs:
        assert not occupied & set(P) and len(P)==len(set(P))
        occupied.update(P)
        assert len(F)==len(set(F)) and all(0<j<1<<len(P) and j.bit_count()>=2 for j in F)
        assert 0<=g<1<<len(P) and 0<=t<1<<len(P)
        hard.extend(cells(P,j) for j in F)
    assert occupied == set(product(range(-2,13),range(4)))
    bridge = cells(mid,960) | cells(right,546)
    assert bridge == {(x,1) for x in range(6,13)}
    X,Y = cells(mid,541200), cells(right,4095)
    assert X == {(9,y) for y in range(4)} and Y == set(right)
    assert max(dist(x,y)for x in X for y in Y) == 3
    geometry(hard,bridge)
    h = attack(B+[960], '080b060707070707010d03100c0d12070707070707070707')
    k = attack(C+[546], '010b030205')
    assert (h,k) == (8,6)
    print('single-side attack depths',h,k)
    for args in inputs:
        policy(*args)


if __name__ == '__main__':
    main()
