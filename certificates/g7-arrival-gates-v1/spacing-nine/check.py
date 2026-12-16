"""Exhaustive local packet proof. Plain CPython, no external tables."""
from itertools import combinations, product
from functools import lru_cache
from collections import defaultdict, Counter

def bits(n):
    while n:
        b = n & -n
        yield b.bit_length()-1
        n -= b

O=(0,0)
D=((1,0),(0,1),(1,1),(1,-1))
def norm(x): return max(map(abs,x))
def sub(x,y): return x[0]-y[0],x[1]-y[1]
def starts(v):
    x,y=v
    return {(j,x-n*a,y-n*b) for j,(a,b) in enumerate(D) for n in range(7)}

disk=list(product(range(-3,4),repeat=2))
idx={p:i for i,p in enumerate(disk)}
axes=starts(O)
windows=sorted(set.union(*map(starts,disk)))
pos={h:t for t,h in enumerate(windows)}
at=[sum(1<<pos[t] for t in starts(v)) for v in disk]
cells=[sum(1<<i for i,m in enumerate(at) if (m>>t)&1) for t in range(len(windows))]
hot=at[idx[O]]
inside=sum(1<<t for t,(j,x,y) in enumerate(windows) if x>=-5 and x+6*D[j][0]<=5)
extras=[(1<<a|1<<b,at[a]&at[b],at[a]^at[b],(a,b))
        for a,b in combinations(range(49),2) if at[a]&at[b]]

sym=list(product((0,1),(1,-1),(1,-1)))
def image(v,s):
    k,a,b=s
    return a*v[k],b*v[1-k]
def turn(p,s):
    w,m=p
    return image(w,s),tuple(sorted(tuple(sorted((image(a,s),image(b,s)))) for a,b in m))

def packets(middle):
    # Eagerly satisfy the most constrained outstanding window. At a
    # candidate leaf we may still add a useful optional pair and recurse.
    found=set()
    group=sym[:4] if middle else sym
    extra=[x for x in extras if not middle or x[1]&~inside]
    cold=inside if middle else -1

    def dfs(av,g,one,two,three,m):
        must=(hot | (cold&three)) & ~g
        if must:
            k=8
            for t in bits(must):
                b=av & cells[t]
                h=b.bit_count()
                if h<2:return
                if h<k: k,select=h,b
            for a,b in combinations(bits(select),2):
                e=at[a]&at[b]; f=at[a]^at[b]
                dfs(av ^ (1<<a | 1<<b),g|e,one|f,two|(one&f),three|(two&f),m+[(a,b)])
        else:
            key=tuple(sorted(m))
            if key in seen:return
            seen.add(key)
            p=(w,tuple((disk[a],disk[b]) for a,b in m))
            for s in group: found.add(turn(p,s))
            for z,e,f,ab in extra:
                if av&z==z and (not middle or e&~inside&~g):
                    dfs(av^z,g|e,one|f,two|(one&f),three|(two&f),m+[ab])

    for w in disk:
        if w==O or w!=max(image(w,s) for s in group):continue
        seen=set()
        dfs((1<<49)-1 ^ (1<<idx[O] | 1<<idx[w]),at[idx[w]],0,0,0,[])
    return sorted(found)

@lru_cache(None)
def profile(p):
    w,m=p
    ends=[v for pair in m for v in pair]
    assert len(set(ends+[O,w]))==2+len(ends)
    g=starts(w)
    for u,v in m:g |= starts(u)&starts(v)
    assert axes <= g
    n=Counter(t for v in ends for t in starts(v) if t not in g)
    return g,n

def load_matrix(A,M):
    # Bitsets over all anchor packets. For each seam packet give all
    # compatible anchors at (side,offset). The other anchor is independent.
    full=(1<<len(A))-1
    masks=[defaultdict(int) for _ in range(3)]
    for i,p in enumerate(A):
        g,r=profile(p)
        assert max(r.values())<=2
        for h,k in r.items():
            masks[0][h] |= 1<<i
            if k==2:masks[1][h] |= 1<<i
        for h in g:masks[2][h] |= 1<<i
    out={}
    for side in (-9,9):
        relevant=[]
        for p in M:
            _,r=profile(p)
            relevant.append([(j,x-side,y,k) for (j,x,y),k in r.items()
                  if (x<=-6 if side<0 else x+6*D[j][0]>=6)])
        for k in range(-7,8):
            # If old White touches an axis through the seam, grant a pass.
            waived=sum(1<<i for i,((x,y),m) in enumerate(A)
                       if abs(x+side)==6 and y+k in (-6,0,6))
            row=[]
            for h in relevant:
                v=full
                for j,x,y,n in h:
                    t=(j,x,y-k)
                    if n>=3:v &= masks[2][t]
                    else:v &= ~masks[2-n][t]
                    if not v:break
                row.append(v)
            row.extend((waived,full) if side<0 else (full,waived))
            out[side,k]=row
    return out

def join(left,right,n):
    # Exact union of the allowed rectangles left[z] x right[z].
    d=defaultdict(int)
    for i,j in zip(left,right):
        if i and j:d[i] |= j
    e=defaultdict(int)
    for i,j in d.items():e[j] |= i
    out=[0]*n
    for j,m in e.items():
        for p in bits(m):out[p] |= j
    return out

def force(A,M):
    H=load_matrix(A,M)
    adv=[]
    n=len(A)
    for d in range(-2,3):
        ok=[(1<<n)-1]*n
        for k in range(-5,6):
            q=join(H[-9,k],H[9,k+d],n)
            ok=[x&y for x,y in zip(ok,q)]
        adv.append(ok)
    bad={i for i in range(n) if any(t[i]==0 for t in adv)}
    index={p:i for i,p in enumerate(A)}
    pivot=sum(1<<i for i,p in enumerate(A)
              if any(index[turn(p,s)] in bad for s in [(0,1,1),(1,1,1),(1,-1,1)]))
    loss={i for i in range(n) if any(not (t[i]&~pivot) for t in adv)}
    assert all(any(index[turn(p,s)] in loss for s in sym) for p in A)
    return len(bad),pivot.bit_count(),len(loss)

def ray(w,spec):
    rays=((1,0),(0,1),(-1,0),(0,-1),(-1,-1),(-1,1),(1,-1),(1,1))
    m=tuple(tuple((int(t)*x,int(t)*y) for t in code)
            for (x,y),code in zip((d for d in rays if d!=w),spec.split()))
    p=(w,m)
    assert len(m)==7 and max(profile(p)[1].values())<=2
    return p

def sparse():
    p=ray((1,0),'13 13 13 23 12 12 23')
    n=profile(p)[1]
    bad=max(max(abs(x-u),abs(y-v)) for (i,x,y),k in n.items() if k==2
            for j,u,v in n if i==j)
    assert bad==9

def repair():
    # Build the full three-packet matching and check each real window.
    menu=[ray((1,1),s) for s in [
        '12 12 13 13 23 12 12', '23 12 13 13 23 12 12',
        '12 23 13 13 23 12 12', '12 12 13 13 12 23 23',
        '13 23 13 12 23 12 13', '23 13 12 13 23 13 12']]
    cost=[len(set(menu[0][1])-set(p[1])) for p in menu]
    assert cost[:4]==[0,1,1,3]

    @lru_cache(None)
    def ok(a,b,v):
        n=profile(menu[a])[1]
        h=profile(menu[b])[1]
        return all(k+h.get((d,x-v[0],y-v[1]),0)<=2 for (d,x,y),k in n.items())

    counts=Counter()
    for s,d,k in product(sym,range(-2,3),range(-5,6)):
        left,right=image((-9,k),s),image((9,k+d),s)
        # No window meets both outer disks, so only these two joins matter.
        best=min(cost[u] for u in range(4) for z in range(6)
                 for a,b in [(0,u),(u,0)] if ok(z,a,left) and ok(z,b,right))
        counts[best]+=1
    return dict(counts)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    sparse()
    A=packets(False);M=packets(True)
    assert (len(A),len(M))==(1380,1076)
    assert force(A,M)==(340,728,966)
    print('PASS: spacing 10; spacing 9 obstruction (1,380 / 1,076; 340 / 728 / 966)')
    r=repair()
    assert r=={0:140,1:136,3:164}
    print('PASS: one-packet repairs, 440 frames:',r)
