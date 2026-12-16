"""Independent checker for the positive and negative strip classification.
No SAT, BDD or other package required. Python 3.10+; run without -O.
"""
from collections import Counter
from functools import lru_cache
from pathlib import Path
from model import (ALPHABET, LINES, OTHER, NEAR, END_BRIDGE, ARCS, alert,
                   grammar, point, vertical, mate, r, contact, patterns,
                   bitpositions, line_windows, occupied)
from attacks import check_roles,check_joins,direct_checks

G=grammar()
# p=(j,u) means u of unprocessed line j, counting from first untouched line.
def position(j,u): return 6*j+u
LIVE=sum(1<<position(j,u) for j in range(11) for u in range(6) if 2*u+j<=10)

def geometry():
    for origin in [0,1]:
        for i in range(origin,origin+12):
            for k,w in enumerate(line_windows(i)):
                x,y=point(i,k)
                assert w=={(x+j,y+j*(i%2)) for j in range(7)}
                assert all(0<=r(q)<=11 for q in w)
            for u in range(12):
                p=point(i,u)
                assert p[0]==i+u-4
                assert r(p)==(u if not i%2 else 11-u)
                j=i+2*u-11
                occurrence=[(h,v)for h in range(i-11,i+12)for v in range(12)
                            if point(h,v)==p and h!=i]
                assert occurrence==[(j,11-u)]
                if u>=6:
                    assert (1<<position(j-i-1,11-u))&LIVE
        for f in LINES:
            B={vertical(origin+j,c)for j,c in enumerate(f)if c!='.'}
            W={mate(p)for p in B}
            b,w=contact(f)
            assert (b,w)==tuple(sum(1<<u for u in range(12) if point(origin,u) in P)
                                for P in (B,W))
            assert b==sum(16<<k for k,c in enumerate(f) if c=='0110'[k])
            for m,pairs in patterns(f).items():
                P=[{point(origin,u),point(origin,v)} for u,v in pairs]
                U=set().union(*P)
                assert len(U)==2*len(P)==m.bit_count()
                assert U=={point(origin,u)for u in bitpositions(m)}
                assert not U&(B|W)
                assert all(w&W or any(p<=w for p in P) for w in line_windows(origin))
    assert all(6*abs(dx-2*dy)>11 for dx,dy in ((0,1),(1,-1)))

@lru_cache(None)
def future(m):
    # Compute the new forced reservations by actual-coordinate intersections.
    q=0
    for u in bitpositions(m):
        if u<6:continue
        p=point(0,u)
        (j,v),=((j,v) for j in range(1,12) for v in range(6) if point(j,v)==p)
        q|=1<<position(j-1,v)
    assert q&~LIVE==0
    return q

def records(path=None):
    path=path or Path(__file__).with_name('invariant.txt')
    it=iter(path.read_text().splitlines())
    size=int(next(it))
    rec=[]
    for line in it:
        head,tail=line.split(':')
        q,*targets=map(int,head.split())
        states=tuple(int(t,16) for t in tail.split())
        assert 0<=q<len(G) and len(G[q])==len(targets)
        assert all(0<=t<size for t in targets)
        assert states and all(p&~LIVE==0 for p in states)
        rec.append((q,targets,states))
    assert len(rec)==size and rec[0][0]==0
    return rec

def lift(rec,i,letter,y):
    q,targets,states=rec[i]
    (f,)=tuple(f for q2,f in G[q] if f[-1]==letter)
    for x in states:
        if (x>>6)&~y:continue
        for m,pairs in patterns(f).items():
            if (m&(x&63))==0 and future(m)&~y==0:
                return x,pairs
    raise AssertionError((q,i,letter,y))

def check_invariant():
    rec=records()
    arcs=checks=0
    assert {q for q,_,_ in rec}==set(range(len(G)))
    for i,(q,targets,states) in enumerate(rec):
        for (q2,f),j in zip(G[q],targets,strict=True):
            assert rec[j][0]==q2
            arcs+=1
            for y in rec[j][2]:
                x,pairs=lift(rec,i,f[-1],y)
                old={point(l//6,l%6) for l in bitpositions(x)}
                used={point(0,u)for p in pairs for u in p}
                assert not old&used
                retained={point(l//6+1,l%6) for l in bitpositions(y)}
                assert {point(l//6,l%6)for l in bitpositions(x) if l//6>0}<=retained
                assert {point(0,u)for p in pairs for u in p if u>=6}<=retained
                checks+=1
    return len(G),len(rec),sum(len(r[2]) for r in rec),arcs,checks

def ordinary():
    # H_0 lacking one center, with D_3 and D_8 full.
    counts=Counter()
    for c in range(4,8):
        A={point(i,u) for i in (-1,4,9) for u in range(4,8)}
        B=A-{(c,0)}; W={mate(p)for p in B}
        assert len(B)==len(W)==11 and not B&W
        assert max(max(Counter(g(x,y)for x,y in W).values()) for g in
                   (lambda x,y:x,lambda x,y:y,lambda x,y:x+y,lambda x,y:x-y))==2
        word='0110.'+'0110'[:c-4]+'.'+'0110'[c-3:]+'.0110'
        assert alert(word)
        assert all(not alert(word[:j]+'.'+word[j+1:])for j,z in enumerate(word)if z!='.')
        # Actual sets of all three possible plans. W outside them is a pass
        # in the pure blocking projection. Ordinary White has at most four replies.
        arms=[(point(-1,9), *[line_windows(-1)[i] for i in (3,4)]),
              (point(9,2), *[line_windows(9)[i] for i in (1,2)])]
        attack=[(3,0),(8,0),(c,0)]
        U=set(attack)|{(2,0),(9,0)}
        for m,e,f in arms:U|=e|f
        def replies(P,Q):return [None,*sorted(U-P-Q)]
        def force(P,Q,j):
            p=attack[j];assert p not in P|Q; R=P|{p}
            if j==2:
                for w in replies(R,Q):
                    assert any(t not in Q|{w}|R and line_windows(4)[k]<=R|{t}
                               for t,k in [((2,0),2),((9,0),3)])
                    counts[15]+=1
                return
            m,e,f=arms[j]
            a,=e-R-{m};b,=f-R-{m}
            assert len({m,a,b})==3 and not {m,a,b}&(R|Q)
            for w in replies(R,Q):
                if w in {m,a,b}:force(R,Q|{w},j+1)
                else:
                    for z in replies(R|{m},Q|{w}):
                        assert any(t not in Q|{w,z}|R and g<=R|{m,t}
                                   for t,g in [(a,e),(b,f)])
                        counts[14+j]+=1
        force(B,W,0)
    return dict(counts)

if __name__=='__main__':
    if not __debug__: raise SystemExit("run without -O")
    geometry()
    print('DFA states, certificate nodes, masks, arcs, lift checks:',check_invariant())
    print('Physical attacks: local, adjacency, composition:',check_roles(),check_joins(),direct_checks())
    print('Ordinary B11 + exterior/exterior/center returns, leaves by winning turn:',ordinary())
