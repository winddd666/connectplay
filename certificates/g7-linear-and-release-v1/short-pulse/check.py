"""A board-only, radius-three rule. Python standard library."""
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


def reply(move,black,white):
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
        for p in payments(z,side):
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
        order = list(payments(z,s))
        assert end in order and set(order[:order.index(end)+1])<=goal


def geometry():
    reps = [(i,0) for i in range(12)]
    assert len({(x-2*y)%5 for x,y in ARM.values()})==5
    counts = Counter()
    for z in reps:
        for side in 'PQ':
            start = terminal(z,side)
            for j,p in enumerate(payments(z,side),1):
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


def lower():
    x,z = (0,0),(1,-2)
    y,v = add(x,F),add(x,G)
    u = add(v,F,-1)
    seq = [add((1,0),D[3],k) for k in range(7)]
    assert center(z)==seq[3] and pulse(x)==set(seq)-{seq[3]}
    real,b,w = set(),set(),set()
    for q,script in [(x,'WNEC'),(y,'WN'),(z,'WNCE'),(u,'NW'),(v,'ESWC')]:
        assert not real & sites(q,ARM)
        real |= sites(q,ARM)
        for t in range(0,len(script),2):
            a,h = (arm(q,c) for c in script[t:t+2])
            assert a not in b|w and h not in b|w and h!=a
            b.add(a)
            assert any(not sites(q,lab(q,e))&w and sites(q,lab(q,e))-b=={h}
                       for e in H)
            assert reply(a,b,w)==h
            w.add(h)
    assert not w.intersection(seq) and set(seq)-b=={seq[2],seq[5]}
    assert reply(seq[2],b|{seq[2]},w)==seq[5]
    print('PASS 8 forced replies, then a distance-three reply is necessary')


if __name__=='__main__':
    check_local()
    print('PASS local physical colorings including arbitrary gifts:',check_local.cache_info().currsize)
    geometry()
    lower()
