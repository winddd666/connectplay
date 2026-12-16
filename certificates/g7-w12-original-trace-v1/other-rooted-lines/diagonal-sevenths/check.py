"""Closed replay on actual windows; standard library only."""
from functools import lru_cache
from collections import Counter,defaultdict
from itertools import product
D=((1,0),(0,1),(1,1),(1,-1))
P=((0,0),(1,1),(1,0),(2,0),(0,1),(0,2),(-1,1),(1,-1))
G=tuple(frozenset(x)for x in ((0,1),(0,2,3),(0,4,5),(0,6,7),(1,4,6),(1,2,7),(1,3,5)))
ALL=frozenset(range(8))
def check(p):
    if not p:raise ValueError("witness did not pass")
def lens(M):
    return tuple(e for i,e in enumerate(G)if M>>i&1)
@lru_cache(None)
def black(F):
    """Direct positive minimax. Every relevant White position and an outside pass."""
    if not F:return False
    if any(len(e)<=1 for e in F):return True
    scores=Counter()
    for e in F:
        for v in e:scores[v]+=128>>len(e)
    order=[u for u,n in scores.most_common()]
    for b in order:
        R=[e-{b}for e in F]
        if all(black(frozenset(e for e in R if y not in e))
               for y in order+[None] if y!=b):return True
    return False
@lru_cache(None)
def pay(T,M,B=frozenset(),W=frozenset()):
    """Can Black win the retained duties or fill T with no external White move?"""
    E=lens(M)
    if black(frozenset(e-B for e in E if not e&W)):return True
    if W&T:return False
    if T<=B:return True
    free=ALL-B-W
    for b in free:
        Z=B|{b}
        # If White plays elsewhere, Black must already have a win on the duties alone.
        if not black(frozenset(e-Z for e in E if not e&W)):continue
        if all(pay(T,M,Z,W|{y})for y in free-{b}):return True
    return False
def owner(x,y):
    j,=[j for j,(u,v) in enumerate(P)if (x-u-2*(y-v))%8==0]
    u,v=P[j];return (x-u,y-v),j
def points(d,x,y):
    check(d in range(4))
    u,v=D[d]
    return frozenset((x+i*u,y+i*v)for i in range(7))
def gaps(q):
    d,x,y=q
    return d==2 and (x-2*y)%8 in (6,7)
def pieces(row):
    out=defaultdict(set)
    for q in row:
        for x,y in points(*q):
            o,i=owner(x,y)
            out[o].add(i)
    return {o:frozenset(v)for o,v in out.items()}

# Lattice (i,j) -> (2i, i+4j). A=lower; B=upper; D=both.
def O(i,j):return 2*i,i+4*j
def ij(o):
    x,y=o
    i=x//2;j=(y-i)//4
    check(O(i,j)==o)
    return i,j
PACKETS=(
    ('00 01 11', [(2, -1, 1), (2, -2, 0)], [(4, 6)]),
    ('00 10 11', [(2, -1, 0), (2, -2, -1)], [(-1, 0)]),
    ('00 02 11 12 21 32 40 42', [(2, 3, 6), (3, 3, 10), (2, 0, 1), (2, 2, 3), (0, 1, 8)], [(5, 8), (6, 7), (2, 3), (7, 8)]),
    ('00 02 10 21 30 31 40 42', [(2, 0, 1), (3, 0, 9), (2, 3, 6), (2, 1, 4), (0, 2, 5)], [(4, 5), (2, 5), (3, 6), (7, 10)]),
    ('00 12 20 21 32 40 41 50', [(2, 1, 1), (0, 4, 7), (3, 3, 10), (1, 7, 5)], [(7, 7), (6, 7), (7, 6)]),
    ('02 11 12 20 31 32 40 52', [(2, 4, 7), (0, 1, 7), (3, 2, 10), (1, 4, 3)], [(4, 7), (4, 8), (5, 7)]),
    ('01 03 10 12 20 22 31 32 41 43 51 53 60', [(3, 0, 12), (2, 1, 5), (2, 3, 7), (3, 7, 13), (2, 2, 2), (2, 5, 11)], [(6, 6), (4, 8), (3, 7), (7, 13), (8, 12)]),
    ('03 10 12 20 22 31 32 41 43 51 53 60 62', [(3, 7, 13), (2, 6, 8), (2, 4, 6), (3, 0, 12), (2, 5, 11), (2, 2, 2)], [(6, 6), (5, 7), (7, 13), (9, 11), (10, 12)]),
    ('01 11 20 31 41 50 51', [(0, 1, 4), (2, 7, 4), (2, 4, 3), (2, 6, 3)], [(5, 4), (7, 4), (8, 5)]),
    ('00 01 10 20 31 40 50', [(0, 4, 6), (2, -2, 0), (2, 1, 1), (2, -1, 1)], [(6, 6), (4, 6), (3, 5)]),
    ('01 10 21 30 31 40 42 51 71 72', [(2, 11, 10), (0, 9, 11), (2, 5, 5), (2, 2, 2), (0, 1, 3), (2, 2, 0), (2, 3, 1)], [(12, 11), (11, 11), (8, 8), (3, 3), (5, 3), (4, 2)]),
    ('00 01 10 21 30 31', [(2, 0, 1), (0, 0, 5), (2, 0, 3), (2, 1, 4)], [(4, 5), (2, 5), (3, 6)]),
    ('00 10 21 30 31 40 51 60', [(2, 5, 3), (0, 6, 8), (2, 5, 5), (2, 4, 4), (2, 1, -1)], [(5, 3), (10, 8), (8, 8), (9, 9)]),
    ('01 10 21 30 31 40 51 61', [(2, 2, 2), (0, 1, 3), (2, 2, 0), (2, 3, 1), (2, 6, 6)], [(8, 8), (3, 3), (5, 3), (4, 2)]),
    ('00 20 21 23 30 32 40 51', [(2, 5, 3), (3, 4, 14), (2, 3, 3), (2, 1, 1)], [(7, 7), (9, 9), (10, 8)]),
    ('02 13 21 23 30 32 33 53', [(2, 0, 9), (3, 1, 10), (2, 2, 9), (2, 4, 11)], [(1, 10), (2, 9), (4, 11)]),
    ('02 11 13 21 23 30 32 33 42 51 52', [(2, 4, 5), (2, 7, 8), (0, 1, 8), (3, 1, 10), (2, 0, 9), (2, 4, 7)], [(1, 10), (3, 8), (5, 8), (7, 8), (8, 9)]),
    ('01 02 11 20 21 23 30 32 40 42 51', [(2, 1, 7), (2, -2, 4), (0, 4, 10), (3, 4, 14), (2, 5, 3), (2, 1, 5)], [(6, 10), (10, 8), (8, 10), (4, 10), (3, 9)]),
)
from itertools import combinations

def decode(s):
    U=frozenset((int(i),int(j))for i,j in s.split())
    check(len(U)==len(s.split()) and min(i for i,j in U)==min(j for i,j in U)==0)
    return U

def fork(E,seq):
    last=[]
    for k,b in enumerate(seq):
        check(any(b in e for e in E) and all(len(e)>=2 for e in E))
        F=[e-{b} for e in E]
        hits=sorted({next(iter(e))for e in F if len(e)==1})
        if k+1==len(seq):
            check(len(hits)>=2)
        else:
            check(len(hits)==1)
            E=[e for e in F if hits[0] not in e]
        last.append(hits)
    check(seq)
    return last

def geometry():
    check(len({(x-2*y)%8 for x,y in P})==8)
    checked=set();shapes=set();uses=defaultdict(list)
    for n,(s,R,seq)in enumerate(PACKETS):
        U=decode(s)
        check(U not in shapes and len(set(R))==len(R))
        shapes.add(U)
        V=pieces(R)
        charged=set()
        for w in U:
            o=O(*w);check(o in V)
            t=V[o]
            check(pay(t,126))
            checked.add(t)
            for j in t:
                x,y=P[j]
                charged.add((o[0]+x,o[1]+y))
        E=[points(*q)-charged for q in R]
        fork(E,seq)
        for d,x,y in R:
            r=(x-2*y)%8
            # Translate this occurrence to the true representative (d,r,0).
            Z=frozenset((a+r-x,b-y)for a,b in map(lambda p:O(*p),U))
            check(all(O(*ij(o))==o for o in Z))
            uses[d,r].append(Z)
    print('physical packets',len(shapes),'contacts',len(checked),
          'classes',sorted(uses),'occurrences',sum(map(len,uses.values())))
    return shapes,uses

# A gap occurrence has no common fixed anchor in general. If several
# support sets through this gap were still fully marked and had empty
# intersection, a *strictly earlier* translated two-line packet would fit.
def rank(x,y):
    r=(x-2*y)%8
    check(r in (6,7))
    return 2*x-y

def earlier(U,r):
    for s,R,_ in PACKETS[:2]:
        H={O(*p) for p in decode(s)}
        x,y=min(H)
        gap,=[q for q in R if gaps(q)]
        for a,b in U:
            dx=a-x;dy=b-y
            if all((i+dx,j+dy)in U for i,j in H):
                check(O(*ij((dx,dy)))==(dx,dy))
                if rank(gap[1]+dx,gap[2]+dy)>rank(r,0):
                    return True
    return False

def billing(uses):
    counts=Counter()
    for (d,r),L in uses.items():
        if not gaps((d,r,0)):
            check(set.intersection(*map(set,L)))
            continue
        # Enumerate minimal subfamilies with empty intersection. If the
        # current set does not shrink in a prefix, that entry cannot be
        # essential to an eventual inclusion-minimal empty intersection.
        def extend(I,S,j):
            if not S:
                if all(set.intersection(*(set(L[p])for p in I if p!=s))for s in I):
                    check(earlier(set.union(*(set(L[i])for i in I)),r))
                    counts[r,len(I)]+=1
                return
            for k in range(j,len(L)):
                T=S&L[k]
                if T!=S:extend(I+[k],T,k+1)
        extend([],set.union(*map(set,L)),0)
    check(counts=={(6,3):61,(6,4):186,(7,3):55,(7,4):122})
    print('minimal empty intersections by residue and size',sorted(counts.items()))

def abstract(shapes):
    for b,S in [(1,{0,1,3,5}),(3,{0,1,2,3})]:
        check(all(any((i+b*j+r)%7 not in S for i,j in U)
                  for U in shapes for r in range(7)))
    print('both density 4/7 examples avoid all the supports')

def transfer(shapes):
    # A pattern in six rows is a nonnegative integer with bit 6i+j at
    # column i and row j. List all possible pending nonempty suffixes.
    fresh={sum(1<<(6*i+j+r)for i,j in g)for g in shapes
           for r in range(6-max(j for i,j in g))}
    pending=set()
    for w in fresh:
        while w:
            pending.add(w)
            w>>=6
    order=sorted(pending,key=lambda w:(w.bit_count(),w))
    bit={w:1<<i for i,w in enumerate(order)}
    allow=[sum(bit[w]for w in order if not w&(63^m))for m in range(64)]
    closing=sum(bit[w]for w in order if w<=63)
    shift=[bit.get(w>>6,0)for w in order]
    supersets=[sum(bit[u]for u in order if u&w==w)for w in order]
    base=sum(bit[w]for w in fresh)

    @lru_cache(None)
    def advance(carried):
        # Only non-closing candidates get here. Shift by one column and
        # add every fresh pattern. Remove supersets of an earlier entry.
        y=base
        while carried:
            k=carried&-carried
            carried^=k
            y|=shift[k.bit_length()-1]
        out=0
        while y:
            k=y&-y
            out|=k
            y&=~supersets[k.bit_length()-1]
        return out

    root=advance(0)
    states=[root]
    index={root:0}
    rows=[]
    weights=[sum(w for j,w in enumerate((1,2,4,4,2,1))if m>>j&1)for m in range(64)]
    arcs=0
    for x in states:
        choices={}
        for m,a in enumerate(allow):
            u=x&a
            if u&closing:continue
            t=advance(u)
            if t not in index:
                index[t]=len(states)
                states.append(t)
            b=index[t]
            choices[b]=max(choices.get(b,-1),weights[m])
            arcs+=1
        rows.append(tuple((b,v-8)for b,v in choices.items()))
    advance.cache_clear()
    check((len(rows),arcs)==(44348,973754))
    phi=[0]*len(rows)
    for k in range(len(rows)):
        changed=False
        for a in reversed(range(len(rows))):
            best=max(c+phi[b]for b,c in rows[a])
            if best>phi[a]:
                phi[a]=best
                changed=True
        if not changed:break
    check(all(c+phi[b]<=phi[a]for a,v in enumerate(rows)for b,c in v))
    check(min(phi)==0 and max(phi)==phi[0]==6)
    print('compressed states',len(rows),'edges',arcs,
          'potential multiplicities',sorted(Counter(phi).items()))

if __name__=='__main__':
    shapes,uses=geometry()
    billing(uses)
    abstract(shapes)
    transfer(shapes)
