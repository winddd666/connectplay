"""Complete physical seven-window tests, finite perfect-code classification."""
from itertools import product

if not __debug__:
    raise SystemExit("Please run without -O")

OFF = dict(C=(0,0), W=(-1,0), E=(1,0), N=(0,1), S=(0,-1))
# All shifts in this file except K are PHYSICAL.
F,G=(3,-1),(8,-6)
D=((1,0),(0,1),(1,1),(1,-1))


def add(a,b,k=1):
    return a[0]+k*b[0],a[1]+k*b[1]


def site(x,c):
    return add(x,OFF[c])


def part(x,s):
    return frozenset(site(x,c) for c in s)


def owner(p):
    z, = (add(p,e,-1) for e in OFF.values()
          if (p[0]-e[0]-2*(p[1]-e[1]))%5==0)
    return z


def cells(x):
    v=add(x,G)
    return x,add(x,F),add(x,(4,-3)),add(v,F,-1),v


def ordinary(x):
    return part(x,'NE') | part(add(x,F),'WS')


def pulse(x):
    a,y,_,u,v=cells(x)
    return part(a,'E') | part(y,'WS') | part(u,'NE') | part(v,'W')


def hit(w,letter):
    for x in {owner(p) for p in w}:
        if part(x,'WCE')<=w or part(x,'SCN')<=w:
            return True
        if ordinary(x)<=w:
            return True
        if part(x,'C')<=w and letter(x)=='Z':
            return True
        for s,t in [('WN','A'),('SE','B'),('WS','Z'),('NE','Z')]:
            if part(x,s)<=w and letter(x)==t:
                return True
        if pulse(x)<=w and letter(x)!='B' and letter(add(x,G))!='A':
            return True
    return False


def true7(p,d):
    return frozenset(add(p,d,k) for k in range(7))


def rows():
    fragments=set()
    for q in product(('ZBABA','ZBABABA'),repeat=3):
        s=''.join(q)
        fragments.update(s[k:k+7] for k in range(len(s)-6))
    def letter(z):
        # No row outside the tested strip is consulted.
        assert 0<=z[1]<7
        return seq[z[1]]
    for seq in fragments:
        for a in range(5):
            assert hit(true7((a,0),D[2]),letter)
            assert hit(true7((a,6),D[3]),letter)
    for a in range(5):
        for d in D[:2]:
            w=true7((a,0),d)
            assert any(part(owner(p),'WCE' if d==D[0] else 'SCN')<=w for p in w)
    allowed=set()
    for w in product('ABZ',repeat=7):
        seq=''.join(w)
        if 'ZZ' in seq:
            continue
        if all(hit(true7((a,y),d),letter)
               for a in range(5) for y,d in [(0,D[2]),(6,D[3])]):
            allowed.add(seq)
    while True:
        pre={s[:6] for s in allowed}
        post={s[1:] for s in allowed}
        keep={s for s in allowed if s[1:] in pre and s[:6] in post}
        if keep==allowed:
            break
        allowed=keep
    assert allowed==fragments and len(fragments)==9
    assert all('Z' in s for s in allowed)
    assert {s for s in allowed if s[0]=='Z'}=={'ZBABABA','ZBABAZB'}
    print('PASS arbitrary 5/7 joins: nine words, exhaustive for isolated rows')


def necessary():
    x,y,m,u,v=cells((0,0))
    w=true7(site(x,'E'),D[3])
    assert pulse(x)==w-{m}
    assert sorted({owner(p) for p in w})==sorted((x,y,m,u,v))
    for seq in product('ABZ',repeat=5):
        colors=dict(zip((x,y,m,u,v),seq))
        actual=hit(w,colors.__getitem__)
        required='Z' in seq[1:4] or seq[0]!='B' and seq[-1]!='A'
        assert actual==required
    print('PASS all 243 configurations of the critical SE seven')


# Only here use station coordinates (i,k)=(i,j+2i), reduced modulo seven.
K={(0,0)} | set(product((-1,1),(-1,0,1)))
TORUS=set(product(range(7),repeat=2))


def box(p):
    i,k=p
    return {((i+a)%7,(k+b)%7) for a,b in K}


def fill(free):
    if not free:
        yield frozenset()
        return
    for p in box(min(free)):  # K=-K
        if box(p)<=free:
            for tail in fill(free-box(p)):
                yield tail | {p}


def phase(tiling,z):
    x,y=z
    assert (x-2*y)%5==0
    a,b=(2*x+y)//5,(2*y-x)//5
    i,k=a%7,(b+2*a)%7
    (u,_),=box((i,k)) & tiling
    return {0:'Z',1:'A',6:'B'}[(i-u)%7]


def rigidity():
    solutions={t|{(0,0)} for t in fill(TORUS-box((0,0)))}
    plus,minus=({(i,h*i%7) for i in range(7)} for h in (2,-2))
    assert solutions=={frozenset(plus),frozenset(minus)}
    assert not hit(true7((-3,6),D[2]),lambda z:phase(plus,z))
    for i,j in TORUS:
        z=(2*i-j,i+2*j)
        assert phase(minus,z)=='ZBABABA'[z[1]%7]
    print('PASS two normalized perfect codes; incident NE seven rules one out')


if __name__=='__main__':
    rows()
    necessary()
    rigidity()
