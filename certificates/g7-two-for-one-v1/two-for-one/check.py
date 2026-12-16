"""Sharp preparation density on Lee 232. Python standard library."""
from functools import lru_cache
from itertools import product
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



def phase(z):
    return (z[0]-z[1])%12


def pt(z,t):
    return arm(z,lab(z,t))


def sent(z,side):
    p = list(payments(z,side))
    other,c = owner(p[-1])
    partner = arm(other,dict(S='W',W='S',E='N',N='E')[c])
    return p[:-1]+[partner,p[-1]]


def local2(b,w,t,delay=True):
    if delay and 'N' not in w and b=={'S'}:
        return 'N'
    if delay and t in 'EC' and 'S' in b and 'N' in w and 'W' not in b|w:
        return 'W'
    # A white gift before the first local black changes the station's obligations.
    if len(b)==1:
        if 'N' in w and not w.intersection('SE'):
            return 'E' if t=='S' else 'S'
        if 'W' in w and not w.intersection('NE'):
            return 'E' if t=='N' else 'N'
    return local(b,w,t)


def detect(t,b):
    return t in 'SE' or t=='W' and 'S' in b


ACTIVE = (4,5,8,9)


def move(x,B,W):
    z,c = owner(x)
    t = lab(z,c)
    b,w = (frozenset(u for u in ARM if pt(z,u) in color) for color in (B,W))
    y = local2(b,w,t,phase(z) in ACTIVE)
    if y:
        return pt(z,y)
    if detect(t,b):
        for p in sent(z,'P' if c in 'WS' else 'Q'):
            if p not in B and p not in W:
                return p
    return None


@lru_cache(None)
def check_local(delay,b=frozenset(),w=frozenset(),goals=frozenset(),acted=False):
    if not b:
        if 'N' in w:
            goals = goals|{'SE'}
        if 'W' in w:
            goals = goals|{'NE'}
    for e in goals|set(H):
        assert w.intersection(e) or len(set(e)-b)>=2
    for t in set(ARM)-b-w:
        check_local(delay,b,w|{t},goals,acted)
        nb = b|{t}
        y = local2(nb,w,t,delay)
        assert y not in nb|w
        nw = w if not y else w|{y}
        if t=='E' and not nw.intersection('NE'):
            assert not y and detect(t,nb)
        dispatched = acted or bool(t in 'WS' and not y and detect(t,nb))
        if set('WS')<=nb:
            assert dispatched
        check_local(delay,nb,nw,goals,dispatched)


def sources(z,side):
    t = terminal(z,side)
    return sites(z,lab(z,'WS')) if pt(z,'S')==t else {t}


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
        order = sent(z,s)
        for end in sources(other,o):
            assert end in order and set(order[:order.index(end)+1])<=goal,(z,s,other,o,end,order)


def geometry():
    reps = [(i,0) for i in range(12)]
    assert len({(x-2*y)%5 for x,y in ARM.values()})==5
    counts = Counter()
    for z in reps:
        for side in 'PQ':
            for start in sources(z,side):
                for j,p in enumerate(sent(z,side),1):
                    a,b = add(p,start,-1)
                    assert 1<=abs(a)<=4 and a==-b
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

def gap(r,j=0):
    z = r+j,j
    a = arm(z,'N' if r<6 else 'E')
    d = D[2 if r<6 else 3]
    return [add(a,d,k) for k in range(-1,8)]


@lru_cache(None)
def primed(b=frozenset('S'),w=frozenset('N')):
    # A later Black W necessarily sends, even after any external gifts.
    if 'W' in w:
        return
    for x in set(ARM)-b-w:
        primed(b,w|{x})
        nb = b|{x}
        y = local2(nb,w,x,True)
        if x=='W':
            assert y is None and detect(x,nb)
        else:
            primed(nb,w|{y} if y else w)


def sweep():
    primed()
    assert len({(phase(z),c) for r in range(4,10) for z,c in map(owner,gap(r)[1:-1])})==42
    # All possible external White gifts before the first local Black.
    for k in range(32):
        w = {t for j,t in enumerate(ARM) if k>>j&1}
        for t in set(ARM)-w:
            y = local2({t},w,t,True)
            visible = w|{y} if y else w
            assert visible&set('WN')
            if t=='S':
                assert 'N' in visible
    def color(p):
        z,c = owner(p)
        return {'S':'B','N':'W'}.get(lab(z,c),'.') if phase(z) in ACTIVE else '.'
    used = set()
    for i in ACTIVE:
        z = i,0
        x,y = pt(z,'S'),pt(z,'N')
        assert move(x,{x},set())==y
        q = add(z,F,-1 if A(z) else 1)
        side,back = ('P','Q') if A(z) else ('Q','P')
        assert sent(z,side)[0]==pt(q,'E')
        assert sent(q,back)[0]==pt(z,'W')
        assert sources(q,back)=={pt(q,'E')}
        assert phase(q) not in ACTIVE
        guard = sites(q,lab(q,'NE'))|{pt(z,'W')}
        found = {}
        for p,d,k in product(sites(z,ARM),D[2:],range(7)):
            a = add(p,d,-k)
            u,c = owner(a)
            if d==D[2]:
                if c!='N' or phase(u) not in (4,5):
                    continue
            elif c!='E' or phase(u)<6:
                continue
            row = {add(a,d,h) for h in range(7)}
            if y in row:
                found[u] = 'hit'
            elif guard<=row:
                assert all(color(v)=='.' for v in row)
                found[u] = 'safe'
        assert len(found)==2 and set(found.values())=={'hit','safe'}
        assert used.isdisjoint(map(phase,found))
        used.update(map(phase,found))
        print('PASS source',i,[(phase(v),add(v,z,-1),t) for v,t in sorted(found.items())])
    assert used==set(range(4,12))
    maxima = Counter()
    for i,c,d in product(range(12),ARM,D):
        a = arm((i,0),c)
        line = ''.join(color(add(a,d,k)) for k in range(7))
        for t in 'BW':
            maxima[t] = max(maxima[t],len(line)-len(line.lstrip(t)))
    assert maxima=={"B":1,"W":1}
    print('PASS disjoint real omissions: four hit and four left empty; peak runs',dict(maxima))


def incidence():
    # Index every actual omission through each station, not just orbit labels.
    dues = {i:{} for i in range(12)}
    for r in range(4,12):
        row = gap(r)[1:-1]
        groups = {}
        for p in row:
            z,c = owner(p)
            key = r,add(row[0],center(z),-1)
            dues[phase(z)].setdefault(key,set()).add(lab(z,c))
            groups.setdefault(z,set()).add(lab(z,c))
        for z,u in groups.items():
            if len(u)==1:
                assert u<=set('WCN')
                continue
            assert len(u)==2
            for t in u&set('WSE'):
                side = 'P' if lab(z,t) in 'WS' else 'Q'
                for p in sent(z,side):
                    q = owner(p)[0]
                    assert len(groups.get(q,()))<=1
    return dues


def prices(q):
    z,t = q
    i,c = phase(z),lab(z,t)
    if i in (0,1,10,11):
        return dict(E=1,S=1,W=3)[c]
    if i in (2,3,8,9):
        return dict(E=1,S=0,W=2)[c]
    return dict(E=1,N=2,S=1,W=1)[c]


def choices(b,w,x):
    # Lower bound even with extra freedom at C and on gift activation.
    opts = set()
    if len(b)==1:
        for g,d in [('N','SE'),('W','NE')]:
            if g in w and w.isdisjoint(d):
                opts.update(set(d)-b-w)
    if x=='C' and w.isdisjoint('WN'):
        opts.update(set('WN')-b-w)
    if not opts:
        opts.add(local(b,w,x))
    opts.add(local2(b,w,x,True))
    assert local2(b,w,x,False) in opts
    return opts


@lru_cache(None)
def mark(b,w,u):
    if w&u:
        return True
    if u<=b:
        return False
    for x in u-b-w:
        nb = b|{x}
        def stops(y):
            if len(u)==1 and x=='W' and not y and detect(x,nb):
                return True
            return mark(nb,w|{y} if y else w,u)
        if not any(map(stops,choices(nb,w,x))):
            return False
    return True


def ledger(i,dues,allowed):
    z = (i,0)
    @lru_cache(None)
    def walk(b,w,net):
        # Net = 2 per Black + incoming price - outgoing price
        need = sum(1 for (r,_),u in dues.items()
                   if mark(b,w,frozenset(u)))
        assert net>=need
        for c in set(ARM)-b-w:
            if c in allowed:
                walk(b,w|{c},net+prices((z,lab(z,c))))
            nb = b|{c}
            for y in choices(nb,w,c):
                if y:
                    walk(nb,w|{y},net+2)
                    continue
                walk(nb,w,net+2)
                if detect(c,nb):
                    for p in sent(z,'P' if lab(z,c) in 'WS' else 'Q'):
                        walk(nb,w,net+2-prices(owner(p)))
    walk(frozenset(),frozenset(),0)
    return walk.cache_info().currsize


def price_proof():
    dues = incidence()
    labels = {i:set() for i in range(12)}
    for i,d in product(range(12),'PQ'):
        for point in sent((i,0),d):
            z,c = owner(point)
            labels[phase(z)].add(lab(z,c))
    counts = [ledger(i,dues[i],labels[i]) for i in range(12)]
    
    assert counts==[130,130,119,119,169,169,169,169,119,119,130,130]
    print('PASS station price checks:',counts,'total',sum(counts))
    print('PASS at most two direct-safe omissions per turn; 8/(2*60)=1/15')


if __name__=='__main__':
    check_local(False)
    check_local(True)
    print('PASS local + unrestricted gift arrivals:',check_local.cache_info().currsize)
    geometry()
    sweep()
    price_proof()
