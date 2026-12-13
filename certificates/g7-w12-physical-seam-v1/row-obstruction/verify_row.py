"""Zero-search replay of Black's counterexample to same-t-row White replies.
Run python3 -B verify_row.py. Only W12_TRUE pure blocking, not an actual G7 win."""
from collections import Counter
from pathlib import Path
D=((1,0),(-1,-1),(0,-1),(1,-1))
V=set(range(48))
P=Path(__file__).resolve().parent

def require(x):
    if not x: raise ValueError("certificate failure")

def newgeom(phase):
    # The real points in the four full rows of this strip.
    grid={}
    for v in V:
        t,r=divmod(v,12)
        y=t-(r+phase)//2
        grid[r+2*y,y]=v
    grouped=[]
    for dx,dy in D:
        raw=set()
        for x,y in grid:
            for j in range(7):
                start=(x-j*dx,y-j*dy)
                line=[(start[0]+k*dx,start[1]+k*dy) for k in range(7)]
                inside=[(X,Y) for X,Y in line if 0<=X-2*Y<12]
                if len(inside)<4 or not all(p in grid for p in inside): continue
                raw.add(frozenset(grid[p] for p in inside))
        grouped+=list(a for a in raw if not any(b<a for b in raw))
    return set(grouped)

def bset(x): return {i for i in V if (x>>i)&1}
def mask(v): return 1<<v

def verify(phase,small=False):
    E=newgeom(phase)
    from finite import goals
    require(E=={frozenset(k) for k in goals(4,phase)})
    require(len(E)==(42,41)[phase])
    suffix=""
    if small:
        subset={frozenset(bset(int(i))) for i in (P/f"row{phase}.edges").read_text().split()}
        require(len(subset)==3 and subset<=E and all(len(e)==4 for e in subset))
        E=subset
        suffix="-small"
    data={}
    for s in (P/f"row{phase}{suffix}.proof").read_text().splitlines():
        b,w,x=map(int,s.split())
        require((b,w) not in data and 0<=b<1<<48 and 0<=w<1<<48 and x in V)
        data[b,w]=x
    done={}
    ends=Counter()
    def visit(b,w):
        key=b,w
        if key in done: return done[key]
        B,W=bset(b),bset(w)
        require(not B&W and len(B)<5 and key in data)
        x=data[key];require(x not in B|W)
        live=[e for e in E if e.isdisjoint(W)]
        require(not any(e<=B for e in live))
        if any(e<=B|{x} for e in live):
            ends[len(B)+1]+=1
            done[key]=len(B)+1;return len(B)+1
        # Irrelevant physical White plays can be modeled as one virtual extra
        # White cell amongst the meaningful replies. The live supports only shrink.
        valid={y for e in live for y in e-(B|W|{x}) if y//12==x//12}
        delay=max(visit(b|mask(x),w|mask(y)) for y in valid) if valid else visit(b|mask(x),w)
        done[key]=delay;return delay
    maxb=visit(0,0)
    require(len(done)==len(data) and maxb==5)
    first=data[0,0];t,r=divmod(first,12);y=t-(r+phase)//2
    print(f'phase={phase}, goals={len(E)}, Black first={first} at ({r+2*y},{y}), max Black moves={maxb}, states={len(done)}, leaves={dict(sorted(ends.items()))}')
if __name__=='__main__':
    for phase in (0,1):
        for small in (True,False):verify(phase,small)
