"""No isolated 2|2 hard assignment. Pure Python, no solver/network."""
from pathlib import Path
import gzip,json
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
if not __debug__:raise SystemExit("must enable assertions")
def replay(targets,dag):
    # A plan (b,f) works if b is already Black and f is vacant. Children
    # without a common vacancy cover *all* single White replies or a pass.
    plans=[]
    for i,(x,*children) in enumerate(dag):
        assert 0<=x<24 and children
        if children[0]<0:
            idx=~children[0]
            assert len(children)==1 and 0<=idx<len(targets)
            assert x in targets[idx]
            plans.append((targets[idx]-{x},{x},1));continue
        assert all(0<=j<i for j in children)
        prior,empty,depth=zip(*(plans[j] for j in children))
        assert all(x not in q for q in empty)
        assert not set.intersection(*empty)
        b=set().union(*prior)-{x}
        f=set().union(*empty)|{x}
        assert not b&f
        plans.append((b,f,1+max(depth)))
    assert plans and not plans[-1][0]
    return plans[-1][2]
def decode(q):
    assert type(q)==int and 0<q<1<<24
    return frozenset(i for i in range(24) if (q>>i)&1)
def main():
    G={frozenset(12*t+r for r,t in p) for a in range(4)
       for p in lines(a) if all(t<4 for r,t in p)}
    assert len(G)==42
    left,right=set(),set()
    forced=0;choices=[]
    for z in G:
        u=frozenset(i for i in z if i<24)
        v=frozenset(47-i for i in z if i>=24)
        if not u:right.add(v)
        elif not v:left.add(u)
        elif len(u)==1:forced+=1;right.add(v)
        elif len(v)==1:forced+=1;left.add(u)
        else:choices.append((u,v))
    assert len(left)==len(right)==15 and len(choices)==12 and forced==6
    table=json.loads(gzip.decompress(Path(__file__).with_name('seam-cut.json.gz').read_bytes()))
    sets=[];depth=[]
    for h,d in table:
        targets=[decode(q) for q in h]
        depth.append(replay(targets,d))
        sets.append(set(targets))
    for i in range(1<<len(choices)):
        h=set(left);k=set(right)
        for j,(u,v) in enumerate(choices):
            if i>>j&1:h.add(u)
            else:k.add(v)
        assert any(f<=h or f<=k for f in sets)
    print('42 physical targets: 24 internal, 6 forced, 12 binary.')
    print('All 4096 hard ownership assignments fail.')
    print('Attack roots, nodes, maximum Black moves on the selected side:',
          len(sets),sum(len(d) for h,d in table),max(depth))
if __name__=='__main__':main()
