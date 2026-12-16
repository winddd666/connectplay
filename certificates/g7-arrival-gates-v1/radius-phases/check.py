"""Whole-line phase criterion. Standard library only; run with assertions."""
from collections import defaultdict
from functools import lru_cache
from itertools import product

DIR = dict(W=(-1, 0), N=(0, 1), E=(1, 0), S=(0, -1), O=(0, 0))
HARD = dict(A='WN', B='SE', C='NE', D='WS')
X, Y, U, V = (0, 0), (1, 3), (5, 5), (6, 8)
CW = str.maketrans('WNES', 'NESW')


def plus(a, b):
    return a[0]+b[0], a[1]+b[1]


def minus(a, b):
    return a[0]-b[0], a[1]-b[1]


def at(z, c):
    return plus(z, DIR[c])


def pieces(line):
    ans = defaultdict(set)
    for p in line:
        owners = [(minus(p, d), l) for l, d in DIR.items()
                  if (p[0]-d[0]-2*(p[1]-d[1])) % 5 == 0]
        (z, l), = owners
        ans[z].add(l)
    return ans


def ne(z, j):
    return {plus(z, (k-1, k)) for k in range(j, j+7)}


def rotate(w):
    return {(y, -x) for x, y in w}


def local():
    # Opening black, white, matched pair, spare, in A orientation.
    menus = ('WNOES NWOSE SNOWE EWONS OWSNE',
             'WNOES NWOSE SWONE ENOWS OWSNE')
    can = defaultdict(set)
    for c, r in zip('ABCD', (0, 2, 1, 3)):
        seen = set()
        for row in menus[c in 'CD'].split():
            for _ in range(r):
                row = row.translate(CW)
            b, w, p, q, s = row
            assert set(row) == set(DIR)
            seen.add(b)
            for d in ('WOE', 'SON', HARD[c]):
                assert w in d or {p, q} <= set(d)
            for contact in ('WN', 'SE'):
                if HARD[c] != contact and w not in contact:
                    assert s in contact
                    can[c, contact].add(s)
        assert seen == set(DIR)
    assert can == {('A', 'SE'): set('ES'), ('B', 'WN'): set('WN'),
                   ('C', 'WN'): {'W'}, ('C', 'SE'): {'S'},
                   ('D', 'WN'): {'N'}, ('D', 'SE'): {'E'}}
    for c, d in product(HARD, repeat=2):
        for short in (False, True):
            a, b, f, g = (X, Y, 'WN', 'SE') if short else (Y, U, 'SE', 'WN')
            worst = max((max(map(abs, minus(at(a, i), at(b, j))))
                         for i in can[c, f] for j in can[d, g]), default=0)
            assert worst <= 4 and (worst == 4) == (
                not short and c in 'AC' and d in 'BD')
    return can


def geometry():
    assert len({(x-2*y) % 5 for x, y in DIR.values()}) == 5
    assert list(map(sum, (X, Y, U, V))) == [0, 4, 10, 14]
    assert [at(z, t) for z, s in zip((X, Y, U, V), ('WN', 'SE')*2)
            for t in s] == [(j-1, j) for j in (0, 1, 2, 3, 5, 6, 7, 8)]
    for r in range(5):
        for d, h in [((1, 0), 'WOE'), ((0, 1), 'SON'),
                     ((1, -1), 'NE'), ((1, -1), 'WS')]:
            line = {(r+j*d[0], j*d[1]) for j in range(7)}
            assert set(h) in pieces(line).values()
        if r != 1:
            assert any({at(z, t) for z, h in ((a, 'WN'), (b, 'SE')) for t in h}
                       <= ne(X, r) for a, b in ((X, Y), (U, V)))
    j = pieces(ne(X, 1))
    assert j[X] == {'N'} and j[Y] == set('SE')
    assert j[U] == set('WN') and j[V] == {'S'}
    assert j[(3, 4)] == {'O'}


def charge(c, wanted, empty):
    """All moves immediately force a short-duty answer outside wanted."""
    duties = [set(s) for s in ('WOE', 'SON', HARD[c])]
    def win(b, w):
        if wanted-b == empty:
            return True
        for x in set(DIR)-b-w-empty:
            bb = b | {x}
            for edge in duties:
                left = edge-bb
                if not edge & w and len(left) == 1 and not left & wanted:
                    if win(bb, w | left):
                        return True
        return False
    return win(set(), set())


def fork(w, q, exclude=None):
    p, t = map(pieces, (w, q))
    a, b = [{z for z, cells in group.items() if len(cells) == 2}
            for group in (p, t)]
    assert len(a) == len(b) == 2 and len(a & b) == 1
    for z in set(p) | set(t):
        i, j = p[z], t[z]
        assert len(i) <= 2 and len(j) <= 2
        allowed = [c for c in HARD if set(HARD[c]) not in (i, j)
                   and exclude != (z, c)]
        assert allowed
        for c in allowed:
            options = [{x} for x in i | j] if z in a | b else [set()]
            assert any(len(e & i) == len(i)//2 and len(e & j) == len(j)//2
                       and charge(c, i | j, e) for e in options), (z, c, i, j)


def forcing():
    # Long vs. the two neighboring short windows. Rotations preserve stations.
    j = ne(X, 1)
    fork(j, ne(X, -2), (X, 'D'))
    fork(j, ne(U, -1), (V, 'C'))
    # A putative unprotected SE line has a short exposed pair at X and P.
    # At the shared station Z, the NE partner would have to be both A and B.
    p, z = (3, -1), (4, 2)
    se = rotate(ne(X, -2))
    assert pieces(se)[X] == set('NE') and pieces(se)[p] == set('WS')
    jx = ne(minus(X, Y), 1)
    lp = ne(p, -2)
    assert pieces(jx)[X] == set('SE') and pieces(jx)[z] == set('WN')
    assert pieces(lp)[p] == set('WN') and pieces(lp)[z] == set('SE')
    fork(jx, se)
    fork(lp, se)
    assert {c: next(d for d in HARD if set(HARD[d]) == set(h.translate(CW)))
            for c, h in HARD.items()} == dict(A='C', B='D', C='B', D='A')
    # For R=3 a long contact can force two vacancies four apart.
    for k, cells in pieces(j).items():
        m, hole = {Y: ('AC', {'S'}), U: ('BD', {'N'})}.get(k, ('ABCD', set()))
        for c in m:
            assert charge(c, cells, hole)
    assert max(map(abs, minus(at(Y, 'S'), at(U, 'N')))) == 4


def legal(q, r):
    a, b, c, d, e, f = q
    return ((a in 'AD' or c == 'B' or f == 'A') and
            (a == 'B' or d == 'A' or f in 'BC') and
            (r >= 4 or c not in 'AC' or f not in 'BD'))


def machine(r):
    edges = [(''.join(q[:5]), ''.join(q[1:]), int(q[4] == 'C' or q[5] == 'D'))
             for q in product(HARD, repeat=6) if legal(q, r)]
    while True:
        v = {a for a, b, h in edges} & {b for a, b, h in edges}
        e = [(a, b, h) for a, b, h in edges if a in v and b in v]
        if e == edges:
            break
        edges = e
    assert len(v) == {3: 336, 4: 482}[r]
    # Verify an integer potential directly, not a floating point LP.
    d = dict.fromkeys(v, 0)
    for _ in range(20):
        for a, b, h in edges:
            d[b] = max(d[b], d[a]+2*h-1)
    assert all(2*h-1 <= d[b]-d[a] for a, b, h in edges)
    assert max(d.values()) == {3: 3, 4: 5}[r]
    for word, hits in [('DB', 1), ('CAB', 1)]:
        assert sum(next(h for x, y, h in edges if x == (word*4)[j:j+5]
                        and y == (word*4)[j+1:j+6]) for j in range(len(word))) == hits
    index = {a: i for i, a in enumerate(sorted(v))}
    adj = [[0]*len(v) for _ in range(2)]
    for a, b, h in edges:
        for need in range(h+1):
            adj[need][index[a]] |= 1 << index[b]

    @lru_cache(None)
    def step(s, demand):
        z = 0
        while s:
            i = s & -s
            s ^= i
            z |= adj[demand][i.bit_length()-1]
        return z
    return (1 << len(v))-1, step


def admissible(m, k, width, target):
    init, step = m
    todo = [(init, 0)]
    seen = set()
    while todo:
        s, a = todo.pop()
        assert s
        if (s, a) in seen:
            continue
        seen.add((s, a))
        for b in range(1+((a.bit_count() if width else a) < k)):
            tail = (2*a+b) % (1 << (width-1)) if width else a+b
            todo.append((step(s, b), tail))
    assert len(seen) == target


def fail(m, word):
    s, step = m
    for b in map(int, word):
        s = step(s, b)
    assert not s


def sparse(m):
    s, step = m
    powers = [tuple(1 << j for j in range(s.bit_length()))]
    for _ in range(25):
        powers.append(tuple(step(x, 0) for x in powers[-1]))
    assert powers[19] == powers[25]
    for g in range(1, 26):
        if g % 2 == 0 or g % 3 == 0:
            continue
        k = {1: 4, 5: 6, 7: 7}.get(g, 8 if g % 6 == 5 else 9)
        u = s
        for j in range(1, k+1):
            u = step(u, 1)
            assert bool(u) == (j < k)
            for _ in range(g-1):
                u = step(u, 0)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions')
    local()
    geometry()
    forcing()
    print('PASS: spare payments, physical geometry, four forks, distance obstruction')
    r3, r4 = machine(3), machine(4)
    admissible(r3, 3, 0, 885)
    sparse(r3)
    for m in (r3, r4):
        fail(m, '1111')
    cases = ((1, 3, 87, '101010100101'),
             (2, 6, 323, '10010100101001'),
             (3, 10, 2017, '111000000111000000111'))
    for cap, width, count, word in cases:
        admissible(r4, cap, width, count)
        assert all(word[j:j+width-1].count('1') <= cap for j in range(len(word)))
        fail(r4, word)
    print('PASS: 336/482 states; max whole SE density 1/2, R3 gaps, R4 sharp 3/6/10')
