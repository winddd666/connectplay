"""Exact forbidden-pair checker: the five-cell cross in arbitrary A/B phases."""
from itertools import product
from collections import defaultdict

if not __debug__:
    raise SystemExit("Assertions must be enabled")
O=(0,0)
F=(1,1)
G=(2,0)
D=(1,-1)
K=(1,-3)
Z=(2,-4)
pts={'W':(-1,0),'S':(0,-1),'C':(0,0),'N':(0,1),'E':(1,0)}
rot=str.maketrans('WNES','ESWN')


def add(x,y):
    return x[0]+y[0],x[1]+y[1]


def scale(x,k):
    return x[0]*k,x[1]*k


def c(x):
    a,b=x
    return 2*a-b,a+2*b


def own(p):
    out=[]
    for v,r in pts.items():
        a,b=add(p,scale(r,-1))
        i,j=2*a+b,2*b-a
        if i%5==j%5==0:
            out.append(((i//5,j//5),v))
    assert len(out)==1
    return out[0]


def line(kind,t):
    plus=kind[0]=='+'
    offset={'L':-2,'R':-1,'J':1}[kind[1]]
    step=(1,1 if plus else -1)
    a=add(c(t),pts['W' if plus else 'N'])
    return {add(a,scale(step,i)) for i in range(offset,offset+7)}


def site(k,v):
    return add(c(k),pts[v])


def options(k,side,needed):
    # Each option leaves all required cells either free or Black.
    # Scripts are validated by replay, not trusted as reductions.
    seen=set()
    for s in ('WNCE','WNEC','NWCS','NWSC'):
        if side=='B':
            s=s.translate(rot)
        a,b,u,v=(site(k,e) for e in s)
        for seq in ([(a,b),(u,v)],[(a,b)],[]):
            if any(w in needed for x,w in seq):
                continue
            rem=frozenset(needed-{x for x,w in seq})
            if rem not in seen:
                seen.add(rem)
                yield rem,seq


def find(arms,side,one,two):
    choices=[list(options(k,side[k],p)) for k,p in arms.items()]
    choices.sort(key=len)
    def recurse(j,u,v,path):
        if len(u)>2 or len(v)>2:
            return
        if j==len(choices):
            if len(u)==len(v)==2 and len(u&v)==1:
                return path+[(next(iter(u&v)),None)]
            return
        for rest,seq in choices[j]:
            q=recurse(j+1,u|(rest&one),v|(rest&two),path+seq)
            if q:
                return q
    return recurse(0,set(),set(),[])


def replay(seq,side,one,two):
    duties=[{site(k,s) for s in t} for k,v in side.items()
            for t in ('WCE','SCN','WN' if v=='A' else 'SE')]
    assert seq
    B,W=set(),set()
    for j,(b,w) in enumerate(seq):
        assert b not in B|W
        B.add(b)
        if w is None:
            assert j+1==len(seq)
            assert not W&(one|two)
            assert len(one-B)==len(two-B)==1 and one-B!=two-B
            return
        assert w not in B|W
        assert any(z-B=={w} and not z&W for z in duties)
        W.add(w)
    assert False


def cases():
    # Two physical window labels and prescribed types of a few stations.
    yield ('-J',O),('-L',O),{O:'B'}
    yield ('-J',O),('-R',K),{O:'A',Z:'A'}
    yield ('+J',scale(F,-1)),('-L',O),{O:'A',G:'B'}
    yield ('+L',O),('-R',scale(D,-1)),{O:'B',F:'A'}
    yield ('+R',O),('-L',F),{O:'B',F:'A',G:'B',add(G,F):'A'}
    yield ('+R',O),('-R',F),{O:'B',F:'A',G:'B',add(G,F):'B'}


def physical():
    counts=[]
    for a,b,fix in cases():
        one,two=line(*a),line(*b)
        assert len(one)==len(two)==7 and one!=two
        arms=defaultdict(set)
        for p in one|two:
            k,v=own(p)
            assert site(k,v)==p
            arms[k].add(p)
        rest=sorted(set(arms)-set(fix))
        longest=0
        for values in product('AB',repeat=len(rest)):
            side={**fix,**dict(zip(rest,values))}
            seq=find(arms,side,one,two)
            replay(seq,side,one,two)
            longest=max(longest,len(seq)+1)
        counts.append((2**len(rest),longest))
    print('orientation cases / max Black moves including fork finish:',counts)


def unique():
    bykind=list(cases())
    for i,(a,b,f) in enumerate(bykind):
        for j,(u,v,h) in enumerate(bykind):
            if i==j:
                continue
            for typ,p in (a,b):
                for other,q in (u,v):
                    if typ != other:
                        continue
                    # Only one translation of rule j can use this exact window.
                    shift=add(p,scale(q,-1))
                    assert any(add(k,shift) in f and f[add(k,shift)]!=val for k,val in h.items())
    # Different window kinds are distinguished by direction and start label.
    seen=set()
    for d,k in product('+-','LRJ'):
        points=line(d+k,O)
        label=own(min(points))[1]
        assert (d,label) not in seen
        seen.add((d,label))
    assert D==add(G,scale(F,-1)) and Z==add(K,D)
    assert Z==add(scale(G,3),scale(F,-4))
    # Each path starts at x+F and alternates -F,+G ending on -F.
    for s in product('AB',repeat=8):
        g=s[0]=='A' and s[7]=='B'
        rise=sum(a=='A' and b=='B' for a,b in zip(s,s[1:]))
        assert g <= rise - int(s[:3]==('A','B','A'))
    print('PASS: disjoint rule instances under every translate; all 256 paths')


if __name__=='__main__':
    physical()
    unique()
