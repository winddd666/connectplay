"""Pure Python checker for two-layer five-cell cores. No quotient-board identifications."""
if not __debug__:
    raise SystemExit("Assertions required")

A = "WSCNEpqs"
rot = str.maketrans("WESNpq","EWNSqp")
H = ("WCE","SCN","WN","WSp","NEq","Eqs")
D = ((1,0),(0,1),(1,1),(1,-1))
S = ((-1,0),(0,-1),(0,0),(0,1),(1,0))
U,V = (2,1),(-1,2)


def phase(i,j):
    return ((i-j)//2) % 6


def center(i,j):
    return (2*i-j,i+2*j)


def left(i,j):
    return phase(i,j) < 3


def plus(x,u):
    return (x[0]+u[0],x[1]+u[1])


def local(x):
    if x == 'N':
        return 'W',('CS','Eq')       # p,s unused
    if x in 'qs':
        return 'N',('WC','Sp','E'+('s' if x=='q' else 'q'))
    return 'N',tuple(p.replace(x,'W') for p in ('CE','Sp','qs'))


def local_check():
    assert sum(2**-len(t) for t in H[:3]) == 1/2
    assert sum(2**-len(t) for t in H) == 7/8
    for x in A:
        w,pairs = local(x)
        used = x+w+''.join(pairs)
        assert set(used) <= set(A) and len(set(used))==len(used)
        assert w not in 'pqs'
        for t in H:
            assert w in t or any(set(k)<=set(t) for k in pairs)
        assert all(not set(k)<=set('pqs') or k=='qs' for k in pairs)
    assert set(A.translate(rot))==set(A) and A.translate(rot).translate(rot)==A
    assert H[-1].translate(rot)=='Wps'


def mate(i,j,t):
    if t=='q': return (i+1,j-1,'p')
    if t=='p': return (i-1,j+1,'q')
    assert t=='s'
    a = 1 if left(i,j) else -1
    return i+2*a,j-4*a,'s'


def follow(i,j,t):
    """Longest possible pure virtual continuation after a port is selected."""
    path=[]
    while True:
        assert (i,j,t) not in path
        path.append((i,j,t))
        a,b,r = mate(i,j,t)
        assert mate(a,b,r)==(i,j,t)
        c = 'q' if left(a,b) else 'p'
        if r not in (c,'s'):
            return len(path)
        i,j,t = a,b,('s' if r==c else c)
        assert len(path)<=5


def owner(x,y):
    choices=[]
    for t,(a,b) in zip(A,S):
        i,j=2*(x-a)+(y-b),-(x-a)+2*(y-b)
        if i%5==j%5==0:
            choices.append((i//5,j//5,t))
    assert len(choices)==1
    return choices[0]


def line(x,y,d):
    u,v=D[d]
    return frozenset((x+k*u,y+k*v) for k in range(7))


def board(x,y,d):
    return frozenset(owner(a,b) for a,b in line(x,y,d))


def resolves(window,level):
    """Only resolve opposite copies of the same port. No station truncation."""
    stations={(i,j) for i,j,t in window}
    clauses=set()
    for i,j in stations:
        for z in H[:(3,5,6)[level]]:
            if not left(i,j):
                z = z.translate(rot)
            physical = {(i,j,t) for t in z if t in A[:5]}
            if not physical<=window: continue
            ports=frozenset((i,j,t) for t in z if t in 'pqs')
            if not ports: return True
            clauses.add(ports)
    # Local rule: if every physical point of a clause is Black, at least
    # one of the listed ports is White. A forced White port makes its mate
    # Black. A pass is possible only when no such contradiction is found.
    while True:
        forced={next(iter(k)) for k in clauses if len(k)==1}
        if not forced: return False
        black={mate(*a) for a in forced}
        if forced & black: return True
        clauses={k-black for k in clauses if not k&forced}
        if frozenset() in clauses: return True


def main():
    local_check()
    reps=[(i,0) for i in range(12)]  # (i-j) mod 12
    longest=max(follow(i,j,k) for i,j in reps for k in 'pqs')
    assert longest==5
    starts=[plus(center(i,j),u) for i,j in reps for u in S]
    assert len(set(starts))==60
    assert {(i-j)%12 for i,j in reps}==set(range(12))
    # ((1,1),(6,-6)) in station indices is ((1,3),(18,-6)) in real coordinates.
    for x,y in starts:
        for a,b in ((1,1),(6,-6)):
            i,j,t=owner(x,y)
            assert owner(*plus((x,y),center(a,b)))==(i+a,j+b,t)
            assert left(i,j)==left(i+a,j+b)
    assert len({(x-2*y)%5 for x,y in S})==5
    results=[]
    for k in range(3):
        cand=[(x,y,d) for x,y in starts for d in range(4)
              if resolves(board(x,y,d),k)]
        vec=tuple(sum(d==j for x,y,d in cand) for j in range(4))
        assert vec==((60,60,58,0),(60,60,58,48),(60,60,58,54))[k]
        results.append(set(cand))
        print(k,len(cand),vec)
        if k==2:
            for x,y in starts:
                for d in range(4):
                    if (x,y,d) in cand: continue
                    i,j,t=owner(x,y)
                    assert (d,t,(i-j)%12) in {(2,'N',4),(2,'N',5)} | {(3,'E',a) for a in range(6,12)}
    assert results[0]<results[1]<results[2]
    # All-A uses only ordinary pairs p and q; no second-order edge.
    def all_a(x,y,d):
        win=board(x,y,d)
        def hit(i,j,t):
            return all((i,j,ch) in win for ch in t)
        return any(any(hit(i,j,t) for t in H[:3]) or
                   (hit(i,j,'NE') and hit(i+1,j-1,'WS')) for i,j,t in win)
    old={(x,y,d) for x,y in starts for d in range(4) if all_a(x,y,d)}
    assert len(old)==228
    assert len(results[2]-old)==6 and all(d==3 for x,y,d in results[2]-old)
    assert len(old-results[2])==2 and all(d==2 for x,y,d in old-results[2])
    print('PASS: +6 SE, -2 NE vs all-A; maximum port hops',longest)

if __name__=='__main__':
    main()
