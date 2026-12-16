"""Five-packet obstruction even with offline choices and full local resets."""
from itertools import combinations, product
from pathlib import Path
from runpy import run_path

F=run_path(str(Path(__file__).with_name('check.py')))
disk,idx,at,cells,extras,hot,bits,windows,pos,O=(
    F[k] for k in 'disk idx at cells extras hot bits windows pos O'.split())
# Every shared window has exactly two possible adjacent packet contributors.
faces=[(t,pos[j,x-1,y+8]) for t,(j,x,y) in enumerate(windows) if (j,x-1,y+8) in pos]
down=sum(1<<t for t,j in faces)
up=sum(1<<j for t,j in faces)
assert not down&up
rim=up|down

def catalogue():
    extra=[(z,e,f,(x,y)) for z,e,f,(x,y) in extras if e&rim]
    pairs=[]
    def dfs(av,g,one,two,three,m):
        must=(hot|three)&~(g|rim)
        if must:
            k=8
            for t in bits(must):
                b=av & cells[t]
                n=b.bit_count()
                if n<2:return
                if n<k:k,select=n,b
            for x,y in combinations(bits(select),2):
                e=at[x]&at[y]; f=at[x]^at[y]
                dfs(av^(1<<x|1<<y),g|e,one|f,two|(one&f),three|(two&f),m+[(x,y)])
        else:
            key=tuple(sorted(m))
            if key in seen:return
            seen.add(key)
            pairs.append((w,key))
            # A new single endpoint in such an interior window would make
            # it overfull with at most one local vacancy left for a guard.
            fragile=sum(1<<j for j in bits(two&~(rim|g)) if (av&cells[j]).bit_count()<=2)
            for z,e,f,xy in extra:
                if z&av==z and not f&fragile and e&rim&~g:
                    dfs(av^z,g|e,one|f,two|(one&f),three|(two&f),m+[xy])
    center=idx[O]
    for w in range(center):
        seen=set()
        dfs((1<<49)-1 ^ (1<<center|1<<w),at[w],0,0,0,[])
    # Half-turn around the center exchanges top and bottom.
    return pairs+[(48-w,tuple((48-y,48-x) for x,y in m)) for w,m in pairs]

def state(p):
    w,m=p
    g=at[w];one=two=three=0
    for x,y in m:
        g|=at[x]&at[y];f=at[x]^at[y]
        three|=two&f;two|=one&f;one|=f
    return g,one&~g,two&~g,(hot|three)&~g

def transitions(A):
    states=list(map(state,A))
    m=len(A);full=(1<<m)-1
    # Bitsets of lower packet options: actual guard, load >=1, load >=2,
    # or requiring a guard from the upper packet.
    data={}
    for t,j in faces:
        mask=1<<j
        col=[bytearray((m+7)//8) for _ in range(4)]
        for i,(g,o,p,z) in enumerate(states):
            h=i>>3;b=1<<(i&7)
            if g&mask:col[0][h]|=b
            if o&mask:col[1][h]|=b
            if p&mask:col[2][h]|=b
            if z&mask:col[3][h]|=b
        data[t]=tuple(int.from_bytes(x,'little') for x in col)
    def nexts(g,o,p,z):
        out=full
        for a,j in ((z,0),(p,1),(o^p,2),(~g,3)):
            for t in bits(a&down):
                out &= data[t][0] if j==0 else ~data[t][j]
                if not out:return 0
        return out
    start=sum(1<<i for i,s in enumerate(states) if not s[-1]&up)
    end=sum(1<<i for i,s in enumerate(states) if not s[-1]&down)
    return start,end,[nexts(*s) for s in states]

def replay():
    A=catalogue()
    start,end,nexts=transitions(A)
    widths=[];first={}
    free=(1<<len(A))-1
    freecounts=[]
    m=end
    for n in range(1,6):
        freecounts.append(free.bit_count())
        free=sum(1<<i for i,r in enumerate(nexts) if r&free)
        first[n]={disk[A[i][0]] for i in bits(start&m)}
        widths.append((m.bit_count(),(m&start).bit_count()))
        m=sum(1<<i for i,r in enumerate(nexts) if r&m)
    assert (len(A),sum(r.bit_count() for r in nexts))==(23250,349920)
    assert widths==[(5763,908),(2312,121),(856,51),(66,2),(0,0)]
    assert len(first[3])==11
    assert freecounts==[23250,5556,2019,84,0]
    assert not first[5]
    assert not any(all((a*x,b*y) in first[3] for a,b in product((-1,1),repeat=2))
                   for x,y in first[3])
    # One and the same White sequence admits a fresh local matching after
    # each of rounds 1..4; no fifth exists, even if all Whites are re-chosen.
    alive=start
    for v in [(1,-2),(0,-1),(0,1),(-1,2)]:
        feasible=sum(1<<i for i in bits(alive) if disk[A[i][0]]==v)
        assert feasible&end
        alive=0
        for i in bits(feasible):alive |= nexts[i]
    print('PASS: vertical spacing 8, sharp failure on the five-point chain.')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    replay()
