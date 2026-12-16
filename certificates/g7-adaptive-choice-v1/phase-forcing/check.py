"""Old 232 physical windows determine every fixed corner. Standard library."""
from collections import defaultdict
from itertools import product

if not __debug__:
    raise SystemExit('Assertions required')

O,T,U,V=(0,0),(1,3),(5,5),(6,8)   # physical centers
arms=dict(C=(0,0),W=(-1,0),S=(0,-1),N=(0,1),E=(1,0))
angles=('WN','SE','NE','WS')


def add(p,d,n=1):
    return p[0]+n*d[0],p[1]+n*d[1]


def turn(p):
    return p[1],-p[0]


def rising(p,k):
    return {add(add(p,arms['W']),(1,1),j) for j in range(k,k+7)}


def parts(a):
    out=defaultdict(set)
    for p in a:
        for t,d in arms.items():
            q=add(p,d,-1)
            if (q[0]-2*q[1])%5==0:
                out[q].add(t)
    assert sum(map(len,out.values()))==len(a)
    return out


def charges(h,u,v):
    """Black sets through the common fork point, before the final win."""
    stack=[(set(),set())]
    while stack:
        b,w=stack.pop()
        if len(u-b)==len(u)//2 and len(v-b)==len(v)//2:
            if len(u)==len(v)==2:
                if u-b==v-b:
                    yield b|(u-b)
            else:
                yield b
        for t in set(arms)-b-w:
            for s in (h,'WCE','SCN'):
                nxt=b|{t}
                y=set(s)-nxt
                if not set(s)&w and len(y)==1 and not (u|v)&y:
                    stack.append((nxt,w|y))


def double(a,b,ban=None):
    aa,bb=parts(a),parts(b)
    picks={}
    hubs=0
    for z in set(aa)|set(bb):
        u,v=aa[z],bb[z]
        assert len(u)<=2 and len(v)<=2
        hubs+=len(u)==len(v)==2
        choices=[]
        for h in angles:
            if (z,h)==ban or set(h) in (u,v):
                continue
            chosen=min(charges(h,u,v),key=lambda s:(len(s),sorted(s)))
            choices.append({add(z,arms[t]) for t in chosen})
        assert choices
        picks[z]=choices
    assert hubs==1 and all(sum(len(t)==2 for t in m.values())==2 for m in (aa,bb))
    # No compatible choice completes any earlier physical seven.
    union=set().union(*(g for groups in picks.values() for g in groups))
    for t,d in product(union,[(1,1),(1,-1),(0,1),(1,0)]):
        e={add(t,d,k) for k in range(7)}
        if e<=union:
            assert any(not any({add(z,arms[c]) for c in part}<=g for g in picks[z])
                       for z,part in parts(e).items())
    return sum(max(map(len,groups)) for groups in picks.values())+1


def physical():
    def center(q):
        i,j=q
        return 2*i-j,i+2*j
    def edge(z,k):
        return {add(z,arms[t]) for t in angles[k]}
    for d,(f,m,a,b,p,q) in enumerate(directions):
        rotate=turn if d else lambda x:x
        assert (center(f),center(m),center(add(m,f)))==tuple(map(rotate,(T,U,V)))
        for i,k in enumerate((a,b,p,q)):
            assert edge(O,k)==set(map(rotate,edge(O,(0,1,3,2)[i])))
    L,R,J=[rising(O,k) for k in (-2,-1,1)]
    full=lambda a:{z:v for z,v in parts(a).items() if len(v)==2}
    assert full(L)==full(R)=={O:set('WN'),T:set('SE')}
    assert full(J)=={T:set('SE'),U:set('WN')}
    assert full(rising(U,-1))=={U:set('WN'),V:set('SE')}
    for a,k in zip((L,R,J),'ECN'):
        assert any(k in v and add(z,arms[k])==min(a) for z,v in parts(a).items())
    adjacent=[{add(p,z,-1) for p in a} for a in (L,R,J) for z in full(a)]
    assert len(adjacent)==6
    assert max(double(a,{turn(p) for p in b}) for a,b in product(adjacent,repeat=2))<=20
    assert double(J,L,(O,'WS'))<=20
    assert double(J,rising(U,-1),(V,'NE'))<=20


# Station coordinates. Bits 0..3 are the four corners in falling mode;
# bits 4..7 are the same corners in rising mode.
directions=(((1,1),(3,1),0,1,3,2),((1,-1),(1,-3),2,3,0,1))


def labmask(t):
    if t<4:
        return (1<<t)|(16<<t)
    return 240 if t==4 else 15


def clauses_at(x,d):
    f,m,a,b,p,q=directions[d]
    y,u=add(x,f),add(x,m)
    v=add(u,f)
    for t in (x,y):
        yield [(x,a),(y,b),(t,4+d)]
    phase=(x[0]-x[1])%12
    if (phase not in (4,5) if d==0 else phase<6):
        for t in (y,u):
            yield [(y,b),(u,a),(t,4+d)]
        yield [(y,b),(u,a),(x,a),(x,p)]
        yield [(y,b),(u,a),(v,b),(v,q)]


def reject(clauses,dom,depth=0):
    while True:
        changed=False
        scores={}
        for clause in clauses:
            if any(not (dom[q]&~m) for q,m in clause.items()):
                continue
            live=[(q,m) for q,m in clause.items() if dom[q]&m]
            if not live:
                return 1,depth
            if len(live)==1:
                q,m=live[0]
                dom[q]&=m
                changed=True
            for key in live:
                scores[key]=scores.get(key,0)+8**(4-len(live))
        if not changed:
            break
    assert scores and depth<5
    q,m=max(scores,key=scores.get)
    assert dom[q]&m and dom[q]&~m
    v,l=reject(clauses,{**dom,q:dom[q]&m},depth+1)
    w,k=reject(clauses,{**dom,q:dom[q]&~m},depth+1)
    return 1+v+w,max(l,k)


def force(i):
    c=(i,0)
    dom={add(c,v):255 for v in product(range(-4,5),repeat=2)}
    clauses=[]
    for x,d in product(dom,range(2)):
        for row in clauses_at(x,d):
            cells={}
            for q,t in row:
                cells[q]=cells.get(q,0)|labmask(t)
            if cells.keys()<=dom.keys():
                clauses.append(cells)
    dom[c]^=labmask(int(i>=6))
    return reject(clauses,dom)


if __name__=='__main__':
    physical()
    results=[force(i) for i in range(12)]
    print('PASS: 38 physical forks, <=20 Black; per-phase (nodes, max depth)',results)
    print('Only WN for phases 0..5, SE for 6..11')
