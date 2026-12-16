"""One seam with a provably necessary round trip."""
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



a,b,c = s((9,21)),s((14,20)),s((22,))
x,y,l = s((33,)),s((27,33,40)),s((28,33,39))
z = s((2,14,26))
pivot = s((21,22))
fp = (FP-{a,z})|{pivot}
fr = FR5-{l,y}


def protocols():
    assert {a,z} <= FP and {l,y} <= FR5
    assert safe(fp) and safe(fr)
    # Distinct complementary tickets A and B.
    h = fp|{a|{A},b|{A,B},c|{A,B}}
    k = fr|{x|{A},y|{B},l|{B}}
    assert safe(h) and safe(k)
    for t in (set(),{A},{B},{A,B}):
        for u,w in ((a,x),(b,y),(c,l)):
            assert any(e<=u|t for e in h) or any(e<=w|({A,B}-t) for e in k)
    print('three contacts, two tickets PASS')


def horizontal(x,y):
    return {(x+t,y) for t in range(7)}


def se(x,y):
    return {(x+t,y-t) for t in range(7)}


def receipts():
    G = board([(0,Z),(1,Z),(2,Z),(3,Z),(4,Z),(5,Z),
               (0,N),(1,N),(5,N)])
    # Two unchanged seed stations; the others stay fresh.
    B0,W0 = play(G,(0,Z),[(37,49),(43,50)])
    bb,ww = play(G,(0,N),[(37,49),(43,50)])
    B0.update(bb)
    W0.update(ww)
    assert {(6,2),(1,-3)} <= W0
    assert s((46,53,59)) in FR2
    assert pts(1,pivot) <= se(5,-2)
    assert pts(0,[50]) <= se(5,3)
    assert pts(0,[50],N) <= se(0,-2)
    assert pts(1,a) == {(4,-3),(5,-2)}
    assert pts(1,z) == {(2,-2),(3,-1),(4,0)}
    assert pts(5,l) == {(6,-2),(6,-1),(6,0)}
    assert pts(5,y) == {(5,-1),(6,-1),(7,-1)}
    H = pts(1,b)|pts(5,y)
    C = pts(1,a)|pts(5,x)
    D = pts(1,c)|pts(5,l)
    assert C == {(4+j,-3+j) for j in range(3)}
    # Receipt for every incidence of every displaced duty.
    for j in range(-2,3):
        assert pts(0,[50],N if j<2 else Z) <= seven(j,j-4,1)
    for j in range(-6,-1):
        assert (pts(0,[50]) if j==-2 else D) <= seven(6,j)
    for j in range(1,6):
        assert (H if j<=3 else pts(2,[46,53,59])) <= horizontal(j,-1)
    for j in range(-5,1):
        assert (C if j>-5 else {(4+k,-3+k) for k in (-5,-4,-3)}) <= line(j)
    G[1,Z],G[5,Z] = fp,fr
    for key,seq in [((1,N),[(21,9)]),((5,N),[(39,40),(33,28),(45,52)]),
                    ((0,N),[(57,56)]),((3,Z),[(7,6)]),((2,Z),[(46,47)]),
                    ((0,Z),[(56,57),(44,32)]),((4,Z),[(17,12),(11,0)])]:
        bb,ww = play(G,key,seq,True)
        B0.update(bb)
        W0.update(ww)
    assert len(B0)==len(W0)==15 and not B0&W0
    assert line(-4)-B0 == C and horizontal(2,-1)-B0 == H and seven(6,-5)-B0 == D
    assert not (C|H|D|B0)&W0
    print('21 incidences, three physical crossings simultaneously isolated PASS')


def roundtrip():
    # After B33 the real seven contacts have these live residues.
    C,H,D = a,b|{27,40},c|{28,39}
    assert C == (a|x)-{33} and H == (b|y)-{33} and D == (c|l)-{33}
    # A response outside P lets 21 fork 22 and 9.
    assert pivot in fp and C == {9,21}
    # For every P gift other than 22, B22 followed by any
    # non-R5 reply leaves 39 forking 40 and 28.
    assert s((39,40)) in fr and D-{22} == {28,39}
    # For W22, 9,25,14 force three replies, none in H.
    f = after(fp|{C},None,22)
    bb,ww = play({(1,Z):f},(1,Z),[(9,21),(25,26),(14,8)],True)
    assert not pts(1,b)&ww and not pts(1,[20])&bb
    assert H-{14,20} == {27,40} and s((39,40)) in fr
    print('both useful directions forced in a single isolation PASS')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    protocols()
    receipts()
    roundtrip()
