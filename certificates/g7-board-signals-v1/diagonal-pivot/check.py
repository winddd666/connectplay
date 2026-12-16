"""Turn an NE central pair into either of two real SE guards."""
from functools import lru_cache

O = {37: (4, 2), 49: (5, 3), 43: (5, 2), 50: (6, 2), 42: (4, 3), 48: (4, 4), 36: (3, 3), 38: (5, 1), 56: (7, 2), 57: (8, 1), 32: (5, 0), 44: (6, 1)}
FO = frozenset(map(frozenset, [(37, 49), (56, 57), (49, 50, 48), (37, 42, 48), (49, 42, 36), (56, 32, 44), (37, 43, 50, 56), (49, 43, 38, 32), (38, 57, 44)]))
P = {9: (4, -3), 21: (5, -2), 16: (5, -3), 22: (6, -3), 15: (4, -2), 20: (4, -1), 8: (3, -2), 10: (5, -4), 25: (3, 1), 26: (4, 0), 2: (2, -2), 14: (3, -1)}
FP = frozenset(map(frozenset, [(9, 21), (25, 26), (9, 16, 22), (21, 22, 20), (21, 16, 10), (26, 2, 14), (9, 15, 20, 26), (21, 15, 8, 2), (8, 25, 14)]))
R = {39: (6, 0), 40: (7, -1), 45: (7, 0), 52: (8, 0), 33: (6, -1), 28: (6, -2), 27: (5, -1), 51: (7, 1)}
FR = frozenset(map(frozenset, [(39, 40), (39, 45, 52), (40, 52, 28), (39, 33, 28), (40, 33, 27), (40, 45, 51), (39, 27, 51)]))

PAIR = frozenset((9,21))


def after(f,b,w):
    return frozenset(e-{b} for e in f if w not in e)


@lru_cache(None)
def safe(f):
    if not f:
        return True
    if min(map(len,f)) < 2:
        return False
    active = set().union(*f)
    return all(any(safe(after(f,b,w)) for w in active-{b}) for b in active)


def pivot(j):
    return (FP-{PAIR})|{frozenset((21,j))}


def se(x,y):
    return {(x+t,y-t) for t in range(7)}


def local():
    assert all(safe(f) for f in (FP,FO,FR))
    assert PAIR in FP and {P[21],P[22]} <= se(5,-2)
    assert {P[20],P[21]} <= se(-1,4)
    for j,w in ((20,10),(22,2)):
        assert safe(pivot(j))
        for b,c in ((9,21),(21,9)):
            u = after(pivot(j),b,j)
            assert safe(u) and safe(after(u,c,w))
    # A single White 21 can cover both sides on exactly six first hits.
    both = pivot(20)|pivot(22)
    opening = {b:{w for w in P if b!=w and safe(after(both,b,w))} for b in P}
    assert {b:ws for b,ws in opening.items() if ws} == {
        b:{21} for b in (9,10,15,16,20,22)}
    # Real anchors at -1 and 7, using the old replies in the adjacent
    # stations O[-1] and R[1]. Their interiors stay disjoint from 0..6.
    assert safe(after(FO,56,57))
    h = after(FR,39,40)
    assert safe(h) and safe(after(h,28,33))


def line(t):
    return 4+t, -3+t


def at(block,n,x):
    a,b = block[x]
    return a+5*n,b+5*n


def windows():
    # Every start in an NE line is one of five phases.
    for s in range(-5,1):
        full = {n for n in range(-2,3) if {5*n,5*n+1} <= set(range(s,s+7))}
        assert full == ({-1,0} if s == -5 else {0,1} if s == 0 else {0})
    left,right = set(range(-5,2)),set(range(7))
    for s in range(-4,0):
        assert set(range(s,s+7)) <= left|right
    assert all(-1 in range(s,s+7) for s in range(-5,0))
    assert 4 in right
    # The two private-window eligible sites separated by one dry seam.
    assert line(-1) == at(O,-1,57) and line(7) == at(R,1,33)
    assert all({-1,7} & set(range(n+s,n+s+7)) for n in (0,5) for s in range(-4,0))
    assert not {-1,7} & right


def forced(f,seq,need):
    used = set()
    black = set()
    for b,w in seq:
        assert b!=w and not {b,w} & used
        assert frozenset((b,w)) in f
        used.update((b,w))
        black.add(b)
        f = after(f,b,w)
        if need <= black:
            return len(black)
    raise AssertionError((seq,need))


def dry():
    # Geometry t mod 5 along the line is 9,21,33,45,57; the block
    # changes at offsets 2,4,5. No point is folded into another copy.
    stations = {'P':P,'R':R,'O':O}
    costs = {}
    for s in range(-4,1):
        pieces = {}
        for t in range(s,s+7):
            n,r = divmod(t,5)
            k,x = (('P',9),('P',21),('R',33),('R',45),('O',57))[r]
            assert line(t) == at(stations[k],n,x)
            pieces.setdefault((k,n),set()).add(x)
        blocks = [set(at(stations[k],n,x) for x in stations[k]) for k,n in pieces]
        assert len(set().union(*blocks)) == sum(map(len,blocks))
        if s == 0:
            assert not set(pieces) & {('O',-1),('R',1)}
        costs[s] = 0
        for (k,n),need in pieces.items():
            if k == 'R':
                cost = forced(FR,[(39,40),(33,28),(45,52)],need)
            elif k == 'O':
                cost = forced(FO,[(57,56)],need)
            else:
                alts = [
                    forced(pivot(20),[(21,20),(16,10),(9,22)],need),
                    forced(pivot(22),[(22,21),(9,16)] if need == {9}
                           else [(21,22),(26,25),(2,14),(15,8),(9,20)],need)]
                if need != PAIR:
                    x, = need
                    alts.append(forced(FP,[(x,30-x)],need))
                cost = max(alts)
            costs[s] += cost
    assert max(costs.values()) == costs[0] == 14
    print('dry-window forcing budgets by start:',costs)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    local()
    windows()
    dry()
    print('NE release, SE pivots and two-sided conflict PASS')
