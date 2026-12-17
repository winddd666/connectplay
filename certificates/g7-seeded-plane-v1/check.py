"""Seeded 7-in-a-row: 1/35 spatial handicap, radius four. Python standard library."""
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


def phase(z):
    return (z[0]+2*z[1]) % 7


def A(z):
    assert phase(z)
    return phase(z)%2 == 0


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
    # Phase changes are -1 on F and +1 on G, modulo seven.
    if side=='P':
        x = add(z,F,-1)
        if phase(x) in (2,4,6):
            yield terminal(x,'Q')
        if phase(x) in (0,2,4,6):
            yield terminal(add(add(x,G),F,-1),'Q')
    else:
        v = add(z,F)
        if phase(z) in (2,4,6):
            yield terminal(v,'P')
        x = add(v,G,-1)
        if phase(x) in (0,2,4,6):
            yield terminal(add(x,F),'P')


def reply(move,black,white):
    # White includes the initial seeds.
    z,c = owner(move)
    if not phase(z):
        assert c != 'C'
        mate = arm(z,dict(W='S',S='W',N='E',E='N')[c])
        return mate if mate not in black and mate not in white else None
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
    assert phase(x) in (0,2,4,6)
    v = add(x,G)
    assert phase(v) in (0,1,3,5)
    return (sites(x,'E') | sites(add(x,F),'WS') |
            sites(add(v,F,-1),'NE') | sites(v,'W'))


def verify_prefix(goal,a,b):
    for (z,s),(other,o) in ((a,b),(b,a)):
        assert sites(z,'WS' if s=='P' else 'NE')<=goal
        end = terminal(other,o)
        order = list(payments(z,s))
        assert end in order and set(order[:order.index(end)+1])<=goal



def hard(z):
    return [sites(z,lab(z,h)) for h in H] if phase(z) else [
        sites(z,h) for h in ('C','WS','NE')]


def geometry():
    reps = [(i,0) for i in range(7)]
    assert len({(x-2*y)%5 for x,y in ARM.values()})==5
    counts = Counter()
    for z in reps:
        if phase(z):
            for side in 'PQ':
                start = terminal(z,side)
                for j,p in enumerate(payments(z,side),1):
                    a,b = add(p,start,-1)
                    assert 1 <= abs(a) <= 4 and a==-b
                    counts[j,abs(a)] += 1
        y,v = add(z,F),add(z,G)
        if phase(z) in (2,4,6):
            verify_prefix(ordinary(z),(z,'Q'),(y,'P'))
        if phase(z) in (0,2,4,6):
            verify_prefix(pulse(z),(y,'P'),(add(v,F,-1),'Q'))
    print('PASS ordered targets (priority, distance):',dict(counts))
    count = Counter()
    for z,c,d in product(reps,ARM,range(4)):
        a = arm(z,c)
        assert owner(a)==(z,c)
        win = frozenset(add(a,D[d],k) for k in range(7))
        def hit(q):
            return (any(t<=win for t in hard(q))
                    or phase(q) in (2,4,6) and ordinary(q)<=win
                    or phase(q) in (0,2,4,6) and pulse(q)<=win)
        assert any(hit(owner(p)[0]) for p in win), (z,c,d)
        count[d] += 1
    assert [count[d] for d in range(4)] == [35]*4
    print('PASS 140/140 actual sevens with one White seed per 35 sites')


def lower():
    x = (2,0)
    y,z,v = add(x,F),add(x,(1,-2)),add(x,G)
    u = add(v,F,-1)
    seq = [add(arm(x,'E'),D[3],k) for k in range(7)]
    assert center(z)==seq[3] and pulse(x)==set(seq)-{seq[3]}
    real,b,w = set(),set(),set()
    for q,script in [(x,'WNEC'),(y,'SE'),(z,'WNCE'),(u,'NW'),(v,'ESWC')]:
        assert phase(q) and not real & sites(q,ARM)
        real |= sites(q,ARM)
        for t in range(0,len(script),2):
            a,h = (arm(q,c) for c in script[t:t+2])
            assert a not in b|w and h not in b|w and h!=a
            b.add(a)
            assert any(not e&w and e-b=={h} for e in hard(q))
            assert reply(a,b,w)==h
            w.add(h)
    assert not w.intersection(seq) and set(seq)-b=={seq[1],seq[5]}
    assert reply(seq[1],b|{seq[1]},w)==seq[5]
    print('PASS 8 forced replies, then a distance-four reply is necessary')


if __name__=='__main__':
    check_local()
    print('PASS normal-cross colorings including gifts:',check_local.cache_info().currsize)
    geometry()
    lower()
