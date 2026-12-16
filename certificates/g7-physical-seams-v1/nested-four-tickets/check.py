"""Three nested contacts: four tickets are sharp. Python standard library."""
from functools import lru_cache
from itertools import product
from collections import Counter
cache = lru_cache(None)
if not __debug__:
    raise RuntimeError("run without -O")


# Monotone Black scores in 0..3, ordered by the bit mask of Black tickets.
def scores(k):
    v = [(i,) for i in range(4)]
    for _ in range(k):
        v = [a+b for a,b in product(v,repeat=2)
             if all(x<=y for x,y in zip(a,b))]
    return v


def dual(f):
    return tuple(3-x for x in reversed(f))


def digits(s):
    return tuple(map(int,s))


witness = digits("0000000000132233")
extra = digits("0000000001222333")


# Atoms 0..3 have no moves. Other nodes store the two sets of option IDs.
nodes = [((),())]*4
values = [(i,i) for i in range(4)]


@cache
def node(b,w):
    assert b and w
    nodes.append((b,w))
    values.append((max(values[t][1] for t in b),min(values[t][0] for t in w)))
    return len(nodes)-1


@cache
def tree(f):
    if len(f)==1:
        return f[0]
    k = len(f).bit_length()-1
    assert len(f)==1<<k and all(0<=i<=3 for i in f)
    assert all(v<=f[i|(1<<j)] for i,v in enumerate(f) for j in range(k))
    def moves(c):
        return frozenset(tree(tuple(v for i,v in enumerate(f) if (i>>j)&1==c))
                         for j in range(k))
    return node(moves(1),moves(0))


@cache
def ge(g,h):
    if any(x<y for x,y in zip(values[g],values[h])):
        return False
    gb,gw = nodes[g]
    hb,hw = nodes[h]
    for a in gw:
        if not (ge(a,h) or any(ge(a,t) for t in hw)
                or any(ge(u,h) for u in nodes[a][0])):
            return False
    for a in hb:
        if not (ge(g,a) or any(ge(t,a) for t in gb)
                or any(ge(g,u) for u in nodes[a][1])):
            return False
    return True


def eq(g,h):
    return ge(g,h) and ge(h,g)


def antichains(seq):
    for j,t in enumerate(seq):
        yield (t,)
        rest = [u for u in seq[j+1:] if not ge(t,u) and not ge(u,t)]
        for tail in antichains(rest):
            yield (t,)+tail


def closure():
    reps = []
    for f in scores(3)+[witness,extra,dual(extra),dual(witness)]:
        t = tree(f)
        if not any(eq(t,r) for r in reps):
            reps.append(t)
    assert len(reps)==31 and all(any(eq(i,r) for r in reps) for i in range(4))
    opts = list(antichains(reps))
    assert Counter(map(len,opts))=={1:31,2:29,3:1}
    n = passed = 0
    for b,w in product(opts,repeat=2):
        if not all(ge(i,j) for i in b for j in w):
            continue
        n += 1
        t = node(frozenset(b),frozenset(w))
        s,r = values[t]
        if s<r or not all(ge(i,t) for i in b) or not all(ge(t,j) for j in w):
            continue
        assert any(eq(t,q) for q in reps)
        passed += 1
    assert (n,passed)==(1282,448)
    print("31 representatives; 61 antichains;",n,"pairs;",passed,"closed")


# Raw local minimax; no reduction by the comparison above.
def local(left,f):
    n,H = ((6,("23","025","145","0134")) if left else (4,("123",)))
    goals = [sum(1<<int(q) for q in word) for word in H]
    goals += [((1<<(4-z))-1)|(i<<n) for i,z in enumerate(f) if z]
    k = len(f).bit_length()-1
    def moves(m):
        while m:
            yield m&-m
            m &= m-1
    @cache
    def white(b,w):
        free = ((1<<(n+k))-1) ^ (b|w)
        for v in moves(free):
            a = b|v
            if any(a&h==h for h in goals):
                return False
            if not any(white(a,w|u) for u in moves(free^v)) and not white(a,w):
                return False
        return True
    return white(0,0)


def sharp():
    x,y = (2,1,0,-1,-2,-3), (6,7,8,9)
    pads = {3,4,5}
    for j in range(3):
        assert set(x[:j+1])|pads|set(y[:3-j])==set(range(2-j,9-j))
    for k,n in enumerate((4,10,50,887)):
        v = scores(k)
        assert len(v)==n
        L = {f for f in v if local(True,f)}
        R = {f for f in v if local(False,dual(f))}
        assert (len(L),len(R))==[(1,3),(2,8),(8,42),(112,775)][k] and not L&R
        print("k",k,"scores",n,"left",len(L),"right",len(R),"joint 0")
    assert local(True,witness) and local(False,dual(witness))
    print("four-ticket joint witness passed")


if __name__=="__main__":
    closure()
    sharp()
