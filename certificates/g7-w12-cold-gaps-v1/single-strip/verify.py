"""Independent, search-free strategy checker: python3 verify.py (no -O)."""
import json, gzip
from pathlib import Path
from collections import Counter,defaultdict
if not __debug__:raise SystemExit("must enable assertions")
def reduce_family(f):
    # Independent set arithmetic; reserve disjoint private pairs.
    f=set(f)
    while f:
        f={p for p in f if not any(o<p for o in f)}
        assert min(map(len,f))>=2
        counts=Counter(i for p in f for i in p)
        gone=set();hold=set()
        for p in sorted(f,key=lambda q:(len(q),sum(2**i for i in q))):
            private={z for z in p if counts[z]==1}
            if len(private)>=2:
                gone.add(p) # take any two private cells, other edges unaffected
            elif len(p)==2 and private and not hold&p:
                gone.add(p);hold.update(p)
        if not gone:return frozenset(f)
        f={q-hold for q in f-gone}
    return frozenset()
def unpack(name):
    modules,dag=json.loads(gzip.decompress(Path(__file__).with_name(name+'.json.gz').read_bytes()))
    verified={}
    def check(f,j):
        if not f:assert j==-1;return
        assert type(j)==int and 0<=j<len(dag)
        if j in verified:assert f==verified[j];return
        verified[j]=f
        active=set.union(set(),*f)
        todo=set(active)
        for b,w,k in dag[j]:
            assert b in todo and w in active-{b} and -1<=k<j
            todo.remove(b)
            assert all(p-{b} for p in f)
            check(reduce_family(p-{b} for p in f if w not in p),k)
        assert not todo
    states={}
    for key,(n,b,w,h,j) in modules.items():
        assert type(n)==int and n>0
        v=set(range(12*n))
        b,w=set(b),set(w)
        assert b<=v and w<=v-b
        h=frozenset(map(frozenset,h))
        assert all(p<=v-b-w for p in h)
        check(reduce_family(h),j)
        states[key]=(n,b,w,h)
    assert len(verified)==len(dag)
    print(name,'reachable nonempty nodes',len(dag),'Black choices',sum(map(len,dag)))
    return states
def lines(t0):
    # 19 W12_TRUE physical targets with minimum t=t0.
    for dx,dy,starts in ((1,0,(0,1,2,3,4,8)),(-1,-1,(0,1,2,3,4,8)),(0,-1,(0,1,4,5)),(1,-1,(0,1,2))):
        dr=dx-2*dy
        for r0 in starts:
            size=7 if dr==1 and 1<=r0<=4 else 4
            base=min(dy*j+(r0+dr*j)//2 for j in range(size))
            y=t0-base;x=r0+2*y
            pts=[]
            for j in range(size):
                u,v=x+dx*j,y+dy*j
                r=u-2*v
                assert 0<=r<12
                pts.append((r,v+r//2))
            assert min(t for r,t in pts)==t0 and max(t for r,t in pts)<=t0+3
            yield pts
def replay(states,loc,starts):
    stats=Counter()
    for t0 in starts:
        for f in lines(t0):
            pieces=defaultdict(set)
            for r,t in f:
                name,t1=loc(t)
                n=states[name][0]
                assert t1<=t<t1+n
                pieces[name,t1].add(12*(t-t1)+r)
            hits=[]
            for (name,t1),p in pieces.items():
                _,b,w,h=states[name]
                if w&p or any(e<=p for e in h):hits.append(name)
            assert hits,(f,pieces)
            stats[len(f),len(pieces)]+=1
    assert sum(stats.values())==19*len(starts)
    print('physical instances',sum(stats.values()),'by (goal length, blocks)',dict(sorted(stats.items())))
def interface():
    s=unpack('gap2')
    assert set(s)=={'L','C','R'}
    assert s['C'][:3]==(2,set(),set())
    assert Counter(map(len,s['C'][3]))=={3:7,4:12}
    for k in ('L','R'):
        n,b,w,h=s[k];assert n==3 and len(b)==len(w)==6
    # added five-cell duty in R; reconstruct the actual seven-cell goal
    assert frozenset([6,7,20,21,34]) in s['R'][3]
    assert [(4,1),(5,1),(6,2),(7,2),(8,3),(9,3),(10,4)] in list(lines(1))
    def loc(t):
        if t<0:return 'L',3*(t//3)
        if t<2:return 'C',0
        return 'R',2+3*((t-2)//3)
    # t0<=-4 sees only L. Use representatives -6,-5,-4.
    # t0>=2 sees only R. Use representatives 2,3,4.
    replay(s,loc,range(-6,5))
def periodic(a,c,k):
    s=unpack(f"periodic{a}-{c}-{k}")
    assert set(s)=={'S','C'} and s['C'][:3]==(c,set(),set())
    n,b,w,h=s['S'];assert n==a and len(b)==len(w)==k
    def loc(t):
        j=t%(a+c)
        if j<a:return 'S',t-j
        return 'C',t-j+a
    replay(s,loc,range(a+c))
if __name__=='__main__':
    interface()
    periodic(2,2,6)
