"""Three nested seven-windows: exact strict comparison, unbounded interfaces."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
cache = lru_cache(None)
if not __debug__:
    raise RuntimeError("run without -O")

# a,b,c use bits 0,1,2. Extra bits 3,4 are local to a leaf, never pads.
BASE = {"A": (3,), "B": (10,), "D": (18, 14), "E": (5,), "F": (10, 13)}
G, H = "AB", "DE"
C = ("m", "D", "E")


def terms(n, m):
    """Two orientations of the left and right terminals."""
    L, R = tuple(G), tuple(H)
    for _ in range(n):
        L = tuple(("j", G[i], ("m", L[1-i], C)) for i in range(2))
    for _ in range(m):
        R = tuple(("m", H[i], ("j", R[1-i], "F")) for i in range(2))
    return L, R


def bits(mask):
    while mask:
        yield mask & -mask
        mask &= mask-1


def vertex_set(goals):
    mask = 0
    for g in goals:
        if g >= 0:
            mask |= g
    return mask


def residual(goals, b, w):
    return tuple(sorted({x & ~b for x in goals if not x & w}))


@cache
def white(goals):
    if not goals:
        return True
    if 0 in goals:
        return False
    u = vertex_set(goals)
    return all(any(white(residual(goals,b,w)) for w in bits(u ^ b)) for b in bits(u))


def local_choices(leaf):
    h, arms = leaf
    u = vertex_set(h + arms)
    for b in bits(u):
        if white(residual(h,b,0)):
            continue  # a handoff can retire any untouched gate
        yield tuple((residual(h,b,w), tuple(-1 if a == -1 or a & w else a & ~b
                                             for a in arms)) for w in bits(u ^ b))


def pair(s, t):
    h, a = s
    k, b = t
    return white(h + tuple(x << 5 for x in k) + tuple(
        x | (y << 5) for x,y in zip(a,reversed(b)) if min(x,y) >= 0))


# Opponent tests against the five leaves, their local continuations, and C.
initial = {k: (v,(1,3,7)) for k,v in BASE.items()}
tests = {}


def register(leaf):
    if leaf not in tests:
        tests[leaf] = tuple(local_choices(leaf))
        for row in tests[leaf]:
            for t in row:
                register(t)


for leaf in initial.values():
    register(leaf)
assert len(tests) == 46
order = sorted(tests,key=lambda s: vertex_set(s[0]+s[1]).bit_count())


@cache
def profile(t):
    if isinstance(t,str):
        row = {r:pair(initial[t],r) for r in tests}
        row[C] = profile(C)[initial[t]]
        return row
    op, x, y = t
    # Avoid a circular reference at C: its two children are leaves.
    if t == C:
        left = {r:pair(initial[x],r) for r in tests}
        right = {r:pair(initial[y],r) for r in tests}
    else:
        left, right = profile(x), profile(y)
    def attack(r):
        return (left[r] and right[r]) if op == "j" else (left[r] or right[r])
    row = {}
    for r in order:
        row[r] = (white(r[0]) and attack(r) and
                  all(any(row[s] for s in choices) for choices in tests[r]))
    open_c = row[initial["D"]] or row[initial["E"]]
    row[C] = open_c if t == C else attack(C) and open_c
    return row


def visible(t):
    p = profile(t)
    return "".join("1" if p[x] else "." for x in [*initial.values(),C])


def boundaries():
    snapshots = []
    for n in range(3):
        l, r = terms(n,n)
        u = tuple(("m",x,C) for x in l)
        v = tuple(("j",x,"F") for x in r)
        snapshot = [*l,*u,*r,*v]
        short = [visible(t) for t in snapshot]  # A B D E F C
        assert short[:4] == ["11.111","111.11","111111","111111"]
        assert short[4:] == ([".11..1","1..1.1",".1....","1....."] if not n else
                             ["111..1","11.1.1","11....","11...."])
        snapshots.append([profile(t) for t in snapshot])
    # Future updates depend only on the profile; equality here proves stabilization.
    assert snapshots[1] == snapshots[2]
    print("46 residual probes + C; complete gate profiles stationary from level 1")


def formulas(n,m,i,j):
    p = i != j or n < m
    q = n < m or (n == m and i != j)
    return p,q


def induction():
    # Check a finite partition: zero-boundary flags and comparisons at n-m,
    # n-m+1 and n-m-1. Nothing depends on gaps beyond 2.
    classes = set()
    for n,m,i,j in product(range(4),range(4),range(2),range(2)):
        classes.add((n==0,m==0,min(2,max(-2,n-m))))
        p,q = formulas(n,m,i,j)
        if not n or not m:
            assert p == (i!=j or bool(m))
        else:
            assert p == (i!=j or formulas(n,m-1,i,1-j)[1])
        if not n:
            assert q == (i!=j or bool(m))
        else:
            assert q == ((i!=j or bool(m)) and formulas(n-1,m,1-i,j)[1] and p)
    assert len(classes) == 10
    print("four simultaneous recurrences; all ten boundary/order regimes passed")


# Physical constructor. Nine real cells on y=0 have IDs equal to their x.
# Fresh abstract cells have IDs >= 9. Binary relays merge equal leaves.
def build(n,m,i=0,j=0):
    next_id = 9
    def fresh():
        nonlocal next_id
        next_id += 1
        return next_id-1
    def station(t, core, pads):
        goals, sinks = [], defaultdict(list)
        def put(*points):
            assert len(points) == len(set(points))
            goals.append(frozenset(points))
        def incoming(prefixes):
            z = [fresh() for _ in range(3)]
            for v in z:
                mate = fresh()
                for a in prefixes:
                    put(*a,v,mate)
            return z
        def walk(t, incoming_clause=None):
            if isinstance(t,str):
                sinks[t].append(incoming_clause)
                return
            k = [] if incoming_clause is None else incoming([incoming_clause])
            op, l, r = t
            g,x,y,p,q = [fresh() for _ in range(5)]
            put(*k,g,x,y)
            put(*k,g,x,p)
            put(*k,g,y,q)
            if op=="j":
                put(*k,x,y)
            walk(l,k+[g,x])
            walk(r,k+[g,y])
        walk(t)
        for label,clauses in sinks.items():
            if clauses == [None]:
                key = []
            else:
                while len(clauses)>1:
                    clauses.append(incoming([clauses.pop(),clauses.pop()]))
                key = incoming(clauses)
            ids = list(core) + [fresh(),fresh()]
            for edge in BASE[label]:
                put(*key,*(ids[x.bit_length()-1] for x in bits(edge)))
            for pad in pads:
                put(*key,pad,fresh())
        return goals
    l,r = terms(n,m)
    left = station(l[i],(2,1,0),(3,))
    right = station(r[j],(6,7,8),(4,5))
    windows = [frozenset(range(3-k,10-k)) for k in (1,2,3)]
    return next_id,left,right,windows


def audit_build():
    for n,m,i,j in product((0,1,2,8),(0,1,2,8),range(2),range(2)):
        size,l,r,windows = build(n,m,i,j)
        gates = 3*n+2*m
        assert size <= 21*gates+17 and len(l+r) <= 17*gates+8
        assert set().union(*l).isdisjoint(set().union(*r))
        assert max(map(len,l+r)) <= 7
        assert max(Counter(z for e in l+r for z in e).values()) <= 11
        for k,w in enumerate(windows,1):
            assert w & set(range(4)) == {3,*range(3-k,3)}
            assert w & set(range(4,9)) == {4,5,*range(6,10-k)}
    # Local forcing: when g is Black, only x or y can be paid.
    for h in ((6,10,20),(6,10,20,6)):
        assert [w for w in (0,2,4,8,16) if white(residual(h,0,w))]==[2,4]
    assert all(white(v) for v in BASE.values())
    for x,y in ("AD","BE","DF","EF"):
        assert not pair(initial[x],initial[y])
    assert white(BASE["A"]+(3,)) and all(white(BASE[k]+(7,)) for k in "EF")
    print("physical constructors checked; three literal sevens; internal rank <=7, degree <=11")


if __name__ == "__main__":
    boundaries()
    induction()
    audit_build()
