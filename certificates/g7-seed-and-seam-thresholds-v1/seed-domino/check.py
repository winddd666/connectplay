"""Physical forcing scripts behind the seed-domino count; no game imports."""
from itertools import product

if not __debug__:
    raise SystemExit("Assertions required")

OFF=dict(W=(-1,0),E=(1,0),N=(0,1),S=(0,-1),C=(0,0))
H={'A':['WCE','SCN','WN'],'B':['WCE','SCN','SE'],'Z':['WS','NE']}
rot=str.maketrans('WESN','EWNS')


def add(p,q,k=1):
    return p[0]+k*q[0],p[1]+k*q[1]


def center(x):
    i,j=x
    return 2*i-j,i+2*j


def site(x,t):
    return add(center(x),OFF[t])


def owner(p):
    for t,d in OFF.items():
        x,y=add(p,d,-1)
        if (x-2*y)%5==0:
            return ((2*x+y)//5,(2*y-x)//5),t
    raise AssertionError


def line(x,s,d,k):
    return frozenset(add(site(x,s),d,j) for j in range(k,k+7))


def plus_L(x):
    return line(x,'W',(1,1),-2)


def minus_J(x):
    return line(x,'N',(1,-1),1)


def minus_L(x):
    return line(x,'N',(1,-1),-2)


def forced(color,letters):
    # Construct from the letters used by one or both windows on this station.
    if color=='Z':
        return {'W':'WS','E':'EN','S':'SW','N':'NE','NW':'WSNE','ES':'SWEN'}[letters]
    if color=='B':
        letters=''.join(sorted(letters.translate(rot)))
    seq={'W':'WN','E':'WNEC','S':'NWSC','N':'NW','C':'WNCE',
         'EN':'NW','SW':'WN','ES':'WNEC','NW':'',
         'ENS':'NWSC','ESW':'WNEC'}[letters]
    return seq.translate(rot) if color=='B' else seq


def replay(colors,windows):
    b=set()
    w={center(x) for x,t in colors.items() if t=='Z'}
    groups={x:set() for x in colors}
    for p in set.union(*(set(t) for t in windows)):
        x,c=owner(p)
        assert site(x,c)==p
        groups[x].add(c)
    for z,g in groups.items():
        h=colors[z]
        script=forced(h,''.join(sorted(g)))
        assert len(script)%2==0
        for k in range(0,len(script),2):
            p,q=[site(z,t) for t in script[k:k+2]]
            assert p!=q and p not in b|w and q not in b|w
            b.add(p)
            assert any(e-b=={q} and not e&w for e in
                       ({site(z,t) for t in d} for d in H[h]))
            w.add(q)
    assert all(not e&w for e in windows)
    if len(windows)==1:
        assert len(windows[0]-b)==1
    else:
        x,y=[e-b for e in windows]
        assert len(x)==len(y)==2 and len(x&y)==1
    return len(b)+len(windows)


def audit(tag,windows,fields):
    nodes=sorted({owner(p)[0] for e in windows for p in e})
    assert fields.keys()<=set(nodes)
    n=h=0
    for opts in product(*(fields.get(k,'ABZ')for k in nodes)):
        h=max(h,replay(dict(zip(nodes,opts)),windows))
        n+=1
    print('PASS',tag,'cases',n,'Black moves at most',h)
    return n,h


if __name__=='__main__':
    o=(0,0)
    audit('four seed slots',[minus_L(o),minus_J(o)],
          {o:'B',(0,1):'AB',(1,-1):'AB',(1,-2):'AB',(1,-3):'AB'})
    for a,b in [('Z','A'),('B','Z')]:
        audit('seed cross '+a+b,[plus_L(o)],
              {o:a,(1,1):b,(-1,0):'AB',(2,1):'AB'})
    for x,j in [((-1,3),1),((-1,1),-1)]:
        audit('transverse '+str(j),[plus_L(o),minus_J(x)],
              {o:'B',(1,1):'A',(-1,0):'AB',(2,1):'AB',
               (0,j):'AB',(0,2*j):'AB'})
