"""Small exhaustive checks for parity completion. No game solver is assumed."""
from functools import lru_cache
from itertools import combinations, combinations_with_replacement, product


def odd(c,e):
    r = {i for i,a in enumerate(c) if a%2}
    for i,j in e:
        r ^= {i,j}
    return frozenset(r)


def take(c,i):
    assert c[i] > 0
    return c[:i]+(c[i]-1,)+c[i+1:]


@lru_cache(None)
def advance(c,e,i):
    # A black move just reached i. Include every possible response,
    # not only those that a safe strategy would choose.
    assert odd(c,e) == {i}
    real = 0
    if c[i]:
        assert not odd(take(c,i),e)
        real += 1
    for a,(u,v) in enumerate(e):
        if i in (u,v):
            real += advance(c,e[:a]+e[a+1:],u+v-i)
    assert real
    return real


def matchings(z):
    if not z:
        yield ()
    else:
        a = min(z)
        for b in sorted(z-{a}):
            for others in matchings(z-{a,b}):
                yield ((a,b),)+others


def crosses(e,q):
    return sum((i in q) != (j in q) for i,j in e)


def component(e,start):
    q = {start}
    while True:
        a = q | {i for p in e if q.intersection(p) for i in p}
        if q == a:
            return q
        q = a


def small():
    n = 4
    edges = list(combinations(range(n),2))
    trees = [t for t in combinations(edges,n-1) if len(component(t,0)) == n]
    assert len(trees) == 16
    defects = [frozenset(d) for k in range(0,n+1,2) for d in combinations(range(n),k)]
    for t in trees:
        cuts = [component(t[:i]+t[i+1:],u) for i,(u,v) in enumerate(t)]
        for d in defects:
            assert any(all(crosses(m,q) == len(d&q)%2 for q in cuts)
                       for m in matchings(d))
    tests = 0
    for k in range(5):
        for e in combinations_with_replacement(edges,k):
            for c in product(range(3),repeat=n):
                if sum(c)%2:
                    continue
                for m in matchings(odd(c,e)):
                    aug = tuple(sorted(e+m))
                    assert not odd(c,aug)
                    for i,a in enumerate(c):
                        if a:
                            advance(take(c,i),aug,i)
                    tests += 1
    print('4-vertex augmented instances',tests,'pending states',advance.cache_info().currsize)


def sharp(n,edges,odd_real):
    # A horizontal real seven per edge. Endpoints are x=0,1.
    # The five further points each have a private vertical mate.
    defect = odd(tuple(int(i in odd_real) for i in range(n)),edges)
    cells = {}
    pairs = []
    wins = set()
    terminals = set()
    for a,(u,v) in enumerate(edges):
        y = 10*a
        line = tuple((x,y) for x in range(7))
        wins.add(line)
        cells[line[0]],cells[line[1]] = u,v
        for p in line[2:]:
            q = p[0],y+1
            pairs.append((p,q))
            cells[p] = cells[q] = u
    for i in range(n):
        p,q = (100+20*i,-10),(100+20*i,-9)
        pairs.append((p,q))
        cells[p] = cells[q] = i
        if i in defect:
            z = 100+20*i,0
            cells[z] = i
            terminals.add(z)
    assert len(cells)==12*len(edges)+2*n+len(defect)
    assert {i for i in range(n) if list(cells.values()).count(i)%2} == odd_real
    physical = set()
    for x,y in cells:
        for dx,dy in ((1,0),(0,1),(1,1),(1,-1)):
            z = tuple((x+t*dx,y+t*dy) for t in range(7))
            if all(p in cells for p in z):
                physical.add(z)
    assert physical == wins
    # Charge the five pads, then the first endpoint, of every edge.
    black,white = set(),set()
    for p,q in pairs:
        assert cells[p] == cells[q] and not {p,q}&(black|white)
        black.add(p)
        white.add(q)
    for row in sorted(wins):
        p,q = row[:2]
        assert cells[p] != cells[q] and set(row)-black == {p,q}
        assert not white.intersection(row)
        black.add(p)
        white.add(q)
    assert set(cells)-black-white == terminals
    assert {cells[p] for p in terminals} == defect


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    small()
    for e in [((0,1),(0,2)), ((0,1),(1,2),(2,0)), ((0,1),(0,1),(1,2),(2,3),(3,1))]:
        for j in (0,2,4):
            for o in combinations(range(4),j):
                sharp(4,e,set(o))
    print('24 sparse physical witnesses PASS')
