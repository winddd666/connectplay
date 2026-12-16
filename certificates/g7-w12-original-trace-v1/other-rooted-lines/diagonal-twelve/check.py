"""Two reflected twelve-cell switches. Standard library, no search files."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path

# The zero-based old layout, copied from diagonal-plus/w12_alt.json.
OLD = (
    ((0,1),(1,2)),
    ((4,-4),(5,-3)),
    ((4,4),(5,5),(5,4),(6,4),(4,5),(4,6),(3,5),(5,3)),
    ((1,1),(2,0),(2,1),(3,1),(1,0),(1,-1),(0,0),(2,2)),
    ((2,7),(3,6),(3,7),(4,7),(2,6),(2,5),(1,6),(3,8)),
    ((0,11),(1,10)),
    ((2,-2),(3,-3)),
    ((1,7),(2,8)),
    ((1,8),(2,9)),
    ((3,-2),(4,-1),(4,-2),(5,-2),(3,-1),(3,0),(2,-1),(4,-3)),
    ((0,4),(1,5),(1,4),(2,4),(0,5),(0,6),(-1,5),(1,3)),
    ((3,2),(4,3),(4,2),(5,2),(3,3),(3,4),(2,3),(4,1)),
)
D=((1,0),(0,1),(1,1),(1,-1))
RING=(3,13,42,49,82,134,193)
GROUPS=(((1,1),(4,0),(6,1)),((3,1),(5,0),(8,0)))+tuple(
    ((j,0),) for j in (0,2,7,9,10,11))
SWITCH=((3,12,53,168,196,328,1560,2562,3073),
        (3,13,42,134,338,1600,2097,2816,3072))
GAPS={(0,3,-3),(0,3,3),(0,4,3),(1,1,4),(1,1,9),(1,1,10),(2,2,0),(2,3,6)}


def bits(x):
    while x:
        y=x&-x
        yield y
        x-=y


@lru_cache(None)
def matching(f):
    """An exact disjoint pairing hitting every target, or None."""
    if not f:
        return ()
    t=min(f,key=int.bit_count)
    for i,j in combinations(bits(t),2):
        p=i|j
        left=tuple(sorted({q&~p for q in f if q&p!=p}))
        tail=matching(left)
        if tail is not None:
            return (p,)+tail
    return None


def local(n,f):
    """Minimax time to an available static pairing, then replay one policy."""
    all_bits=(1<<n)-1
    assert all(0<e<=all_bits for e in f)
    inf=n+1
    def residual(b,w):
        return tuple(sorted({t&~b for t in f if not t&w}))

    def after(b,w,x):
        nb=b|x
        return [(value(nb,w|y),y) for y in bits(all_bits&~(nb|w))]

    @lru_cache(None)
    def value(b,w):
        r=residual(b,w)
        if any(t.bit_count()<2 for t in r):
            return inf
        if matching(r) is not None:
            return 0
        cost=0
        for x in bits(all_bits&~(b|w)):
            v=min(after(b,w,x))[0]
            if v==inf:
                return inf
            cost=max(cost,1+v)
        return cost

    switches=Counter()
    def replay(b,w,pairs=None):
        if pairs is None and not value(b,w):
            pairs=matching(residual(b,w))
            assert pairs is not None
        empty=all_bits&~(b|w)
        if not empty:
            return 1
        histories=0
        for x in bits(empty):
            nb=b|x
            assert not any(t&nb==t for t in f)
            more=None
            if pairs is None:
                v,y=min(after(b,w,x))
                assert v<value(b,w)
            else:
                live=[p for p in pairs if p&empty==p]
                y=next((p^x for p in live if p&x),None)
                if y is None:
                    # An unused Black site has another unused mate by parity.
                    y=next(bits(empty&~(sum(live)|x)))
                more=tuple(p for p in live if not p&(x|y))
            if not b:
                switches[x.bit_length()-1]=y.bit_length()-1
            assert x!=y and y&empty==y
            histories+=replay(nb,w|y,more)
        return histories

    d=value(0,0)
    assert d<inf
    paths=replay(0,0)
    assert paths=={2:2,8:384,12:46080}[n]
    menu={}
    for i in range(n):
        row=after(0,0,1<<i)
        menu[i]={y.bit_length()-1 for v,y in row if v<inf}
    print(n,'depth',d,'paths',paths,'chosen first replies',
          [switches[i] for i in range(n)])
    return d,menu


def build():
    coordinates=[];off=[];on=[];used=[]
    for j,g in enumerate(GROUPS):
        pts=[];orig=[]
        for i,k in g:
            used.append(i)
            orig.extend(e<<len(pts) for e in ((3,) if len(OLD[i])==2 else RING))
            pts.extend((x+k,y+11*k) for x,y in OLD[i])
        coordinates.append(tuple(pts))
        off.append(tuple(orig))
        on.append(SWITCH[j] if j<2 else tuple(orig))
    assert sorted(used)==list(range(12))
    reflect=lambda p:(9-p[1],14-p[0])
    perm=[coordinates[1].index(reflect(p)) for p in coordinates[0]]
    for f in (off,on):
        assert {sum(1<<perm[i] for i in range(12) if e>>i&1)
                for e in f[0]}==set(f[1])
    return tuple(coordinates),tuple(off),tuple(on)


def locate(pts):
    # The canonical orbit key of a cell, never a move in a quotient game.
    def key(p):
        x,y=p
        k,r=divmod(x+y,12)
        h,t=divmod(x-k,5)
        return (r,t),h,k
    index={}
    for i,P in enumerate(pts):
        for j,p in enumerate(P):
            a,h,k=key(p)
            assert a not in index
            index[a]=(i,j,h,k)
    assert len(index)==60

    def inverse(p):
        a,b,c=key(p)
        i,j,h,k=index[a]
        v,w=b-h,c-k
        x,y=pts[i][j]
        assert (x+5*v+w,y-5*v+11*w)==p
        return (i,v,w),1<<j
    return inverse


def scan():
    pts,off,on=build()
    inv=locate(pts)
    old=set();new=set();inner=set();added=defaultdict(set)
    for d,(dx,dy) in enumerate(D):
        for r in range(12):
            for t in range(5):
                l=(d,t,r-t)
                if r+6*(dx+dy)<12:
                    inner.add(l)
                touch=defaultdict(int)
                for j in range(7):
                    key,u=inv((t+j*dx,r-t+j*dy))
                    assert not (touch[key]&u)
                    touch[key]|=u

                def witnesses(f):
                    return {key for key,m in touch.items()
                            if any(m&e==e for e in f[key[0]])}
                before,after=witnesses(off),witnesses(on)
                if before:
                    assert before&after     # same physical group in both modes
                    old.add(l)
                if after:
                    new.add(l)
                    if not before:
                        assert len(after)==1
                        grp=next(iter(after))
                        assert grp in ((0,0,0),(1,0,0))
                        added[grp[0]].add(l)
                else:
                    assert l in GAPS
    assert len(old)==224 and old<=new and len(new)==232
    assert len(inner)==120 and inner-old==inner-new=={(0,3,-3),(1,1,4)}
    assert added=={0:{(0,t,8) for t in range(4)},1:{(1,1,t) for t in range(5,9)}}
    hist=lambda f:tuple(sum(t[0]==d for t in f) for d in range(4))
    assert hist(new)==(57,57,58,60)
    print('old',hist(old),'new',hist(new),'inner',hist(inner&new),'gaps',sorted(GAPS))
    return pts


def run():
    sibling=Path(__file__).resolve().parent.parent/'diagonal-plus'/'w12_alt.json'
    if sibling.is_file():
        t=json.loads(sibling.read_text())
        assert t==dict(width=12,translations=[[5,-5],[1,11]],pieces=json.loads(json.dumps(OLD)))
    pts=scan()
    assert local(2,(3,))[0]==0
    assert local(8,RING)[0]==1
    for i,x in ((0,9),(1,6)):
        d,menu=local(12,SWITCH[i])
        assert d==4 and menu[x]==({0,1,11} if i==0 else {9,10,11})
        band=lambda j:sum(pts[i][j])//12
        assert band(x)==i and {band(y) for y in menu[x]}=={1-i}
        print('B',pts[i][x],'must answer in',sorted(pts[i][y] for y in menu[x]))


if __name__=='__main__':
    if not __debug__: raise SystemExit("enable assertions")
    run()
