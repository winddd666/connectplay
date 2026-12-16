"""A two-signal fork with literal NE/V debts and a sharp transfer test."""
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


def open_frame():
    G = board([(0,Z),(2,Z),(4,Z),(1,N),(1,Z),(5,Z),(3,T),
               (5,N),(0,N),(0,W),(2,N)])
    white,black = set(),set()
    for key,seq in [((0,Z),[(57,56),(38,44)]),((2,Z),[(46,47),(58,34)]),
                    ((4,Z),[(23,17)]),((1,N),[(9,21)])]:
        b,w = play(G,key,seq)
        white.update(w)
        black.update(b)
    assert len(white) == len(black) == 6 and not white & black
    return G,white,black


def accounts(G,white,black):
    # Hard targets retained or installed at the switch.
    U = s((32,38,43))
    V = s((10,16,21))
    n = s((9,21))
    pivot = s((20,21))
    r = s((33,45))
    assert safe(G[0,Z]|{U-{38}}) and pts(0,[38]) <= black
    assert s((55,1,6)) in FR3
    assert n in FP and V in FP
    # Only those old short duties in this list are no longer required.
    a,b,c = s((12,23,29)),s((40,45,51)),s((28,33,39))
    assert a in FR4 and a-{23} in G[4,Z] and {b,c} <= FR5
    obligations = [(4,a),(5,b),(5,c),(1,V),(1,n)]
    D = pts(1,V)|pts(4,[5])
    C = pts(1,n)|pts(5,r)
    rights = [pts(0,U),pts(3,[55,1,6],T),C,D]
    counts = [0,0,0,0,0]
    all_old = set()
    for i,u in obligations:
        z = pts(i,u)
        x,y = min(z)
        d = int(i == 1 and u == n)
        length = len(u)
        assert z == {(x+j*d,y+j) for j in range(length)}
        for shift in range(length-7,1):
            t = seven(x+shift*d,y+shift,d)
            all_old.add(s(t))
            if t & white:
                counts[0] += 1
            else:
                who = [j for j,arm in enumerate(rights,1) if arm<=t]
                assert len(who) == 1
                counts[who[0]] += 1
    assert len(all_old)==25 and counts==[16,1,1,4,4]
    assert pts(1,pivot) <= {(-1+j,4-j) for j in range(7)}
    assert line(-3) in all_old and seven(5,-8) in all_old
    print('old incidences by White,U,R3,C,D',counts,'unique',len(all_old))
    # Shared 21, distinct virtual points; do not test the ledgers separately.
    G[1,Z] = (FP-{V,n})|{pivot}
    G[5,Z] = FR5-{b,c}
    G[4,Z] = G[4,Z]-{a-{23}}
    assert safe(G[1,Z]|{n|{A},V|{B}})
    assert safe(G[5,Z]|{r|{A}})
    assert safe(G[4,Z]|{s((5,B))})
    assert not safe(G[1,Z]|{n|{A},V})
    assert not safe(G[1,Z]|{n})
    assert not safe(G[5,Z]|{r})
    return C,D


def lower(G,white,black,C,D):
    # Force the exterior stones of the two literal windows. These four
    # stations are unused during activation. Only ordinary hard duties
    # are used below, never a virtual point or the joint arms as a threat.
    for key,seq in [((5,N),[(39,40),(33,28),(45,52)]),
                    ((0,N),[(57,56)]),
                    ((0,W),[(49,37),(42,36),(48,50)]),
                    ((2,N),[(46,47),(59,53)])]:
        b,w = play(G,key,seq,True)
        black.update(b)
        white.update(w)
    X,Y = line(-3),seven(5,-8)
    assert X-black == C and Y-black == D and not (X|Y)&white
    # 21 -> 20, then 9 requires a real gift into R5.
    q = 1,Z
    b,w = play(G,q,[(21,20)],True)
    black.update(b|pts(1,[9]))
    white.update(w)
    G[q] = after(G[q],9,None)
    assert X-black == pts(5,[33,45])
    b,w = play(G.copy(),(5,Z),[(39,40),(45,52)],True)
    assert X-(black|b) == pts(5,[33]) and not (w|white)&X
    # Any preserving reply must thus be in R5, disjoint from P and Y.
    assert not pts(5,R5)&Y
    b,w = play(G,q,[(16,22)],True)
    black.update(b|pts(1,[10]))
    white.update(w)
    assert Y-black == pts(4,[5]) and not Y&white
    assert not black&white
    # Every original station has even size. Each real transfer flips
    # its two endpoint parities, so both leaves now have odd vacancy.
    print('forced cross replies at Black 9 and Black 10; leaves odd/odd')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    game,w,b = open_frame()
    c,d = accounts(game,w,b)
    lower(game,w,b,c,d)
