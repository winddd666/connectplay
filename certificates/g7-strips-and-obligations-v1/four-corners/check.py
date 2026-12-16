"""Any one of WN,SE,NE,WS in each cross: density at most 271/280."""
from collections import defaultdict, Counter
from itertools import product
from pathlib import Path

if not __debug__:
    raise SystemExit('Assertions required')
OFFSET={'W':(-1,0),'N':(0,1),'E':(1,0),'S':(0,-1),'C':(0,0)}
H=('WN','SE','NE','WS')
CW=str.maketrans('WNES','NESW')
X,Y,U,V=(0,0),(1,3),(5,5),(6,8)
SHAPES=((X,Y,U,V),(X,Y,(4,2),(3,-1)))


def add(x,y):
    return x[0]+y[0],x[1]+y[1]


def neg(x):
    return -x[0],-x[1]


def rot(x):
    return x[1],-x[0]


def state_rot(a):
    return 4*(a//4)+next(i for i,h in enumerate(H) if set(h)==set(H[a%4].translate(CW)))


def split(window):
    out=defaultdict(set)
    for x,y in window:
        choices=[(t,(x-a,y-b)) for t,(a,b) in OFFSET.items()
                 if (x-a-2*(y-b))%5==0]
        assert len(choices)==1
        t,z=choices[0]
        out[z].add(t)
    return out


def line(origin,k):
    a,b=origin
    return {(a-1+i,b+i) for i in range(k,k+7)}


def force(h,points,leftover):
    """Use at most two moves, each threatening an actual local duty."""
    duties=[set(t) for t in ('WCE','SCN',h)]
    def recur(B,W):
        if points-B==leftover: return True
        if len(B)==2: return False
        for b in set(OFFSET)-B-W-leftover:
            raw=B|{b}
            for d in duties:
                rest=d-raw
                if not d&W and len(rest)==1 and not points&rest:
                    if recur(raw,W|rest): return True
        return False
    return recur(set(),set())


def fork(a,b,restrict=None):
    """Independently charge all stations to leave a fork on two windows."""
    masks=[split(a),split(b)]
    both=0
    for z in set(masks[0])|set(masks[1]):
        l,r=[q.get(z,set()) for q in masks]
        assert len(l)<=2 and len(r)<=2
        permitted=[s for s in H if set(s)!=l and set(s)!=r]
        if restrict and restrict[0]==z:
            permitted.remove(restrict[1])
        assert permitted
        if len(l)==len(r)==2: both+=1
        for h in permitted:
            # Leave exactly one vacancy per two-point contact, none on
            # singles. Two full contacts on the same station must share it.
            choices=[set()]+[{v} for v in l|r]
            assert any(len(l&t)==len(l)//2 and len(r&t)==len(r)//2 and
                       force(h,l|r,t) for t in choices), (z,l,r,h)
    assert both==1
    # The other two residual points lie in different physical stations.
    assert all(sum(len(v)==2 for v in q.values())==2 for q in masks)


def physical():
    L,R,J=[line(X,k) for k in (-2,-1,1)]
    types=set()
    for w in (L,R,J):
        assert len(w)==7
        t=next(iter(next(iter(split({min(w)}).values()))))
        types.add(t)
    assert types=={'E','C','N'}
    def full(w):
        return {z:m for z,m in split(w).items() if len(m)==2}
    assert full(L)==full(R)=={X:set('WN'),Y:set('SE')}
    assert full(J)=={Y:set('SE'),U:set('WN')}
    assert split(J)[X]=={'N'} and split(J)[V]=={'S'}
    assert full(line(U,-1))=={U:set('WN'),V:set('SE')}
    # For an exposed window, neither full contact is a local hard pair.
    # Each of its two incident stations has 6 possible such windows.
    around=[]
    for w in (L,R,J):
        for z in full(w):
            around.append({add(p,neg(z)) for p in w})
    assert len(around)==6
    for a,b in product(around,repeat=2):
        fork(a,{rot(t) for t in b})
    # Gaps versus adjacent critical windows of the same slope.
    fork(J,L,(X,'WS'))
    fork(J,line(U,-1),(V,'NE'))
    print('PASS 36 cross-orientation forks + 2 same-orientation forks')


def cost(q):
    x,y,u,v=[H[t%4] for t in q]
    # active = plus as opposed to minus; upper half codes select
    # the same slope as the hard pair, lower half the other slope.
    a,b,c,d=[(t%4>=2) != (t>=4) for t in q]
    t=(x!='WN' and y!='SE')
    t1=(u!='WN' and v!='SE')
    j=(y!='SE' and u!='WN')
    m=2*int(t and not (a and b))
    if j and (not(b and c) or (t and a and b and x!='WS')
              or (t1 and c and d and v!='NE')):
        m+=1
    return m


def canonical(d,p,q):
    orbit=[]
    for _ in range(4):
        orbit.extend(((d,p,q),(neg(d),q,p)))
        d,p,q=rot(d),state_rot(p),state_rot(q)
    return min(orbit)


def integer_bound():
    tables=[[],[]]
    sites=Counter()
    pairs=Counter()
    for row in Path(__file__).with_name('dual.txt').read_text().splitlines():
        k,i,*tail=map(int,row.split())
        assert 0<=k<2 and 0<=i<4
        if len(tail)==8:
            for a,value in enumerate(tail):
                sites[a//4]+=value
            tables[k].append((i,None,tail))
        else:
            j,*data=tail
            assert 0<=j<4 and i!=j and len(data)==64
            d=add(SHAPES[k][j],neg(SHAPES[k][i]))
            for a,b in product(range(8),repeat=2):
                pairs[canonical(d,a,b)]+=data[8*a+b]
            tables[k].append((i,j,data))
    assert not any(sites.values()) and not any(pairs.values())
    for k in (0,1):
        for q in product(range(8),repeat=4):
            charge=sum(t[q[i] if j is None else 8*q[i]+q[j]] for i,j,t in tables[k])
            assert charge <= (2352*cost(q)-756 if k==0 else 0)
    assert 2*756*14==9*2352 and 271*32<31*280
    print('PASS 8192 integer tests, all translated/rotated charges cancel')
    print('misses per station >= 9/14; coverage <= 271/280 < 31/32')


if __name__=='__main__':
    physical()
    integer_bound()
