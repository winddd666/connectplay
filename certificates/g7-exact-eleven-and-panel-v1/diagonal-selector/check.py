"""One ring, k live pair choices. Run python3 -B check.py without -O."""
from itertools import combinations, product
from functools import lru_cache

if not __debug__:
    raise RuntimeError('assertions required')


def M(*s):
    return sum(1 << x for x in set(s))


def each(m):
    while m:
        k = m & -m
        yield k
        m ^= k


def goals(*s):
    return frozenset(M(*x) for x in s)


def residual(H,b=0,w=0):
    return frozenset(t & ~b for t in H if not t & w)


@lru_cache(None)
def safe(H):
    if any(t.bit_count() < 2 for t in H):
        return False
    free = 0
    for t in H:
        free |= t
    for b in each(free):
        if not any(safe(residual(H,b,w)) for w in each(free ^ b)):
            return False
    return True


# Late gift in a selector. c=0, cross 1:2, ordinary 3:4 and 5:6,
# arms 13 and 25, and private ticket 7.
small = goals((0,1,2),(0,3,4),(0,5,6))
assert safe(small | goals((1,3),(2,5,7)))
assert safe(small | goals((2,5),(1,3,7)))


def pattern(n,pa,pb):
    if pa & pb:
        return False
    def color(i):
        return int(i in pa) + 2*int(i in pb)
    used = set()
    for a in (0,1):
        count = 0
        for i in range(a,n,2):
            j = (i+1) % n
            u,v = color(i),color(j)
            if u and v:
                if u == v or {i,j} & used:
                    return False
                used.update((i,j))
                count += 1
        if count != 1:
            return False
    return True


def exceptions(n):
    # Optional center pair absent. Test all ordered labels A,B and
    # every first White outer gift when n<10. The surviving arm must
    # be forceable, not necessarily without a final free answer.
    H = goals(*[(i,(i+1)%n,n+i%2) for i in range(n)])
    points = set(range(n))
    count = 0
    for a in range(2,n//2+1):
        for b in range(2,n//2+1):
            for A in combinations(points,a):
                for B in combinations(points-set(A),b):
                    if not pattern(n,set(A),set(B)):
                        continue
                    for w in points:
                        assert any(w not in t and not safe(
                            residual(H|{M(*t)},w=M(w))) for t in (A,B))
                        count += 1
    assert count
    return count


X = [
 {37:(4,2),49:(5,3),43:(5,2),50:(6,2),42:(4,3),48:(4,4),36:(3,3),
  38:(5,1),56:(7,2),57:(8,1),32:(5,0),44:(6,1)},
 {9:(4,-3),21:(5,-2),16:(5,-3),22:(6,-3),15:(4,-2),20:(4,-1),
  8:(3,-2),10:(5,-4),25:(3,1),26:(4,0),2:(2,-2),14:(3,-1)},
 {46:(8,-1),47:(9,-2),53:(9,-1),59:(10,-1),41:(8,-2),
  35:(8,-3),34:(7,-2),58:(9,0)},
 {6:(1,0),7:(2,-1),13:(2,0),19:(3,0),1:(1,-1),
  55:(1,-2),54:(0,-1),18:(2,1)},
 {17:(6,-4),12:(7,-5),23:(7,-4),24:(8,-4),11:(6,-5),
  0:(6,-6),5:(5,-5),29:(7,-3)},
 {39:(6,0),40:(7,-1),45:(7,0),52:(8,0),33:(6,-1),
  28:(6,-2),27:(5,-1),51:(7,1)},
 {30:(3,2),31:(4,1)}, {3:(3,-3),4:(4,-4)}
]
H = [
 goals((37,42,48),(37,49),(36,42,49),(32,38,43,49),(48,49,50),
       (32,44,56),(37,43,50,56),(38,44,57),(56,57)),
 goals((9,21),(2,8,15,21),(10,16,21),(9,16,22),(20,21,22),
       (8,14,25),(2,14,26),(9,15,20,26),(25,26)),
 goals((35,41,46),(34,41,47),(46,47),(34,46,58),
       (47,53,58),(35,47,59),(46,53,59)),
 goals((6,7),(7,13,18),(6,13,19),(1,7,54),
       (6,18,54),(1,6,55),(7,19,55)),
 goals((5,11,12),(0,11,17),(12,17),(0,12,24),(17,23,24),
       (5,17,29),(12,23,29)),
 goals((28,33,39),(27,33,40),(39,40),(27,39,51),
       (40,45,51),(28,40,52),(39,45,52)),
 goals((30,31)), goals((3,4))
]
P,O,A,B = M(25,26),M(48,49,50),M(27,28),M(51,52)


def points(i,m,d=0):
    return frozenset((x+6*d,y-6*d) for j,(x,y) in X[i].items() if m&M(j))


def receipt(i,old,arm,expected):
    pairs = []
    for x,y in sorted(points(i,old)):
        for k in range(7):
            t = x-k,y+k
            s = frozenset((t[0]+j,t[1]-j) for j in range(7))
            if points(i,old)<=s:
                assert (s & frozenset(X[5].values())) in (
                    frozenset(), points(5,arm), frozenset({X[5][27]}),
                    frozenset({X[5][51]}))
                for d in (-1,0):
                    if points(5,arm,d)<=s:
                        pairs.append((t,d))
    assert set(pairs)==expected


def checkboard():
    pos = [(x,y) for group in X for x,y in group.values()]
    assert len(pos)==len({((x+y)%10,(x-y)%12) for x,y in pos})==60
    assert all(safe(h) for h in H)
    directions = [(1,0),(0,1),(1,1),(1,-1)]
    wins = set()
    for i,h in enumerate(H):
        for m in h:
            x,y = min(points(i,m))
            for j,(a,b) in enumerate(directions):
                for k in range(7):
                    u,v = x-k*a,y-k*b
                    if points(i,m) <= {(u+r*a,v+r*b) for r in range(7)}:
                        wins.add((j,(u+v)%10,(u-v)%12))
    assert len(wins)==232
    receipt(1,P,A,{((x,4-x),-1 if x<0 else 0) for x in range(-2,4)})
    receipt(0,O,B,{((x,8-x),-1 if x<2 else 0) for x in range(5)})
    rim = (27,51,45,52,28,33)
    assert H[5]==goals((39,40),*((39+i%2,u,rim[(i+1)%6])
                                for i,u in enumerate(rim)))
    assert pattern(6,{0,4},{1,3})
    # Both potential charges cost zero on their own; neither is
    # forced if White can protect their union as the extra duty.
    assert safe(H[5]|{A|B})
    assert all(not safe(H[5]|{m|M(60)}) for m in (A,B))
    # Actual payment to the center of R5 covers the A arm; no
    # future physical transfer back into this station required.
    assert safe(residual(H[5]|{A},w=M(39)))
    assert safe(residual(H[5]|{A},b=M(40,52),w=M(39,28)))
    # P: charging 25 or 26 singly allows a free move, not both.
    h = H[1]-{P}
    assert all(safe(residual(h,b=t)) for t in each(P))
    assert not safe(residual(h,b=P))
    assert safe(residual(h,b=P,w=M(14)))
    # O: White 37 suffices for Black to take all of 48,49,50.
    assert safe(residual(H[0]-{O},b=O,w=M(37)))
    assert (3,8,2) not in wins
    assert points(0,M(49,50))|points(5,B)|points(2,M(53))|points(0,M(48,49),1) == {
        (5+j,3-j) for j in range(7)}
    return len(wins)


def physical():
    # Need no cooperative first move in the selector theorem.
    # A separate real prefix can pay the launch credits.
    assert safe(residual(H[1],b=M(9),w=M(21)))
    assert safe(residual(H[1],b=M(9,10),w=M(21)))
    assert all(safe(residual(H[0],b=e,w=M(37))) for e in each(O))
    both = H[5]|{A,B}
    assert safe(residual(both,w=M(39,40)))
    assert not any(safe(residual(both,w=M(j))) for j in X[5])
    assert safe(residual(H[5]|{B},w=M(39)))
    assert safe(residual(H[5]|{A,B|M(60)},w=M(39)))

    # Charge independent portions of literal endpoint windows.
    # Every answer is compulsory under the retained short duties.
    proofs = [
        (5,A,[(39,40),(28,33),(27,51)]),
        (5,B,[(39,40),(51,27),(52,45)]),
        (4,M(24,29),[(12,17),(24,0),(29,23)]),
        (2,M(53),[(46,47),(35,41),(34,58),(53,59)]),
        (1,M(25),[(25,26)]), (1,M(26),[(26,25)]),
        (0,M(48),[(37,49),(48,42)]),
        (0,M(50),[(37,49),(42,48),(56,57),(32,44),(50,43)]),
    ]
    for i,m,L in proofs:
        b=w=0
        for x,y in L:
            assert not (b|w)&M(x,y)
            assert M(x,y) in residual(H[i],b,w)
            b|=M(x)
            w|=M(y)
        assert b&m==m
    for i,u,v,d,first,last in [
            (1,P,A,points(4,M(24,29)),26,25),
            (0,O,B,points(2,M(53)),50,48)]:
        for s in (points(i,M(first))|points(i,u,1),points(i,u)|points(i,M(last),1)):
            r=s|d|points(5,v)
            x,y=min(r)
            assert r=={(x+j,y-j) for j in range(7)}


states=list(product(range(3),range(4)))


def deposits(st,L):
    p,o=st
    n=int(p>0)+max(0,o-1)
    return (n>=2) if L else int(n>0)+int(n==3)


def gate(x,y,L):
    # Requests toward common L or R gate. Return ticket owner,
    # if some unfinished O must lend its final point to this gate.
    paid=int(L)+deposits(x,L)+deposits(y,L)
    a=any(p>0 for p,o in (x,y))
    b=[j for j,(_,o) in enumerate((x,y)) if o>=2]
    if a or b:
        assert paid
    if any(p==2 and o==3 for p,o in (x,y)):
        assert paid>=2
    if paid==1 and a and b:
        assert len(b)==1 and (x,y)[b[0]][1]==2
        return b[0]


def transfers():
    for x,y,z in product(states,repeat=3):
        assert not (gate(x,y,True)==1 and gate(y,z,False)==0)
        assert not (gate(x,y,False)==1 and gate(y,z,True)==0)
    for x,y in product(states,repeat=2):
        for L in (False,True):
            gate(x,y,L)
    return 2*len(states)**3


if __name__=='__main__':
    print('gift kernel OK; exceptional labelled tests:',exceptions(6),exceptions(8))
    print('baseline',checkboard(),'/240; 6+5 physical receipts and SE gap OK')
    physical()
    print('charge scripts and terminal lower bound OK;',transfers(),'local profiles OK')
