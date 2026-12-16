"""Two reverse-nested contacts. A regression for the proof in README.md."""
from collections import Counter
from functools import lru_cache
from itertools import combinations_with_replacement


def bits(n):
    while n:
        p=n&-n
        n-=p
        yield p


def combine(F):
    u=0
    for e in F:
        u|=e
    return u


def trim(F):
    # Every proper subset is a smaller nonnegative integer.
    out=[]
    for e in sorted(set(F)):
        if not any(x&e==x for x in out):
            out.append(e)
    return tuple(out)


def play(F,b,w):
    return trim(e&~b for e in F if not e&w)


@lru_cache(250_000)
def white(F):
    """Direct minimax at a Black turn. A pass is dominated by a free point."""
    if not F:
        return True
    if any(e.bit_count()<=1 for e in F):
        return False
    live=combine(F)
    for b in bits(live):
        if not any(white(play(F,b,w)) for w in bits(live^b)):
            return False
    return True


# Zero is an unblocked contact already full of Black, -1 a White-blocked one.
def extend(F,C,extra=0):
    return F if C<0 else trim(F+(C|extra,))


def contact(C,b,w):
    return -1 if C<0 or C&w else C&~b


@lru_cache(None)
def coarse(F,U,L):
    if not white(F):
        return 'B'
    if white(extend(F,U)):
        return '5'
    p=1<<max(combine(F).bit_length(),U.bit_length(),L.bit_length())
    hard=white(extend(F,L))
    soft=white(extend(F,U,p))
    if hard and soft:
        return '4' if white(extend(extend(F,L),U,p)) else 'X'
    if hard:
        return '2'
    if soft:
        return '3'
    return '1' if white(extend(F,L,p)) else '0'


@lru_cache(None)
def classify(F,U,L):
    r=coarse(F,U,L)
    if r not in ('1','X'):
        return r
    if U==0:
        return r+'-'
    assert U>0 and L>0
    live=combine(F)|U|L
    for b in bits(live):
        if white(play(F,b,0)):
            continue
        for w in bits(live^b):
            q=classify(play(F,b,w),contact(U,b,w),contact(L,b,w))
            if r=='1' and q in ('1+','2','3','X-','X+','4','5'):
                break
            if r=='X' and q in ('X+','4','5'):
                break
        else:
            return r+'-'
    return r+'+'


# Canonical witnesses (number of cells, short, long, local antichain).
REPS={
    '0': (4,1,3,(5,10)),
    '1-':(3,1,3,(5,)),
    '1+':(4,1,3,(6,13)),
    '2': (2,1,3,(3,)),
    '3': (3,1,3,(6,)),
    'X-':(5,3,7,(9,14,22)),
    'X+':(2,1,3,()),
    '4': (3,3,7,(5,)),
    '5': (3,3,7,()),
}
NAMES=tuple(REPS)
TABLE=('--------+','-------++','------+++','---+-++++','----+++++',
       '---++++++','--+++++++','-++++++++','+++++++++')


def compatible(a,b):
    if a=='B' or b=='B':
        return False
    return TABLE[NAMES.index(a)][NAMES.index(b)]=='+'


def profile(A):
    _,u,l,f=A
    return classify(f,u,l)


def direct(A,B):
    n,u,l,f=A
    _,v,k,g=B
    # Real, not folded: these two sets of target bits are disjoint.
    W=f+tuple(e<<n for e in g)
    if l>=0 and v>=0:
        W+=(l|(v<<n),)
    if u>=0 and k>=0:
        W+=(u|(k<<n),)
    return white(trim(W))


def antichains(n):
    def rec(F,start):
        yield F
        for e in range(start,1<<n):
            if e.bit_count()>=2 and not any(x&e==x for x in F):
                H=F+(e,)
                if white(H):
                    yield from rec(H,e+1)
    yield from rec((),1)


def sample(n):
    # Up to a common relabeling every unblocked U subset L is an initial pair.
    for f in antichains(n):
        for k in range(n+1):
            for j in range(k+1):
                yield (n,(1<<j)-1,(1<<k)-1,f)


def tests():
    assert len(set(TABLE))==len(REPS)
    for a,A in REPS.items():
        assert profile(A)==a
        for b,B in REPS.items():
            assert direct(A,B)==compatible(a,b)==compatible(b,a)
    print('all 81 ordered joins; nine distinct rows',flush=True)
    items=[(A,profile(A)) for n in range(1,5) for A in sample(n)]
    print('labeled small contexts',len(items),dict(Counter(k for A,k in items)),flush=True)
    tested=0
    for (A,a),(B,b) in combinations_with_replacement(items,2):
        assert direct(A,B)==compatible(a,b),(A,B,a,b)
        tested+=1
    print('small direct unordered joins',tested,flush=True)
    white.cache_clear()
    tested=0
    for A in sample(5):
        a=profile(A)
        for b,B in REPS.items():
            assert direct(A,B)==compatible(a,b),(A,B,a,b)
            tested+=1
    print('five-cell contexts against representatives',tested,flush=True)


def witness():
    # Collinear short duties, plus exactly two true seven-windows.
    points=[(x,0) for x in range(-3,5)]+[(-2,1),(-2,2)]+[(x,1) for x in (-1,0,1,2)]
    assert len(set(points))==len(points)==14
    def cell(x,y=0):
        return 1<<points.index((x,y))
    a,u,v,b=cell(-3),cell(-2),cell(3),cell(4)
    c,d=cell(-2,1),cell(-2,2)
    pads=[cell(x)|cell(x,1) for x in (-1,0,1,2)]
    left=trim((a|c,u|c|d,*pads[:2]))
    right=trim(pads[2:])
    U=sum(cell(x) for x in (-2,-1,0))
    V=sum(cell(x) for x in (1,2,3))
    assert (combine(left)|U|a)&(combine(right)|V|b)==0
    assert classify(left,U,U|a)=='1+'
    assert classify(right,V,V|b)=='X+'
    lines=[sum(cell(i+j) for j in range(7)) for i in (-3,-2)]
    assert lines==[U|V|a,U|V|b]
    F=trim(left+right+tuple(lines))
    assert white(F)
    # Pad pairs stand from the start. On first core attack play w, then pair P.
    rules={a:(c,[u|v]),c:(a,[u|d,v|b]),d:(c,[u|v]),
           u:(a,[c|d,v|b]),v:(u,[a|c]),b:(u,[a|c])}
    assert set(rules)==set(bits(combine(F)^combine(pads)))
    for start,(w,P) in rules.items():
        pairs=P+pads
        assert w!=start and all(p.bit_count()==2 for p in pairs)
        assert combine(pairs).bit_count()==2*len(pairs)
        assert not (w|start)&combine(pairs)
        assert all(e&w or any(p&e==p for p in pairs) for e in F)
    def paired(F,free):
        if not F:
            return True
        e=min(F,key=lambda s:(s&free).bit_count())
        return any(paired(tuple(f for f in F if p&f!=p),free^p)
                   for x in bits(e&free) for y in bits(e&free) if x<y for p in [x|y])
    assert not paired(F,combine(F))
    print('14 real points; (1+, X+); six response rules, no static pairing',flush=True)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions must be enabled')
    witness()
    tests()
