"""Self-contained checker: W12 lifted 36-cell, balanced three-seed module."""
from collections import Counter, defaultdict
from pathlib import Path
import gzip, json

if not __debug__:
    raise SystemExit("run without -O")
with gzip.open(Path(__file__).with_name("lifted.json.gz"),"rt") as f:
    E0,root,dag=json.load(f)

def bit(i):
    assert 0 <= i < 36
    return 1 << i

def bits(m):
    while m:
        yield m & -m
        m &= m - 1

W=bit(6)|bit(23)|bit(25)
B=bit(5)|bit(22)|bit(24)
assert len(E0)==23 and all(0<e<1<<36 and not e&(B|W) for e in E0)
seen={}
stats=Counter()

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
replay(E0,root)
assert len(seen)==len(dag)
print('strategy:',len(seen),dict(stats))

# Basis (4,-4), (6,3), determinant 36. The cyclic residue is not
# the identity of a cell: a single trajectory may repeat a residue.
def cell(x,y):
    q,r=divmod(x-2*y,12)
    k=(x-4*q)//6
    i=r+12*((y-2*q)%3)
    assert i==(x+10*y)%36
    return (q,k),i

def point(i):
    r=i%12
    x=(r+2*(i//12))%6
    return x,(x-r)//2

for i in range(36):
    x,y=point(i)
    assert cell(x,y)==((0,0),i)
    assert cell(x+4,y-4)==((1,0),i)
    assert cell(x+6,y+3)==((0,1),i)

D=((1,0),(-1,-1),(0,-1),(1,-1))
def trajectory(d,x,y):
    dx,dy=D[d]
    G=defaultdict(int)
    for n in range(7):
        z,i=cell(x+dx*n,y+dy*n)
        assert not G[z]&bit(i)
        G[z]|=bit(i)
    return G

serv=Counter()
for d in range(4):
    for i in range(36):
        G=trajectory(d,*point(i))
        assert not all(not m&~W for m in G.values())
        pre=[z for z,m in G.items() if W&m]
        local=[z for z,m in G.items() if any(e&m==e for e in E0)]
        assert pre or local
        serv["prewhite" if pre else "dynamic"]+=1
        if all(G[z].bit_count()<4 for z in pre+local):
            serv["short_only"]+=1
assert serv["prewhite"]==66 and serv["dynamic"]==78
print("144 real trajectories:",dict(serv))

# Dual bound on ALL actual pairings, with all initial Black stones removed.
# Price 3 on every residue except the following, price 0 there.
price=[0 if i in {5,6,7,14,15,23,24,25,33,34} else 3 for i in range(36)]
w=[[0]*36 for _ in range(4)]
for d,starts in enumerate([
    [7,8,15,16,26,27,34,35], [4,10,12,13,30], [4,5,14,22,31,32],
    [0,2,3,4,8,10,18,20,21,22,26,28],
]):
    for i in starts:
        w[d][i]=3 if d!=3 else 2
assert (sum(map(sum,w)),sum(price))==(81,78)
for d,(dx,dy) in enumerate(D):
    step=dx+10*dy
    for i in range(36):
        if w[d][i]:
            assert not any(W&bit((i+j*step)%36) for j in range(7))
        for h in range(1,7):
            j=(i+step*h)%36
            if W&(bit(i)|bit(j)):
                continue
            # Every actual seven containing these two distinct points
            # starts 0..6-h steps before the first of the pair.
            assert sum(w[d][(i-s*step)%36] for s in range(7-h))<=price[i]+price[j]
print("real pair dual per 36 cells:",sum(map(sum,w)),">",sum(price))

# Strict finite version. Only complete trajectories in the square count.
n=252
charges=weights=nb=nw=0
for x in range(n):
    for y in range(n):
        i=(x+10*y)%36
        charges+=price[i]
        nb+=bool(B&bit(i))
        nw+=bool(W&bit(i))
        for d,(dx,dy) in enumerate(D):
            if 0<=x+6*dx<n and 0<=y+6*dy<n:
                weights+=w[d][i]
assert weights==137882>137592==charges and nb==nw==5292
print("252-square, full real windows:",weights,">",charges,"; B,W:",nb,nw)

# Smaller balanced restriction. Here the given Black cells count as occupied.
from itertools import combinations
with open(Path(__file__).with_name('board16.json')) as f:
    n,h,r,weighted,priced=json.load(f)
assert (n,h,r)==(16,16,18)
cells={(x,y) for x in range(n) for y in range(h)}
white={(x,y) for x,y in cells if W&bit((x+10*y+r)%36)}
black={(x,y) for x,y in cells if B&bit((x+10*y+r)%36)}
free=cells-black-white
assert len(black)==len(white)==22
assert len(free)==212
for x,y in cells:
    for dx,dy in D:
        line={(x+j*dx,y+j*dy) for j in range(7)}
        assert not line<=white and not line<=black
pr={(x,y):v for x,y,v in priced}
assert len(pr)==len(priced)==120 and set(pr)<=free
assert all(isinstance(z,int) and z>0 for z in pr.values())
charges=Counter()
seen_windows=set()
for d,x,y,v in weighted:
    assert 0<=d<4 and isinstance(v,int) and v>0
    dx,dy=D[d]
    e=frozenset((x+j*dx,y+j*dy) for j in range(7))
    assert len(e)==7 and e<=cells and not e&white and e not in seen_windows
    seen_windows.add(e)
    for a,b in combinations(sorted(e&free),2):
        charges[a,b]+=v
for a,b in combinations(sorted(free),2):
    assert charges[a,b]<=pr.get(a,0)+pr.get(b,0)
assert len(seen_windows)==158
assert sum(v for *_,v in weighted)==2590>2581==sum(pr.values())
print('16-square, 22+22 precolors, 158 full physical sevens: 2590 > 2581')
