"""Whole-plane cross packing and the five-promise dimer obstruction."""
from itertools import product
from collections import Counter,defaultdict
from functools import lru_cache
if not __debug__:
    raise SystemExit("Assertions required")

P = 1+1j
M = 1-1j
BOUND = {x+y*1j for x,y in product(range(-4,6),repeat=2)}
# Common promised pair (0,0) and (1,1). Centers (1,0),(0,1).
DUTIES = [{0,P},{0,1,2},{1-1j,1,P},{-1+1j,1j,P},{0,1j,2j}]
SHAPE = set.union(*DUTIES)
assert len(SHAPE)==8


def tilings():
    offsets = [SHAPE,{1j*p for p in SHAPE}]
    tiles = {(p-z,t) for p in BOUND for t in (0,1) for z in offsets[t]}
    cells = {k:{k[0]+z for z in offsets[k[1]]} for k in tiles}
    at = defaultdict(set)
    for k,s in cells.items():
        for p in s:
            at[p].add(k)
    forbidden = {k:set.union(*(at[p] for p in s)) for k,s in cells.items()}

    def solve(left,usable,chosen):
        if not left:
            yield chosen
            return
        p = min(left,key=lambda z:(len(at[z]&usable),abs(z),z.real,z.imag))
        for k in at[p]&usable:
            yield from solve(left-cells[k],usable-forbidden[k],chosen|{k})

    yield from solve(BOUND-SHAPE,tiles-forbidden[0,0],{(0,0)})


def charges(b,w):
    yield b,w
    for g in DUTIES:
        if g&w or len(g-b)!=2:
            continue
        a,c = g-b
        yield from charges(b|{a},w|{c})
        yield from charges(b|{c},w|{a})


ALL = set(charges(frozenset(),frozenset()))


def seven(p,d,k):
    assert 0<=k<=6
    return frozenset(p+(j-k)*d for j in range(7))


# Search double-window forks with dynamic programming per dimer.
@lru_cache(None)
def local(q,x,y):
    # q required vacant (common point), x/y arms; all untouched by White.
    opts = {}
    for b,w in ALL:
        if q & b or (q|x|y)&w:
            continue
        r = len(x-b),len(y-b)
        if max(r)<=1:
            opts[r] = min(opts.get(r,99),len(b))
    return list(opts.items())


def arm(p,d,k):
    return seven(p,d,k)-{p}


def fork(G,p,u,v):
    X,Y = arm(p,P,u),arm(p,M,v)
    seen = set()
    costs = {(0,0):0}
    for z in X|Y|{p}:
        if z not in G:
            tab = [((int(z in X),int(z in Y)),0)]
        else:
            o,t = G[z]
            if (o,t) in seen:continue
            seen.add((o,t))
            def proj(T):
                return frozenset(r for r in SHAPE if o+(1j**t)*r in T)
            tab = local(proj({p}),proj(X),proj(Y))
        zz = {}
        for (i,j),n in costs.items():
            for (k,h),m in tab:
                r = i+k,j+h
                if max(r)<=1:
                    zz[r] = min(zz.get(r,99),n+m)
        if not zz:return 99
        costs=zz
    return min(costs.values())+2


def cover(L):
    return {o+(1j**t)*x:(o,t)for o,t in L for x in SHAPE}

PAIRS = [(3j,4,3),(2-1j,2,3),(3,3,3),(1-2j,3,3),
         (2-1j,3,2),(2-1j,3,3),(-2+1j,2,3),(-1+1j,3,2),(-3,1,1)]


def triple(G,s,d,p,r,h,q,a,u,v):
    H=seven(s,d,0)
    U=seven(p,d.conjugate(),u)
    V=seven(r,d.conjugate(),v)
    free={p,r,h,q,a}
    assert len(free)==5 and H&free=={p,r,h} and U&free=={p,q} and V&free=={r,a}
    T=H|U|V
    if (T-free)-G.keys():return 99
    total=3
    for o,t in {G[x]for x in T if x in G}:
        need={x for x in SHAPE if o+1j**t*x in T-free}
        vacant={x for x in SHAPE if o+1j**t*x in free}
        total+=min((len(b)for b,w in ALL if need<=b and not (b|w)&vacant),default=99)
    return total

TRIPLES=[(-2-4j,P,2,-2j,3+1j,2j,2-4j,4,2),
         (-3+2j,M,2-3j,-2+1j,-1j,4-1j,3j,2,2)]


def check():
    counts=Counter()
    for L in tilings():
        G=cover(L)
        assert len(G)==8*len(L) and BOUND<=G.keys()
        m=min(fork(G,*row) for row in PAIRS)
        if m<=19:
            counts["two",m]+=1
            continue
        m=min(triple(G,*row) for row in TRIPLES)
        assert m<=27
        counts["three",m]+=1
    print(len(ALL),"local charge states;",sum(counts.values()),"anchored fillings")
    print(sorted(counts.items()))
    assert sum(counts.values())==5505 and sum(n for (tag,k),n in counts.items() if tag=="three")==81


if __name__=="__main__":
    check()

