"""One fourth-ring endpoint per packet is sufficient at vertical spacing eight."""
from collections import Counter, defaultdict
from itertools import product,combinations
from functools import lru_cache

D=((1,0),(0,1),(1,1),(1,-1))
rays=((-1,0),(-1,1),(-1,-1),(0,1),(0,-1),(1,1),(1,-1))
O=(0,0);E=(1,0)

@lru_cache(None)
def through(x,y):
    return frozenset((j,x-n*a,y-n*b) for j,(a,b) in enumerate(D) for n in range(7))

def bitidx(q):
    while q:
        b=q&-q
        yield b.bit_length()-1
        q-=b

def catalogue():
    # Exactly one of the first three rays uses offset 4, no other ray does.
    ordinary=list(combinations((1,2,3),2))
    extended=[(u,4) for u in (1,2,3)]
    for i in range(3):
        choices=[extended if i==j else ordinary for j in range(7)]
        for recipe in product(*choices):
            pairs=[((a*x,a*y),(b*x,b*y)) for (x,y),(a,b) in zip(rays,recipe)]
            sites={p for pair in pairs for p in pair}
            assert len(sites|{O,E})==16
            g=set(through(*E))
            for a,b in pairs:g.update(through(*a)&through(*b))
            if not through(*O)<=g:continue
            load=Counter(t for p in sites for t in through(*p) if t not in g)
            if max(load.values())<=2:yield recipe,sites|{O,E},load

def relations(C):
    # Compactly form every invalid upper/lower pair. Index 4 is for
    # actual site overlaps. In directions 0..3 cross a load >=1 with >=2.
    low=[defaultdict(int) for _ in range(5)]
    high=[defaultdict(int) for _ in range(5)]
    for i,(r,S,N) in enumerate(C):
        for p in S:
            low[4][p]|=1<<i;high[4][p]|=1<<i
        for (j,x,y),k in N.items():
            low[j][x,y]|=1<<i
            if k==2:high[j][x,y]|=1<<i
    n=len(C)
    bad=defaultdict(lambda:[0]*n)
    for f,h in zip(low,high):
        for (x,y),q in f.items():
            for (u,v),z in h.items():
                # Relative start t_upper = displacement + t_lower.
                if abs(y-v)<8:continue
                if y<v:d=(x-u,y-v);a=q;b=z
                else:d=(u-x,v-y);a=z;b=q
                row=bad[d]
                for i in bitidx(a):row[i]|=b
    full=(1<<n)-1
    return {d:tuple(full^m for m in t) for d,t in bad.items()}

def image(state,row):
    h=0
    for k in bitidx(state):h |= row[k]
    return h

def closure(R,n):
    Q={(1<<n)-1}
    while True:
        nxt={image(s,r) for s in Q for r in R.values()}
        assert 0 not in nxt
        small=[]
        for h in sorted(nxt|Q,key=int.bit_count):
            if not any(not (s&~h) for s in small):small.append(h)
        if set(small)==Q:break
        Q=set(small)
    # Check the invariant directly without reference to how Q was found.
    for s in Q:
        assert s and s>>n==0
        for r in R.values():
            h=image(s,r)
            assert any(t&~h==0 for t in Q)
    return Q

def replay():
    C=list(catalogue())
    R=relations(C)
    Q=closure(R,len(C))
    assert (len(C),len(R),len(Q))==(190,57,36)
    assert min(m.bit_count() for m in Q)==52
    print('PASS: catalogue',len(C),'non-complete displacements',len(R),'closed states',len(Q))
    print('ports',Counter(next(v for v in S if v[0]==-4)for _,S,n in C))
    print('state sizes',sorted(s.bit_count()for s in Q))
    print('displacements',Counter(y for x,y in R))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    replay()
