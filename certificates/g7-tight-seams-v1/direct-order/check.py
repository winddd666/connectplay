"""Exact direct orders on the Lee 232 with local commitments. Python standard library."""
from functools import lru_cache
from itertools import product, permutations
from collections import Counter

if not __debug__:
    raise SystemExit('Assertions required')

ARM = dict(W=(-1,0), C=(0,0), E=(1,0), N=(0,1), S=(0,-1))
D = ((1,0),(0,1),(1,1),(1,-1))
H = ('WCE','SCN','WN')
R = str.maketrans('WESN','EWNS')
F, G = (1,-1), (2,-4)  # station coordinates


def add(a,b,n=1):
    return a[0]+n*b[0],a[1]+n*b[1]


def A(z):
    return (z[0]-z[1]) % 12 < 6


def lab(z,c):
    return c if A(z) else c.translate(R)


def center(z):
    i,j = z
    return 2*i-j,i+2*j


def sites(z,letters):
    return frozenset(add(center(z),ARM[c]) for c in letters)


def arm(z,c):
    p, = sites(z,c)
    return p


def owner(point):
    # The offsets have different x-2y residues. Return the ACTUAL station.
    for c,(a,b) in ARM.items():
        x,y = add(point,(a,b),-1)
        if (x-2*y)%5==0:
            assert (2*x+y)%5==0
            return ((2*x+y)//5,(2*y-x)//5),c
    raise AssertionError


def local(b,w,move):
    """Normalized A letters, with the current Black move already in b."""
    if not w.intersection('WN'):
        return 'N' if move in 'WE' else 'W'
    needed = set()
    for duty in H[:2]:
        rest = set(duty)-b
        if not w.intersection(duty) and len(rest)==1:
            needed.update(rest)
    assert len(needed)<=1
    return next(iter(needed),None)


@lru_cache(None)
def check_local(b=frozenset(),w=frozenset()):
    # Allow arbitrary extra White gifts, even before local activation.
    for duty in H:
        assert w.intersection(duty) or len(set(duty)-b)>=2
    for x in set(ARM)-b-w:
        check_local(b,w|{x})
        t = b|{x}
        y = local(t,w,x)
        assert y not in t|w
        out = w|{y} if y else w
        if x in 'SE' and not out.intersection('WS' if x=='S' else 'NE'):
            assert y is None
        check_local(t,out)


def terminal(z,side):
    # P=WS, Q=NE, as physical labels.
    return arm(z, ('S' if A(z) else 'W') if side=='P'
               else ('E' if A(z) else 'N'))


def payments(z,side):
    """Order matters: pay the first VACANT point."""
    if side=='P':
        x = add(z,F,-1)
        yield terminal(x,'Q')
        if A(x):
            yield terminal(add(add(x,G),F,-1),'Q')
    else:
        v = add(z,F)
        yield terminal(v,'P')
        if not A(v):
            yield terminal(add(add(v,G,-1),F),'P')


def destinations(z,side,boost=True):
    order = list(payments(z,side))
    if boost and len(order)==1:
        other = owner(order[0])[0]
        order.insert(0,arm(other,'E' if side=='P' else 'W'))
    return order


def basic(move,black,white,boost=True):
    """Physical implementation: one stone or a pass (None)."""
    z,c = owner(move)
    x = lab(z,c)
    b,w = (frozenset(lab(z,i) for i in ARM if arm(z,i) in color)
           for color in (black,white))
    y = local(b,w,x)
    if y:
        return arm(z,lab(z,y))
    if x in 'SE':
        side = 'P' if c in 'WS' else 'Q'
        assert terminal(z,side)==move
        for p in destinations(z,side,boost):
            if p not in black and p not in white:
                return p
    return None


def ordinary(x):
    return sites(x,'NE') | sites(add(x,F),'WS')


def pulse(x):
    assert A(x)
    v = add(x,G)
    assert not A(v)
    return (sites(x,'E') | sites(add(x,F),'WS') |
            sites(add(v,F,-1),'NE') | sites(v,'W'))


def verify_prefix(goal,a,b):
    for (z,s),(other,o) in ((a,b),(b,a)):
        assert sites(z,'WS' if s=='P' else 'NE')<=goal
        end = terminal(other,o)
        order = destinations(z,s)
        assert end in order and set(order[:order.index(end)+1])<=goal


def geometry():
    reps = [(i,0) for i in range(12)]
    assert len({(x-2*y)%5 for x,y in ARM.values()})==5
    counts = Counter()
    for z in reps:
        for side in 'PQ':
            start = terminal(z,side)
            for j,p in enumerate(destinations(z,side),1):
                a,b = add(p,start,-1)
                assert 1<=abs(a)<=3 and a==-b
                counts[j,abs(a)] += 1
        y,v = add(z,F),add(z,G)
        verify_prefix(ordinary(z),(z,'Q'),(y,'P'))
        if A(z):
            u = add(v,F,-1)
            verify_prefix(pulse(z),(y,'P'),(u,'Q'))
    print('PASS ordered targets (priority, distance):',dict(counts))
    miss = set()
    for z,c,d in product(reps,ARM,range(4)):
        a = arm(z,c)
        assert owner(a)==(z,c)
        win = frozenset(add(a,D[d],k) for k in range(7))
        def hit(q):
            return (any(sites(q,lab(q,h))<=win for h in H)
                    or ordinary(q)<=win or A(q) and pulse(q)<=win)
        if not any(hit(owner(p)[0]) for p in win):
            miss.add((d,z[0],c))
    assert miss == {(2,i,'N') for i in (4,5)} | {(3,i,'E') for i in range(6,12)}
    assert [60-sum(m[0]==d for m in miss) for d in range(4)]==[60,60,58,54]
    print('PASS same 232: H,V,NE,SE 60,60,58,54 of 60 each')
    return miss


def phase(z):
    return (z[0]-z[1]) % 12


def pt(z,c):
    """Normalized label to physical point."""
    return arm(z,lab(z,c))


def ne(z,k):
    return add(pt(z,'W'),D[2],k if A(z) else -k)


def future(z):
    return (phase(z)%2==0)==A(z)


def lender(z):
    return owner(ne(z,4 if future(z) else -1))[0]


def guard(z):
    return ne(z,-2 if future(z) else 5)


def borrower(m):
    step = 1 if phase(m)%2 else -1
    sign = 1 if (phase(m)-step)%12<6 else -1
    return add(m,(2,1) if step==sign else (-1,0),-sign)


def peer(z):
    r = phase(z)
    if r in (4,7):
        return lender(z)
    if r in (1,2,3):
        return add(z,(0,1))
    if r in (8,9,10):
        return add(z,(0,-1))
    return None


def idle(m):
    r = phase(m)
    if r in (5,6):
        return borrower(m)
    if r in (0,1,2):
        return add(m,(0,-1))
    if r in (9,10,11):
        return add(m,(0,1))
    return None


def dist(a,b):
    return max(abs(i-j) for i,j in zip(a,b))


def closed(z,white):
    return all(white & sites(z,lab(z,h)) for h in H)


def leased(z,white):
    return center(z) in white and not white & sites(z,lab(z,'WN'))


def reply(move,black,white):
    """Black's move is already in black. Return the physical reply or None."""
    z,c = owner(move)
    x = lab(z,c)
    b,w = (frozenset(i for i in ARM if pt(z,i) in color)
           for color in (black,white))

    def vacant(p):
        return p not in black and p not in white

    if x=='C':
        u = borrower(z)
        if leased(u,white):
            assert closed(z,white) and vacant(pt(u,'W'))
            return pt(u,'W')
        t = idle(z)
        if t is not None and closed(z,white):
            p = pt(t,'N')
            return p if vacant(p) else None

    if x=='N':
        m = peer(z)
        if m is not None and closed(z,white) and closed(m,white):
            return center(m) if vacant(center(m)) else None
        if len(b)==1 and not w:
            m = lender(z)
            if guard(z) in white and vacant(center(m)) and closed(m,white):
                return center(z)

    if leased(z,white):
        if x=='W':
            p = center(lender(z))
            assert p not in black
            return p if p not in white else None
        assert x in 'SE'
    else:
        y = local(b,w,x)
        if y:
            return pt(z,y)
    if x in 'SE':
        side = 'P' if c in 'WS' else 'Q'
        for p in destinations(z,side):
            if vacant(p):
                return p
    return None


def check_maps():
    dists = Counter()
    for r in range(12):
        z = (r,0)
        m = lender(z)
        assert borrower(m)==z and lender(borrower(z))==z
        assert phase(m)==(r+(1 if r%2==0 else -1))%12
        assert center(m)==ne(z,4 if future(z) else -1)
        # Every old window using a corner contains a guarantee.
        for a in range(-5,1):
            win = {ne(z,k) for k in range(a,a+7)}
            assert {guard(z),center(m)} & win
        # Probe sets for every exceptional branch. Remaining reads have
        # radius two within the station or three along the ordered lists.
        n = pt(z,'N')
        assert dist(n,guard(z))<=4
        assert all(dist(n,p)<=4 for p in sites(m,ARM))
        assert all(dist(center(m),p)<=4 for p in sites(z,lab(z,'WNC')))
        assert dist(pt(z,'W'),center(m))<=4
        dists[dist(pt(z,'W'),center(m))] += 1
        t = idle(z)
        if t is not None:
            assert peer(t)==z
        h = peer(z)
        if h is not None:
            assert idle(h)==z
            assert all(dist(n,p)<=4 for p in sites(h,ARM))
            assert dist(center(h),n)<=4
    print('PASS inverse maps, 72 corner parent checks, radius four:',dict(dists))


def gift(z,endpoint):
    """Two Black moves to obtain a White terminal at z in the scripts."""
    target = pt(z,endpoint)
    assert endpoint in 'SE'
    if owner(target)[1] in 'WS':
        p,side = add(z,F,-1),'Q'
    else:
        p,side = add(z,F),'P'
    e = terminal(p,side)
    h, = sites(p,'WS' if side=='P' else 'NE')-{e}
    assert next(payments(p,side))==target
    return h,e


def unlock(z):
    assert A(z)
    m = lender(z)
    q,c = owner(guard(z))
    t = lab(q,c)
    seq = list(gift(q,t)) if t in 'SE' else [pt(q,'N')]
    seq += [pt(m,'W'),*gift(m,'E')]
    ks = (-1,2,3,5) if future(z) else (-2,2,3,4)
    return seq + [ne(z,k) for k in ks] + [pt(z,'N'),pt(z,'W')]


def flip(z):
    return add((11,0),z,-1)


def mirror(p):
    return add(center((11,0)),p,-1)


def replay(policy,seq,finish=None):
    black,white,log = set(),set(),[]
    for j,x in enumerate(seq):
        assert x not in black and x not in white
        black.add(x)
        wins = {frozenset(add(x,d,k) for k in range(a,a+7))
                for d in D for a in range(-6,1)}
        actual = {win for win in wins if win<=black}
        if finish is not None and j==len(seq)-1:
            assert actual=={frozenset(finish)}
            break
        assert not actual
        y = policy(x,black,white)
        if y is not None:
            assert y not in black and y not in white and dist(x,y)<=4
            white.add(y)
        log.append(y)
    return black,white,log


def no_pairs():
    # Different stations cannot interfere at the first White move.
    lengths = Counter()
    for r in range(12):
        z = (r,0)
        for x in ARM:
            first = pt(z,x)
            y = reply(first,{first},set())
            assert owner(y)[0]==z
            for other in ARM:
                if x==other or {x,other}=={'W','N'}:
                    continue
                second = pt(z,other)
                assert y!=second or reply(second,{second},set())!=first
        seq = unlock(z) if A(z) else list(map(mirror,unlock(flip(z))))
        black,white,log = replay(reply,seq)
        assert log[-2:]==[center(z),center(lender(z))]
        assert {pt(z,'N'),pt(z,'W')}<=black
        k = -1 if future(z) else -2
        line = {ne(z,i) for i in range(k,k+7)}
        assert line-black=={log[-1]}
        lengths[len(seq)] += 1
    print('PASS every two sites can both be Black; corner witness lengths:',dict(lengths))


def setup(t):
    m = peer(t)
    u = borrower(m)
    seq = [center(t),*gift(t,'S'),pt(m,'N'),*gift(m,'S')]
    if u!=t:
        seq.append(pt(u,'W'))
    return seq


def original(x,b,w):
    return basic(x,b,w,False)


def conditionals(miss):
    seen = set()
    for r in (4,6,7,8):
        x = (r,0)
        d = 2 if r==4 else 3
        a = arm(x,'N' if d==2 else 'E')
        w = [add(a,D[d],k) for k in range(-1,8)]
        t = x if d==2 else add(x,F)
        v = setup(t)
        for turn in range(2):
            if turn:
                t,v,w = flip(t),list(map(mirror,v)),list(map(mirror,w))
            zz,c = owner(w[-2 if turn else 1])
            seen.add((d,phase(zz),c))
            line = w[1:-1]
            m = peer(t)
            u = borrower(m)
            p,q = pt(t,'N'),center(m)
            assert p in line and q in line
            b,h,log = replay(reply,v)
            assert replay(original,v)==(b,h,log)
            assert len(v)==(6 if d==2 else 7)
            assert not b.intersection(w) and not h.intersection(line)
            assert closed(t,h) and closed(m,h) and h & sites(u,lab(u,'WN'))
            assert reply(p,b|{p},h)==q and reply(q,b|{q},h)==p
            old = '0123546' if r in (6,7) else '0123456'
            replay(original,v+[line[int(i)] for i in old],line)
    assert seen==miss
    print('PASS 8 common prefixes with fresh protected holes, 8 old losses')



def region(support):
    return frozenset().union(*(sites(z,ARM) for z in support))


def audit_loans(parts,d):
    # Over-approximate earlier White moves. Every other group may
    # already have used all its possible replies, even if not started.
    for i,(support,_,scripts) in enumerate(parts):
        others = [s for j,(_,dom,_) in enumerate(parts) if j!=i for s in dom]
        for script in scripts:
            seen = set()
            domains = others[:]
            for x,y in script:
                z = owner(x)[0]
                assert z in support
                if z not in seen and x in angle(z):
                    w = arm(z,lab(z,'W'))
                    sign = 1 if A(z) else -1
                    for m,g in ((4,-2),(-1,5)):
                        donor = owner(step(w,2,m*sign))[0]
                        assert center(donor)==step(w,2,m*sign)
                        guard = step(w,2,g*sign)
                        def can(spot,k):
                            if k is None:
                                # The challenged White reply was
                                # outside this group's support.
                                return owner(spot)[0] not in support
                            return spot in k
                        payer = {j for j,k in enumerate(domains)
                                 if any(can(p,k) for p in sites(donor,ARM))}
                        for j,k in enumerate(domains):
                            if can(guard,k):
                                assert len(payer-{j})<(2 if d==2 else 1)
                seen.add(z)
                if y is not None:
                    assert owner(y)[0] in support
                    domains.append({y})
                else:
                    domains.append(None)

def step(p,d,k):
    return add(p,D[d],k)


def segment(p,d,k):
    return frozenset(step(p,d,j) for j in range(k,k+7))


def tloc(z):
    return tuple(sites(z,lab(z,a)) for a in H)


def stations(points):
    return {owner(p)[0] for p in points}


def actual(win,miss):
    # Verify an axis or diagonal is a complete credited seven.
    for d in range(4):
        p = min(win)
        if win==segment(p,d,0):
            z,c = owner(p)
            assert (d,(z[0]-z[1])%12,c) not in miss
            return
    raise AssertionError


def angle(z):
    return tloc(z)[2]


def force(b,w,x,y,script):
    script.append((x,y))
    assert x not in b|w and y not in b|w and x!=y
    b = b|{x}
    assert any(e-b=={y} and not e&w for e in tloc(owner(x)[0]))
    return b,w|{y}


def fork(b,w,a,c):
    x,y = a-b,c-b
    assert not (a|c)&w
    assert len(x)==len(y)==2 and len(x&y)==1


def single(x):
    # Any single requested point is chargeable via the local angle
    # and, if necessary, one of the two triples.
    z,t = owner(x)
    t = lab(z,t)
    script = dict(W='WN', N='NW', C='WNCE', S='NWSC', E='WNEC')[t]
    return [arm(z,c) for c in lab(z,script)]


def charge(b,w,x,script):
    seq = single(x)
    for i in range(0,len(seq),2):
        b,w = force(b,w,*seq[i:i+2],script)
    assert x in b
    return b,w


def se_side(L,miss):
    # L in outside-to-middle order, mirrored on the right.
    x,y = owner(L[0])[0],owner(L[1])[0]
    assert owner(L[2])[0]==y
    non, = {L[1],L[2]} & angle(y)
    term, = {L[1],L[2]}-{non}
    script = []
    b,w = set(),set()
    for a in (L[0],non):
        z = owner(a)[0]
        mate, = angle(z)-{a}
        b,w = force(b,w,a,mate,script)
    assert term not in b|w
    b.add(term)
    script.append((term,None))
    u,v = (1,-1) if L[0]<L[1] else (-1,1)
    a,c = (frozenset(add(L[0],(u,v),j) for j in range(k,k+7))
           for k in (-4,-8))
    actual(a,miss)
    actual(c,miss)
    support = stations(a|c)
    # A reply outside these stations cannot prevent this fork.
    for z in sorted(support-{x,y}):
        goal = sites(z,ARM) & (a|c)
        if len(goal)==1:
            t, = goal
        else:
            assert len(goal)==2
            t, = goal & angle(z)
        b,w = charge(b,w,t,script)
    assert stations(b|w)<=support
    fork(b,w,a,c)
    assert not w.intersection(L)
    domains = [{v} for k,v in script[:2]] + [region(support)]
    reverse = [script[1],script[0],*script[2:]]
    return (support,domains,[script,reverse]),term,len(b)-3+2


def ne_side(z,miss):
    # In normalized coordinates S,E are the two points of L here.
    support = {z,add(z,(-2,-1),1 if A(z) else -1)}
    scripts = []
    bound = 0
    for first,second in permutations(sites(z,lab(z,'SE'))):
        a = next(e for e in tloc(z)[:2] if first in e)
        fork({first},set(),a,angle(z))
        # Thus White must play on one of W,N,C (normalized).
        for y in (a|angle(z))-{first}:
            # Suppose Black took the second arm and White did
            # not touch the support of the following attack.
            script = [(first,y),(second,None)]
            b,w = {first,second},{y}
            n,u = (arm(z,lab(z,t)) for t in 'NW')
            if y==n:
                b,w = force(b,w,u,center(z),script)
            elif y==u:
                b,w = force(b,w,n,center(z),script)
            else:
                assert y==center(z)
                b,w = force(b,w,n,u,script)
            if sites(z,'NE')<=b:
                q,p,j = z,add(z,F),-1
                other = p
            else:
                assert sites(z,'WS')<=b
                q,p,j = add(z,F,-1),z,-2
                other = q
            a = segment(arm(q,'N'),3,j)
            actual(a,miss)
            for s in stations(a)-{z,other}:
                t, = sites(s,ARM)&a
                b,w = charge(b,w,t,script)
            fork(b,w,a,angle(other))
            hub, = a & angle(other)
            scripts.append(script+[(hub,None)])
            assert stations(b|w)<=stations(a)
            support |= stations(a)
            bound = max(bound,len(b)-2+2)
    domains = [sites(z,lab(z,'WNC')),region(support)]
    return (support,domains,scripts),bound


def lower(L,d,miss):
    m = owner(L[3])[0]
    assert center(m)==L[3]
    # C first, White elsewhere: two overlapping residual pairs.
    fork({L[3]},set(),tloc(m)[0],angle(m))
    parts = [({m},[sites(m,ARM)],[])]
    times = []
    if d==3:
        a,p,t = se_side(L,miss)
        b,q,s = se_side(L[::-1],miss)
        parts += [a,b]
        times += [t,s]
        def forced(order):
            return all(max(order.index(c) for c in group)==order.index(end)
                       for group,end in ((L[:3],p),(L[4:],q)))
    else:
        for x in (L[0],L[6]):
            z = owner(x)[0]
            assert x in angle(z)
            mate, = angle(z)-{x}
            parts.append(({z},[{mate}],[[(x,mate)]]))
        for i in (1,4):
            z = owner(L[i])[0]
            assert set(L[i:i+2])==sites(z,lab(z,'SE'))
            support,t = ne_side(z,miss)
            parts.append(support)
            times.append(t)
        def forced(order):
            return True
    supports = [a for a,_,_ in parts]
    assert sum(map(len,supports))==len(set.union(*supports))
    audit_loans(parts,d)
    return forced,max(times),sum(map(len,supports))


def direct(L,policy):
    @lru_cache(None)
    def dfs(b,w,free):
        if len(free)==1:
            return {(next(iter(free)),)}
        lost = set()
        for x in free:
            nb = b|{x}
            y = policy(x,nb,w)
            if y in free:
                continue
            nw = w if y is None else w|{y}
            for seq in dfs(nb,nw,free-{x}):
                lost.add((x,)+seq)
        return lost
    return dfs(frozenset(),frozenset(),frozenset(L))


if __name__=='__main__':
    check_local()
    miss = geometry()
    check_maps()
    no_pairs()
    conditionals(miss)
    for d,r,c in sorted(miss):
        L = [step(arm((r,0),c),d,i) for i in range(7)]
        forced,horizon,size = lower(L,d,miss)
        ref = direct(L,original)
        unavoidable = {t for t in permutations(L) if forced(t)}
        assert direct(L,reply)==direct(L,basic)==unavoidable<=ref
        assert (len(ref),len(unavoidable))==((5040,5040) if d==2 else (1260,560))
        print('PASS',d,r,c,'orders',len(ref),'->',len(unavoidable),
              'fork horizon',horizon,'stations',size)
