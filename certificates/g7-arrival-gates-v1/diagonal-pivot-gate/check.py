"""NE-to-SE gate: two monotone tickets, one essential handoff."""
from functools import lru_cache

# Physical W10 prototypes: label -> representative, plus original duties.
O = {37: (4, 2), 49: (5, 3), 43: (5, 2), 50: (6, 2), 42: (4, 3), 48: (4, 4), 36: (3, 3), 38: (5, 1), 56: (7, 2), 57: (8, 1), 32: (5, 0), 44: (6, 1)}
FO = frozenset(map(frozenset, [(37, 49), (56, 57), (49, 50, 48), (37, 42, 48), (49, 42, 36), (56, 32, 44), (37, 43, 50, 56), (49, 43, 38, 32), (38, 57, 44)]))
P = {9: (4, -3), 21: (5, -2), 16: (5, -3), 22: (6, -3), 15: (4, -2), 20: (4, -1), 8: (3, -2), 10: (5, -4), 25: (3, 1), 26: (4, 0), 2: (2, -2), 14: (3, -1)}
FP = frozenset(map(frozenset, [(9, 21), (25, 26), (9, 16, 22), (21, 22, 20), (21, 16, 10), (26, 2, 14), (9, 15, 20, 26), (21, 15, 8, 2), (8, 25, 14)]))
R2 = {46: (8, -1), 47: (9, -2), 53: (9, -1), 59: (10, -1), 41: (8, -2), 35: (8, -3), 34: (7, -2), 58: (9, 0)}
FR2 = frozenset(map(frozenset, [(46, 47), (46, 53, 59), (47, 59, 35), (46, 41, 35), (47, 41, 34), (47, 53, 58), (46, 34, 58)]))
R3 = {6: (1, 0), 7: (2, -1), 13: (2, 0), 19: (3, 0), 1: (1, -1), 55: (1, -2), 54: (0, -1), 18: (2, 1)}
FR3 = frozenset(map(frozenset, [(6, 7), (6, 13, 19), (7, 19, 55), (6, 1, 55), (7, 1, 54), (7, 13, 18), (6, 54, 18)]))
R4 = {17: (6, -4), 12: (7, -5), 23: (7, -4), 24: (8, -4), 11: (6, -5), 0: (6, -6), 5: (5, -5), 29: (7, -3)}
FR4 = frozenset(map(frozenset, [(17, 12), (17, 23, 24), (12, 24, 0), (17, 11, 0), (12, 11, 5), (12, 23, 29), (17, 5, 29)]))
R5 = {39: (6, 0), 40: (7, -1), 45: (7, 0), 52: (8, 0), 33: (6, -1), 28: (6, -2), 27: (5, -1), 51: (7, 1)}
FR5 = frozenset(map(frozenset, [(39, 40), (39, 45, 52), (40, 52, 28), (39, 33, 28), (40, 33, 27), (40, 45, 51), (39, 27, 51)]))

E,T,Z = (5,5),(6,-6),(0,0)
N,W = (-5,-5),(1,-11)  # -E, T-E
A,B = -1,-2             # distinct virtual points
groups = (O,P,R2,R3,R4,R5)
duties = (FO,FP,FR2,FR3,FR4,FR5)
s = frozenset


def pts(i,labels,off=Z):
    a,b = off
    return {(groups[i][j][0]+a,groups[i][j][1]+b) for j in labels}


def after(f,b,w):
    return s(e-{b} for e in f if w not in e)


@lru_cache(None)
def safe(f):
    if not f:
        return True
    if min(map(len,f)) < 2:
        return False
    active = set().union(*f)
    return all(any(safe(after(f,b,w)) for w in active-{b}) for b in active)


def board(frames):
    sets = [pts(i,groups[i],off) for (i,off) in frames]
    assert len(set().union(*sets)) == sum(map(len,sets))
    return {(i,off):duties[i] for i,off in frames}


def play(G,key,seq,forced=False):
    i,off = key
    f = G[key]
    black,white = set(),set()
    for b,w in seq:
        assert b != w and not {b,w} & (black|white)
        if forced:
            assert s((b,w)) in f
        black.add(b)
        white.add(w)
        f = after(f,b,w)
        if not forced:
            assert safe(f)
    G[key] = f
    return pts(i,black,off),pts(i,white,off)


def seven(x,y,d=0):
    return {(x+k*d,y+k) for k in range(7)}


def line(k):
    return seven(4+k,-3+k,1)



a,b = s((9,21)),s((14,20))
x,y = s((33,)),s((27,33,40))
v,l = s((10,16,21)),s((28,33,39))
pivot = s((20,21))
fp = (FP-{a,v})|{pivot}
fr = FR5-{l,y}


@lru_cache(None)
def reserve(f,h,k):
    # h,k are families (one local arm or no remaining obligation).
    if safe(f|h):
        return True
    if s() in h|k:
        return False
    active = set().union(*(f|h|k))
    if not any(safe(after(f|h|k,None,w)) for w in active):
        return False
    for z in active:
        if safe(after(f,z,None)):
            continue
        if not any(reserve(*(after(g,z,w) for g in (f,h,k))) for w in active-{z}):
            return False
    return True


def protocols():
    assert {a,v} <= FP and {l,y} <= FR5
    # Distinct complementary tickets A and B. Y contains X.
    h = fp|{a|{A},b|{A,B}}
    k = fr|{x|{A},y|{B}}
    assert safe(h) and safe(k)
    for t in (set(),{A},{B},{A,B}):
        for u,w in ((a,x),(b,y)):
            assert any(e<=u|t for e in h) or any(e<=w|({A,B}-t) for e in k)
    # One-ticket tests. The first two also have short direct attacks.
    assert not safe(fp|{a})
    assert not safe(fp|{b|{A}})
    assert not safe(fr|{y,x|{A}})
    play({(1,Z):fp},(1,Z),[(20,21),(25,26),(14,8)],True)
    # The more flexible one-handoff policy.
    assert not (x & set().union(*fr))
    assert safe(fr|{y})
    assert reserve(fp,s((a,)),s((b,)))
    print('two tickets, one-handoff reserve PASS',reserve.cache_info().currsize)


def horizontal(x,y):
    return {(x+t,y) for t in range(7)}


def receipts():
    G = board([(0,Z),(1,Z),(2,Z),(3,Z),(4,Z),(5,Z),
               (0,N),(1,N),(5,N)])
    # Two unchanged seed stations; the others stay fresh.
    b0,w0 = play(G,(0,Z),[(57,56),(38,44)])
    b4,w4 = play(G,(4,Z),[(17,12),(29,5)])
    assert {(6,1),(5,-5)} <= w0|w4
    U = s((32,38,43))
    assert safe(G[0,Z]|{U-{38}})
    assert not pts(0,U)&w0 and pts(0,[38]) <= b0
    assert s((0,11,17)) in FR4 and s((46,53,59)) in FR2
    assert pts(1,pivot) <= {(-1+j,4-j) for j in range(7)}
    assert pts(1,a) == {(4,-3),(5,-2)}
    assert pts(1,v) == {(5,-4),(5,-3),(5,-2)}
    assert pts(5,l) == {(6,-2),(6,-1),(6,0)}
    assert pts(5,y) == {(5,-1),(6,-1),(7,-1)}
    H = pts(1,b)|pts(5,y)
    C = pts(1,a)|pts(5,x)
    assert C == {line_point(j) for j in range(3)}
    # Receipt for every incidence of every displaced duty.
    for j in range(-8,-3):
        assert (pts(4,[5]) if j<-4 else pts(0,U)) <= seven(5,j)
    for j in range(-6,-1):
        assert (pts(4,[0,11,17]) if j==-6 else pts(0,[44])) <= seven(6,j)
    for j in range(1,6):
        assert (H if j<=3 else pts(2,[46,53,59])) <= horizontal(j,-1)
    for j in range(-5,1):
        assert (C if j>-5 else {line_point(k) for k in (-5,-4,-3)}) <= line(j)
    # Stronger than a formal crossing-only lower: both debts can be
    # isolated in their actual sevens under the displayed isolated switch.
    G[1,Z],G[5,Z] = fp,fr
    B0,W0 = b0|b4,w0|w4
    for key,seq in [((1,N),[(21,9)]),((5,N),[(39,40),(33,28),(45,52)]),
                    ((0,N),[(57,56)]),((3,Z),[(7,6)]),((2,Z),[(46,47)])]:
        bb,ww = play(G,key,seq,True)
        B0.update(bb)
        W0.update(ww)
    assert line(-4)-B0 == C and horizontal(2,-1)-B0 == H
    assert not (C|H|B0)&W0
    assert s((20,21)) in fp
    assert C-pts(1,[21,9]) == pts(5,[33])
    print('21 incidences, both physical crossings simultaneously isolated PASS')


def line_point(t):
    return (4+t,-3+t)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    protocols()
    receipts()
