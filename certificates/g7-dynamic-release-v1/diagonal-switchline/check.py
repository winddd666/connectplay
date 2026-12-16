"""Diagonal switchline: one real transfer per three activated stations."""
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
N = (-5,-5)
groups = (O,P,R2,R3,R4,R5)
duties = (FO,FP,FR2,FR3,FR4,FR5)
s = frozenset


def pts(i,labels,off=Z):
    a,b = off
    return {(groups[i][j][0]+a,groups[i][j][1]+b) for j in labels}



def ma(*labels):
    return sum(1<<j for j in set(labels))


def assemble(raw):
    return frozenset(ma(*e) for e in raw)


def take(f, black, white):
    return frozenset(e&~ma(black) for e in f if not e&ma(white))


X,Y = ma(60),ma(61)  # private incoming (left), outgoing (right) tickets
A,Z0,V = ma(9,21),ma(2,14,26),ma(2,8,15,21)
L,H,R = ma(28,33,39),ma(27,33,40),ma(40,45,51)
U = ma(38,44,57)
T0 = ma(38,50)
C,D = ma(9,21,33),ma(22,28,33,39)
J = ma(14,20,27,33,40)
p,q,r = ma(14,26,38,50),ma(2,14,26,38),ma(26,38,50)
removed = {A,Z0,V,L,H,R,U}
added = {ma(21,22),C,D,J,V|ma(28),R|ma(56),U|ma(51),
         Z0|T0,L|ma(44,50)}
old = assemble(FP|FR5|FO)
assert removed <= old
F = take((old-removed)|added,36,49)
assert len(F)==23

cache = lru_cache(None)


def onebits(n):
    while n:
        x=n&-n;n-=x;yield x


def red(F):
    F=sorted(F);s=[]
    for e in F:
        if not any(a&e==a for a in s):s.append(e)
    return tuple(s)


def child(F,b,w):
    return tuple(e&~b for e in F if not e&w)


def split(F):
    cc=[]
    for e in F:
        q=e;sf=[e]
        for n in range(len(cc)-1,-1,-1):
            m,f=cc[n]
            if m&e:
                q|=m;sf+=f
                del cc[n]
        cc.append((q,sf))
    return cc


def order(F):
    rank={};mates={};hits={}
    for e in F:
        weight=1<<max(0,8-e.bit_count())
        for x in onebits(e):
            rank[x]=rank.get(x,0)+weight
            hits[x]=hits.get(x,0)|e
            if e.bit_count()==2:mates[x]=e^x
    return sorted(rank,key=lambda x:-(rank[x]+(4096 if x in mates else 0))),mates,hits,rank


@cache
def safe(F):
    if not F:return True
    mult=on=pairs=0
    for e in F:
        if not (e&(e-1)):return False
        if e.bit_count()==2:
            if pairs&e:return False
            pairs|=e
        mult|=on&e;on|=e
    if len(F)==1:return True
    for e in F:
        solo=e&~mult
        if not solo:continue
        if solo&(solo-1):
            return safe(tuple(z for z in F if z!=e))
        if e.bit_count()==2:return safe(red(child(F,e^solo,solo)))
    cc=split(F)
    if len(cc)>1:return all(safe(tuple(sorted(q)))for _,q in cc)
    order0,mates,hits,rank=order(F)
    for b in order0:
        if b in mates:
            if not safe(red(child(F,b,mates[b]))):return False
            continue
        # All non-mate options ordered by bump for high overlap
        ws=sorted((x for x in order0 if x!=b),key=lambda x:-(rank[x]+(1024 if x&hits[b]else 0)))
        if not any(safe(red(child(F,b,w)))for w in ws):return False
    return True


def test(F):return safe(red(F))


@cache
def reserve(F,a,b):
    if a==0 or b==0:return False
    if a is None or any(e&a==e for e in F):
        return test(F+((b|Y,)if b is not None else ()))
    if b is None or any(e&b==e for e in F):
        return test(F+(a|X,))
    if test(F+(a,b)):return True
    # discard other disconnected components for local strategy
    cc=split(F+(a,b))
    if len(cc)>1:
        u=0
        for mask,h in cc:
            if mask&(a|b):u|=mask
            elif not test(h):return False
        if any(e&u==0 for e in F):
            return reserve(tuple(e for e in F if e&u),a,b)
    # Sufficient search filter only: check distinct individual tickets.
    if not test(F+(a|X,b|Y)):return False
    order0,_,_,_=order(F+(a,b))
    _,mates,_,_=order(F)
    if not any(test(child(F+(a,b),0,w))for w in order0):return False
    for z0 in order0:
        if z0 in mates:ws=(mates[z0],)
        else:
            if any(test(child(F+(r,),z0,0))for r in (a,b)):continue
            ws=[w for w in order0 if w!=z0]
        if not any(reserve(red(child(F,z0,w)),
                                                                                    None if w&a else a&~z0,
                                                                                    None if w&b else b&~z0)
                                                    for w in ws):return False
    return True



def replay():
    # Off trigger O can keep the old duties.
    s0 = assemble(FO)
    assert test(take(s0,36,49))
    s1 = take(s0,37,49)
    assert test(s1) and test(take(s1,43,50))
    # Ordinary duty tests and the three forms used in the construction.
    assert all(not test(F|{e}) for e in [r,Z0,T0])
    assert not test(F|{p,q})
    assert test(F|{p,Z0|X})
    assert test(F|{q,T0|Y})
    assert test(F|{Z0|X,T0|Y})
    assert reserve(red(F),Z0,T0)
    print('two ports, closed-cut obstruction, one-gift reserve PASS')


def line(x,y,dx,dy):
    return {(x+i*dx,y+i*dy) for i in range(7)}


def points(mask,off=Z):
    positions = {**P,**O,**R5}
    return {(x+off[0],y+off[1]) for i,(x,y) in positions.items() if mask&(1<<i)}



def old_count():
    # Residue keys encode translations only. Test a full translated tuple
    # of actual coordinates, never a set of folded point names.
    def key(xy):
        return ((xy[0]+xy[1])%10,(xy[0]-xy[1])%12)
    allgroups = groups + ({30:(3,2),31:(4,1)}, {3:(3,-3),4:(4,-4)})
    cover = duties + (((30,31),),((3,4),))
    reps = {key(xy):xy for mapping in allgroups for xy in mapping.values()}
    assert len(reps)==60
    claims = set()
    for mapping,ledger in zip(allgroups,cover):
        assert test(assemble(ledger))
        for row in ledger:
            a = [mapping[k] for k in row]
            for dx,dy in [(1,0),(0,1),(1,1),(1,-1)]:
                for j in range(7):
                    p0 = a[0][0]-j*dx,a[0][1]-j*dy
                    if set(a)<=line(*p0,dx,dy):
                        claims.add((key(p0),dx,dy))
    assert len(claims)==232
    assert all((key(xy),1,-1) not in claims for xy in [(5,-2),(5,3),(-1,9)])
    print('old 232/240 and missing SE classes PASS')


def physical():
    keys = {((x+y)%10,(x-y)%12) for m in (P,R5,O) for x,y in m.values()}
    assert len(keys)==32 and len(set(P)|set(O)|set(R5))==32
    assert s((12,23,29)) in FR4 and s((46,53,59)) in FR2
    assert points(C)=={(4,-3),(5,-2),(6,-1)}
    assert points(Z0)=={(2,-2),(3,-1),(4,0)}
    assert points(T0)=={(5,1),(6,2)}
    assert points(V)=={(x,-2) for x in range(2,6)}
    assert points(L)=={(6,y) for y in range(-2,1)}
    assert points(H)=={(x,-1) for x in range(5,8)}
    assert points(R)=={(7,y) for y in range(-1,2)}
    assert points(U)=={(5,1),(6,1),(8,1)}
    # All 6+5+4+5+5+5+4 old incidences.
    for j in range(-5,1):
        assert points(C,N if j==-5 else Z) <= line(4+j,-3+j,1,1)
    for j in range(-2,3):
        e = line(j,j-4,1,1)
        if j==-2:
            assert e == points(p,N)|points(Z0)
        elif j==-1:
            assert e == points(r,N)|points(q)
        else:
            assert points(Z0|T0)<=e
        if j<0:
            assert points(T0,N)|points(Z0) <= e
            assert points(ma(50),N)<=e
    for j in range(-1,3):
        assert (points(ma(49),N) if j==-1 else points(V|ma(28))) <= line(j,-2,1,0)
    for j in range(-6,-1):
        assert points(D if j<-2 else L|ma(44,50)) <= line(6,j,0,1)
    for j in range(1,6):
        assert (points(J) if j<=3 else pts(2,[46,53,59])) <= line(j,-1,1,0)
    for j in range(-5,0):
        assert (pts(4,[12,23,29]) if j==-5 else points(R|ma(56))) <= line(7,j,0,1)
    for j in range(2,6):
        assert points(U|ma(51)) <= line(j,1,1,0)
    assert points(ma(21,22))<=line(5,-2,1,-1)
    assert points(ma(49))<=line(5,3,1,-1)&line(-1,9,1,-1)
    print('34 receipts, two exact crossing shapes and three SE copies PASS')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    old_count()
    physical()
    replay()
