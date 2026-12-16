"""G7: same-play conditional 240-panel with two-sided renewal."""
from hashlib import sha256
from itertools import product
from pathlib import Path
from runpy import run_path

if not __debug__:
    raise RuntimeError("run without -O")

src = Path(__file__).resolve().parents[1]/'diagonal-selector'/'check.py'
assert sha256(src.read_bytes()).hexdigest() == (
    'e4b91b8dfa3fb78eaa842f6fe86e8f211b107473e60765516e50b7459fab212f')
g = run_path(str(src))
M,H,X,P,O,A,B,safe,residual,points,states,deposits = [
    g[k] for k in 'M H X P O A B safe residual points states deposits'.split()]
Y,C,J = M(9,21),M(33,45),M(21,22)
E,T=(5,5),(6,-6)
dirs=((1,0),(0,1),(1,1),(1,-1))


def move(p,u=0,i=0):
    return (p[0]+u*5+i*6,p[1]+u*5-i*6)


def block(j,mask,u=0,i=0):
    return {move(p,u,i) for p in points(j,mask)}


def line(d,p):
    a,b=dirs[d]
    return {(p[0]+k*a,p[1]+k*b) for k in range(7)}


def residuals():
    # Four disjoint final boards: first-row P, interior P, O, gate.
    assert safe(residual(H[1]-{P},b=P,w=M(14)))
    assert safe(residual((H[1]-{P,Y})|{J},b=P,w=M(14)))
    assert safe(residual(H[0]-{O},b=O,w=M(37,44)))
    assert safe(residual(H[5]|{A,B,C},w=M(39,40)))
    # Optional free-boundary launch. Only for one-way growth.
    for b in (33,45):
        assert safe(residual(H[5],b=M(b),w=M(39)))
    assert safe(residual(H[5]|{A,B},b=C,w=M(39,40)))


def selflaunch():
    # A successful local donor must still be usable for the station
    # schedule. Test every possible ordered pair of distinct P hits
    # disjoint from the two future P hits and the two White points.
    allowed=set(X[1])-{14,21,25,26}
    good=set()
    for a,b in product(allowed,repeat=2):
        if a==b or not safe(residual(H[1],M(a),M(21))):continue
        u=M(a,b)
        if not safe(residual(H[1],u,M(21))):continue
        if all(safe(residual(H[1]-{P},u|d,M(21))) for d in (M(25),M(26))) and \
                safe(residual(H[1]-{P},u|P,M(14,21))):
            good.add((a,b))
    assert good=={t for z in (9,15,16,20,22) for t in ((10,z),(z,10))}
    return len(good)


def geometry():
    # Enumerate ALL old and missing starts via inverse-coordinate
    # lookup, not offsets from candidate duties.
    lookup={}
    for j,t in enumerate(X):
        for v,(x,y) in t.items():
            a,b=x+y,x-y
            lookup[a%10,b%12]=(j,v,a//10,b//12)
    assert len(lookup)==60
    missing=set()
    for a,b,d in product(range(10),range(12),range(4)):
        if (a-b)%2:continue
        p=(a+b)//2,(a-b)//2
        ledger={}
        for x,y in line(d,p):
            s,t=x+y,x-y
            j,v,u,i=lookup[s%10,t%12]
            key=(j,s//10-u,t//12-i)
            ledger[key]=ledger.get(key,0)|M(v)
        if not any(e&m==e for (j,_,_),m in ledger.items() for e in H[j]):
            missing.add((d,p))
    claims={
        (0,(1,1)):block(0,M(44)),
        (0,(6,-5)):block(0,M(44),i=1),
        (0,(6,1)):block(0,M(44)),
        (1,(3,-1)):block(1,M(14)),
        (1,(8,-2)):block(1,M(14),u=1),
        (1,(8,-1)):block(1,M(14),u=1),
        (3,(5,-2)):block(1,J),
        (3,(5,3)):block(5,B),
    }
    assert missing==set(claims)
    for key,real in claims.items():
        assert real<=line(*key)
    scheduled={25,26,48,49,50,9,10,15,16,20,22}
    for key in missing:
        unused=[lookup[(x+y)%10,(x-y)%12][1] for x,y in line(*key)]
        assert sum(j not in scheduled for j in unused)>=2
    # All true windows formerly guaranteed through 9,21.
    y=block(1,Y)
    ledger={}
    for j in range(-6,1):
        start=4+j,-3+j
        cells=line(2,start)
        if y<=cells:
            ledger[j]=tuple(u for u in (-1,0) if block(5,C,u=u)<=cells)
    assert ledger=={-5:(-1,),-4:(-1,),-3:(-1,0),-2:(0,),-1:(0,),0:(0,)}


def debt(x,y,L,boundary=False):
    # boundary is true only for a gate inherited double.
    c=2 if boundary else int(L)+deposits(x,L)+deposits(y,L)
    a = bool(x[0] or y[0])
    b = [j for j,(_,o) in enumerate((x,y)) if o>=2]
    if a or b:assert c>=1
    if c==1 and a and b:
        assert len(b)==1 and (x,y)[b[0]][1]==2
        return b[0]


def prefixes():
    # Left and right renewal use the same law with swapped sides.
    total=0
    for x,y,z in product(states,repeat=3):
        for isL in (0,1):
            for inherited in (-1,0,1):
                if inherited==0 and x!=(0,0):continue
                if inherited==1 and z!=(0,0):continue
                l=debt(x,y,isL,inherited==0)
                r=debt(y,z,1-isL,inherited==1)
                assert (l,r)!=(1,0)
                total+=1
    return total


def count(q,initial):
    # At full occupancy each station sent two units to R and one
    # to L. Cap at two credits, then route all remaining units to
    # the 44 list and the next credit list in that order.
    leftL=not initial
    start=[int((j%2==0)==leftL) for j in range(q+1)]
    if not initial:start[0]=2
    v=start[:]
    for j in range(q):
        for k in (j,j+1):
            v[k]+=1 if (k%2==0)==leftL else 2
    assert min(v)>=2
    spent=sum(2-e for e in start)
    refund=3*q-spent-q
    assert refund==((q+1)//2-2 if initial else q//2)
    return refund


if __name__=='__main__':
    assert g['checkboard']()==232
    g['physical']()
    residuals()
    geometry()
    for n in range(3,102):
        extra=count(n,True)
        assert extra>=0
        for L in range(extra+1):
            for paid in (L,extra-L):
                assert count(2*paid+1,False)==paid
        assert count(n,False)==extra+2-n%2
    print(selflaunch(),'ordered self-launch choices;')
    print('232 retained; 6 NE receipts; 8 literal missing classes;')
    print(prefixes(),'interleaving/boundary profiles; two-sided refund OK')

