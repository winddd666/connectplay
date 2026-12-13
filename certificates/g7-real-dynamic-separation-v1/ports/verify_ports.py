"""Self-contained checker: W12 lifted 36-cell, three-port conditional startup."""
from collections import Counter, defaultdict
from pathlib import Path
import gzip, json

if not __debug__:
    raise SystemExit("run without -O")
with gzip.open(Path(__file__).with_name("ports.json.gz"),"rt") as f:
    raw,proofs=json.load(f)

def bit(i):
    assert 0 <= i < 36
    return 1 << i

def bits(m):
    while m:
        yield m & -m
        m &= m - 1

from itertools import combinations, product, permutations

def shrink(edges):
    E=tuple(edges)
    while E:
        U=S=0
        for e in E:
            assert e.bit_count()>=2
            S |= U & e
            U |= e
        kept=[]; reserved=0
        for e in E:
            if (e&~S).bit_count()>=2:
                continue
            if e.bit_count()==2 and e&~S and not e&reserved:
                reserved |= e
            else:
                kept.append(e)
        if len(kept)==len(E):
            return E,U,S
        E=tuple(e&~reserved for e in kept)
    return (),0,0

def replay(edges,j):
    E,U,S=shrink(edges)
    if not E:
        assert j==-1
        return
    assert 0 <= j < len(dag)
    if j in seen:
        assert seen[j]==E
        return
    seen[j]=E
    todo=S; moves={}
    for b,w,k in dag[j]:
        x,y=bit(b),bit(w)
        assert x&todo and y&U and x!=y and -1<=k<j
        todo ^= x
        moves[x]=y
        stats['explicit']+=1
        replay((e&~x for e in E if not e&y),k)
    assert not todo
    # A Black move at a private point plays the sibling shared branch
    # with x and b interchanged. Check the residual implication directly.
    for b in bits(U&~S):
        e,=[h for h in E if b&h]
        x=next(bits(e&S))
        y=moves[x]
        w=x if y==b else y
        assert w&U and w!=b
        virtual=[(h&~(x|b)) | (x if h&b else 0) for h in E if not h&y]
        assert all(any(v&(h&~b)==v for v in virtual) for h in E if not h&w)
        stats['simulated']+=1

def minimal(E):
    return sorted(e for e in set(E) if not any(f!=e and (f&e)==f for f in E))

W=bit(21)|bit(26)
ports=(5,22,25)
assert len(raw)==len(set(raw))==27
assert all(0<e<1<<36 and not (e&W) and e.bit_count()>=3 for e in raw)
assert len(proofs)==3
for (i,j),(root,dag) in zip(combinations(ports,2),proofs):
    B=bit(i)|bit(j)
    E0=minimal([e&~B for e in raw])
    assert all(e.bit_count()>=2 for e in E0)
    seen={}
    stats=Counter()
    replay(E0,root)
    assert len(seen)==len(dag)
    print('Black',i,j,'targets',len(E0),'states',len(seen),dict(stats))
for a,b in permutations(ports,2):
    # The reserve labels are not available to either of the first two
    # Black moves. Both orders of every prefix have legal White replies.
    assert len({a,21,b,26})==4
    assert all(e&~bit(a) and e&~(bit(a)|bit(b)) for e in raw)

# Translation basis (2,-5) and (6,3) has determinant 36.
def cell(x,y):
    q,r=divmod(x-2*y,12)
    k=(x-2*q)//6
    i=r+12*((y-q)%3)
    assert (x+22*y)%36==(i%12+24*(i//12))%36
    return (q,k),i

def point(i):
    r=i%12
    x=(r+2*(i//12))%6
    return x,(x-r)//2

for i in range(36):
    x,y=point(i)
    assert cell(x,y)==((0,0),i)
    assert cell(x+2,y-5)==((1,0),i)
    assert cell(x+6,y+3)==((0,1),i)

def trajectory(d,x,y):
    dx,dy=((1,0),(-1,-1),(0,-1),(1,-1))[d]
    G=defaultdict(int)
    for n in range(7):
        z,i=cell(x+dx*n,y+dy*n)
        assert not G[z]&bit(i)
        G[z]|=bit(i)
    return G

def mirror(i):
    return 11-i%12+12*((-(i//12))%3)

def flip(m):
    return sum(bit(mirror(p.bit_length()-1)) for p in bits(m))

for i in range(36):
    x,y=point(i)
    assert cell(5-x,-3-y)==((0,0),mirror(i))
assert flip(W)==W and set(map(mirror,ports))=={6,22,25}
goals=(raw,list(map(flip,raw)))
def guards(o,m):
    return any((m&e)==e for e in goals[o])

serv=Counter()
counterexamples=[]
for d in range(4):
    for i in range(36):
        G=trajectory(d,*point(i))
        protected=sum((m&W).bit_count() for m in G.values())
        if protected:
            assert protected==1
            serv['reserved']+=1
            continue
        serv['dynamic']+=1
        groups=list(G)
        for os in product([0,1],repeat=len(G)):
            if any(guards(o,G[g]) for g,o in zip(groups,os)):
                continue
            bad=[(a,b) for a,(q,k) in enumerate(groups)
                 for b,(p,h) in enumerate(groups)
                 if q==p and h==k+1 and os[a]==0 and os[b]==1]
            assert bad, (d,i,groups,os)
            counterexamples.append((d,i,groups,os))
assert serv=={'reserved':56,'dynamic':88}
print("144 real trajectories:",dict(serv))
print("forbidden mode switches:",counterexamples)
