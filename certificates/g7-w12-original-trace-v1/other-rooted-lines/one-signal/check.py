"""Finite cross-checks for the one-signal substitution theorem."""
from collections import Counter
from functools import lru_cache
from itertools import combinations, combinations_with_replacement, product


def bits(v):
    while v:
        y=v&-v
        yield y
        v^=y


def minimal(F):
    A=[]
    for t in sorted(set(F)):
        if not any(x&t==x for x in A):
            A.append(t)
    return tuple(A)


def play(F,b,w):
    return minimal(t&~b for t in F if not t&w)


@lru_cache(300000)
def safe(F):
    if not F:
        return True
    if any(t.bit_count()<2 for t in F):
        return False
    area=0
    for t in F:
        area|=t
    for x in bits(area):
        if not any(safe(play(F,x,y)) for y in bits(area^x)):
            return False
    return True


def kind(n,F,C):
    if not safe(F):
        return 'B'
    if safe(minimal(F+C)):
        return 'H'
    if safe(minimal(F+tuple(e | (1<<n) for e in C))):
        return 'S'
    return 'N'


def antichains(n):
    def rec(start,F):
        yield F
        for e in range(start,1<<n):
            if not any(z&e==z for z in F):
                yield from rec(e+1,F+(e,))
    yield from rec(0,())


def modules(n):
    ac=list(antichains(n))
    return [(F,C,kind(n,F,C)) for F,C in product(ac,repeat=2) if safe(F)]


def direct(n,parts,outer):
    # An outer term imposes every Cartesian product of its local events.
    hard=[g<<(i*n) for i,(F,C,r) in enumerate(parts) for g in F]
    for term in outer:
        arms=[tuple(x<<(i*n) for x in T)
              for i,(F,T,r) in enumerate(parts) if term>>i&1]
        hard.extend(map(sum,product(*arms)))
    return safe(minimal(hard))


def rewrite(parts,outer):
    removed=sum(1<<i for i,(_,_,r) in enumerate(parts) if r=='H')
    always=sum(1<<i for i,(_,_,r) in enumerate(parts) if r=='N')
    return safe(minimal(t&~always for t in outer if not t&removed))


def finite():
    pool=modules(3)
    count=0
    assert {p[2] for p in pool}==set('HSN')
    for a,b in combinations_with_replacement(pool,2):
        z=a[2]+b[2]
        assert direct(3,[a,b],(3,))==('H' in z or z=='SS')
        count+=1
    print("three-cell modules",len(pool),Counter(p[2] for p in pool),
          "unordered Cartesian joins",count)
    pool=modules(2)
    rules=list(antichains(3))
    assert len(rules)==20
    count=0
    for ps in product(pool,repeat=3):
        for f in rules:
            assert direct(2,ps,f)==rewrite(ps,f)
            count+=1
    print("all monotone three-input formulas on two-cell modules",count)


def weights():
    # Four disjoint modules; distinct contacts, repeated weights, zero weights.
    ps=[((),(1,2),'N'), ((),(1,),'S'), ((3,),(3,),'H'),
        ((3,),(5,6),'S')]
    assert all(kind(3,f,c)==r for f,c,r in ps)
    checks=0
    for w in product(range(4),repeat=4):
        z=w[0]
        high=z+max(w[1],w[3])
        low=z+min(w[1],w[3])
        # The private marker itself is encoded as one extra ordinary module.
        for t in range(sum(w)+2):
            terms=minimal(a for a in range(16) if
                          sum(v for i,v in enumerate(w) if a>>i&1)>=t)
            assert direct(3,ps,terms)==(high<t)
            assert direct(3,ps+[((),(1,),'S')],tuple(e|16 for e in terms))==(low<t)
            checks+=2
    print("weighted threshold and marker tests",checks)


def real_cross():
    # p,x,a,y,b then the padding points and mates.
    P=[(0,0),(1,0),(2,0),(0,1),(0,2)]
    lines=[{(t,0) for t in range(7)},{(0,t) for t in range(7)}]
    pads=[]
    for i,L in enumerate(lines):
        for point in sorted(L-set(P)):
            u,v=point
            pad_mate=(u,-1) if i==0 else (-1,v)
            pads.append({point,pad_mate})
            P.extend([point,pad_mate])
    assert len(P)==len(set(P))==21 and len(pads)==8
    assert all(a.isdisjoint(b) for a,b in combinations(pads,2))
    omit=set.union(*pads)
    F=minimal([2|8]+[sum(1<<P.index(q) for q in (L-omit)) for L in lines])
    assert set(F)=={10,7,25}
    assert kind(5,(10,),(6,24))=='S'
    assert kind(5,(10,),(6,))==kind(5,(10,),(24,))=='S'
    assert safe(F) and not safe((3,5))  # two separate markers at p
    # Each response leaves one pair that hits every remaining duty.
    def m(s):
        return sum(1<<'pxayb'.index(c) for c in s)
    for x,y,pair in [('p','x','yb'),('x','y','ap'),('y','x','bp'),
                     ('a','x','yb'),('b','y','xa')]:
        assert not m(x+y)&m(pair)
        assert all(m(pair)&z==m(pair) for z in play(F,m(x),m(y)))
    # Replacing p by two *different* ends does not generally create a
    # complete crossing. The diagonal matching is safe; the full 2x2 is not.
    assert safe((5,10)) and not safe((5,6,9,10))
    print("two true sevens, one local diagonal pair, eight paired pads")


def ring():
    # Keep the four non-centre duties after deleting 01,023,135.
    m=lambda t: sum(1<<int(j) for j in t)
    F=tuple(m(t) for t in ('045','067','146','127'))
    contacts=('56','37','24')
    labels=''.join(kind(8,F,tuple(m(t) for t in s))
                   for n in range(1,4) for s in combinations(contacts,n))
    assert labels=='SSSNSSN'
    # Both systems have exactly the same individual labels.
    assert safe(minimal(F+tuple(m(t)|256 for t in ('56','24'))))
    assert not safe(minimal(F+tuple(m(t)|256 for t in ('56','37'))))
    print('eight-cell ring 56,37,24 contacts:',labels)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError("enable assertions")
    real_cross()
    finite()
    weights()
    ring()
