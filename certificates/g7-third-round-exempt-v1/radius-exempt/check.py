"""Exempt-cross footprint: 38/455 generally, sharp 1/9 at radius three."""
from itertools import combinations, product
from collections import Counter
from functools import lru_cache

if not __debug__:
    raise SystemExit("Assertions required")

# Analysis coordinates u=i, v=j+2i. A center is (4u-v,2v-3u).
ARM = {"W":-1,"E":1,"N":1j,"S":-1j,"C":0}
DUTY = {"A":("WCE","SCN","WN"), "B":("WCE","SCN","SE")}
D = {(u,v) for u in range(-2,3) for v in range(-2,3) if abs(u)+abs(v)<=2}
T = {(0,1),(0,2),(1,-1),(1,0),(1,1),(2,0)}
TESTS = [
    (-4,-1), (-3,-2),(-3,-1),(-3,0),
    (-2,-3),(-2,-2),(-2,-1),(-2,1),
    (-1,-3),(-1,-1),(-1,0),(-1,1),(-1,2),
    (0,-5),(0,-4),(0,-3),(0,-2),(0,-1),(0,0),(0,1),(0,2),(0,4),(0,5),
    (1,0),(1,1),(1,2),(1,3),(1,4), (2,-1),(2,0),(2,2),
    (3,0),(3,2), (4,0),(4,1),
]

# Literal physical starts (x,y,slope), increasing x.
PAIRS = [
    ((0,-1,-1),(3,-4,-1)), ((0,-1,-1),(-2,1,-1)),
    ((1,0,-1),(2,-7,1)), ((0,-1,-1),(-1,-8,1)),
    ((0,-1,-1),(2,-7,1)), ((0,1,1),(3,6,-1)),
]


def add(p,q):
    return p[0]+q[0],p[1]+q[1]


def minus(p):
    return -p[0],-p[1]


def sites(z,word):
    u,v = z
    c = (4*u-v)+(2*v-3*u)*1j
    return {c+ARM[q] for q in word}


def split(x,y,s):
    g = {}
    for j in range(7):
        p = (x+j)+(y+s*j)*1j
        c, = [p-a for a in ARM.values() if ((p-a).real-2*(p-a).imag)%5==0]
        # Inverse of the center map, determinant 5.
        z = int((2*c.real+c.imag)/5),int((3*c.real+4*c.imag)/5)
        assert p in sites(z,ARM)
        g.setdefault(z,set()).add(p)
    return g


def cost(z,h,left,right,keep=None):
    guards = [sites(z,g) for g in DUTY[h]]
    def walk(b,w):
        if (len(left-b)==len(left)//2 and len(right-b)==len(right)//2
                and len((left|right)-b)<=1
                and (keep is None or (left|right)-b<=keep)):
            yield len(b)
        for x in sites(z,ARM)-b-w:
            b1 = b | {x}
            for g in guards:
                q = g-b1
                if len(q)==1 and not w&g and not q&(left|right):
                    yield from walk(b1,w|q)
    return min(walk(set(),set()),default=None)


def forbid(first,second):
    a,b = split(*first),split(*second)
    assert all(1<=len(g)<=2 for x in (a,b) for g in x.values())
    u,v = [{z for z,g in x.items() if len(g)==2} for x in (a,b)]
    assert len(u)==len(v)==2 and len(u&v)==1
    demand = {}
    rounds = 2
    for z in sorted(a.keys() | b.keys()):
        t = {h:cost(z,h,a.get(z,set()),b.get(z,set())) for h in "AB"}
        names = "".join(h for h in "AB" if t[h] is not None)
        assert names
        demand[z] = names if len(names)==1 else "."
        rounds += max(t[h] for h in names)
    return demand,rounds


def patterns():
    q = [forbid(*pair) for pair in PAIRS]
    rows = [r for r,n in q]
    # One pattern forces the covering diamond, even on its own with its turn.
    b, = [p for p,h in rows[0].items() if h=="B"]
    assert rows[0]=={b:"B",**{add(b,t):"." for t in T}}
    assert D=={(0,0)} | T | {minus(t) for t in T}
    assert [n for r,n in q] == [13,11,19,19,19,19]
    print("Physical pairs:",len(rows),"worst Black count",max(n for r,n in q))
    return rows + [{minus(p):h.translate(str.maketrans("AB","BA"))
                    for p,h in r.items()} for r in rows]


def audit():
    assert len(set(TESTS))==len(TESTS)==35
    covers = [{add(p,t) for t in D} for p in TESTS]
    xy = sorted(set.union(*covers))
    index = {p:1<<i for i,p in enumerate(xy)}
    all_sites = (1<<len(xy))-1
    clauses = set()
    for r in patterns():
        base = min(r)
        for v in xy:
            offset = add(v,minus(base))
            labels = {add(p,offset):c for p,c in r.items()}
            if labels.keys() <= index.keys():
                a,b,full = [sum(index[p] for p,t in labels.items() if t in kinds)
                            for kinds in ("A","B","AB.")]
                clauses.add((full,a,b))
    clauses = sorted(clauses,key=lambda t:(t[1]|t[2]).bit_count())

    @lru_cache(None)
    def conflict(possible):
        # Treat *every* possibly exempt site as exempt. Fewer real exemptions
        # can only add active forbidden patterns. Propagate on remaining sites.
        use = [(a,b) for full,a,b in clauses if not possible & full]
        A = B = 0
        while True:
            old = A,B
            for a,b in use:
                if B&a or A&b:
                    continue
                missing = (a|b) & ~(A|B)
                if not missing:
                    return True
                if missing & (missing-1):
                    continue
                if missing & a:
                    B |= missing
                else:
                    A |= missing
            if (A,B)==old:
                return False

    G = [sum(index[p] for p in row) for row in covers]
    col = [sum(1<<i for i,g in enumerate(G) if g&index[p]) for p in xy]
    count = 0

    def exact(unsolved,free,used):
        nonlocal count
        count += 1
        if conflict(free|used):
            return
        assert unsolved, "a non-refuted cover remains"
        # Pick a diamond with fewest remaining choices for its unique exempt site.
        q = unsolved
        choices = all_sites
        while q:
            bit = q & -q
            q ^= bit
            options = G[bit.bit_length()-1] & free
            if options.bit_count()<choices.bit_count():
                choices = options
        while choices:
            s = choices & -choices
            choices ^= s
            paid = col[s.bit_length()-1] & unsolved
            assert paid
            mask = paid
            left = free
            while mask:
                bit = mask & -mask
                mask ^= bit
                left &= ~G[bit.bit_length()-1]
            exact(unsolved ^ paid,left,used|s)

    for i,j in combinations(range(35),2):
        exact(((1<<35)-1) ^ (1<<i) ^ (1<<j),all_sites,0)
    print("Area:",len(xy),"clauses:",len(clauses),"search nodes:",count,
          "distinct exemption masks:",conflict.cache_info().currsize)
    print("PASS: at least three multiply covered diamonds per 35 starts.")



def long_forbid():
    g = split(-4,5,-1)
    keep = {-3+4j,1+0j}    # indices 1 and 5
    assert keep <= set.union(*g.values())
    r = {}
    rounds = 2
    for z,f in g.items():
        t = {h:cost(z,h,f,f,keep) for h in "AB"}
        names = "".join(h for h in "AB" if t[h] is not None)
        assert names
        r[z] = names if len(names)==1 else "."
        rounds += max(t[h] for h in names)
    assert r=={(0,0):"A",(0,2):"B",(0,1):".",(1,1):".",(-1,1):"."}
    assert rounds <= 13
    print("R3 long pair worst Black count",rounds)
    return r


def dual():
    # Entries not listed are zero. In both shapes rows are read left to
    # right, from the bottom row to the top.
    U = {**dict.fromkeys("""AAAABF AAABBF AABABF AABBBF ABABBF ABBBBF ABFBBF BAAABF
        BAABBF BABABF BABBBF BBAABF BBABBF BBBABF BBBBBF BBFABA
        BBFABB BBFABF BBFBBF""".split(),1),
         **dict.fromkeys("""AABFAA BABFAA FAAAAA FAAAAB FAAABA FAAABB FAABAA FAABAB
        FAABBA FAABBB FAAFAA FAAFAB FABAAA FABABA FABABB FABBAA
        FABBBA FABBBB FABFAA""".split(),-1)}
    W = {**dict.fromkeys("""AAAAAB BAAAAB BAAABB BAABBB BABAAB BABABB BABBAB BABBBB
        BBAAAB BBAABB BBABBB BBBAAB BBBABB BBBBAB BBBBBB""".split(),1),
         **dict.fromkeys("""AAAAAA AAAABA AAABAA AAABBA AABAAA AABABA AABBAA AABBBA
        ABAAAA ABAABA ABBAAA ABBABA ABBBAA ABBBBA ABBBBB""".split(),-1)}
    rows = []
    for pair in PAIRS[:2]:
        g,n = forbid(*pair)
        assert n <= 13
        rows.extend([g,{minus(p):h.translate(str.maketrans("AB","BA"))
                        for p,h in g.items()}])
    rows.append(long_forbid())
    banned = []
    for g in rows:
        # Sheared stations (u,w) = (u,v+u), one 3x3 bounding box.
        a = min(x for x,y in g)
        b = min(x+y for x,y in g)
        assert max(x for x,y in g)==a+2 and max(x+y for x,y in g)==b+2
        banned.append([(x-a+3*(x+y-b),"AB" if c=="." else c)
                       for (x,y),c in g.items()])
    size = tight = 0
    for w in map("".join,product("ABF",repeat=9)):
        if any(all(w[i] in t for i,t in row) for row in banned):
            continue
        size += 1
        left = w[:2]+w[3:5]+w[6:8]
        right = w[1:3]+w[4:6]+w[7:9]
        flow = U.get(w[:6],0)-U.get(w[3:],0)+W.get(left,0)-W.get(right,0)
        assert flow <= w.count("F")-1,(w,flow)
        tight += flow==w.count("F")-1
    print("R3 check:",len(U)+len(W),"nonzeros;",size,"arcs;",tight,"tight")
    assert size == 18155

# Return to station coordinates (i,j). A full set of translation classes is
# represented by the nine station centers (k,0) and their five cross offsets.
def phase(z):
    return (z[0]-z[1])%9


def label(z):
    return "FBABABABA"[phase(z)]


def cell(z,h):
    i,j = z
    return 2*i-j+(i+2*j)*1j+ARM[h]


def cross(z,word):
    return {cell(z,h) for h in word}


def terminal(z,side):
    return cell(z,{"A":{"P":"S","Q":"E"},"B":{"P":"W","Q":"N"}}[label(z)][side])


def payments(z,side):
    i,j = z
    east = {2,3,4,5,8}
    long = {1,3,4,6}
    late = {1,6}
    if side=="P":
        q = i-1,j+1
        if phase(q) in east:
            yield terminal(q,"Q")
        if phase(z) in long:
            yield terminal((i,j-2),"Q")
        if phase(q) in late:
            yield terminal(q,"Q")
    else:
        p = i,j+2
        if phase(z) in east:
            yield terminal((i+1,j-1),"P")
        if phase(p) in long:
            yield terminal(p,"P")
        if phase(z) in late:
            yield terminal((i+1,j-1),"P")


def reply_a(c,b,w):
    if not w.intersection("WN"):
        return "N" if c in "WE" else "W"
    forced = set()
    for g in DUTY["A"][:2]:
        if not w.intersection(g) and len(set(g)-b)==1:
            forced.update(set(g)-b)
    assert len(forced)<=1
    return next(iter(forced),None)


@lru_cache(None)
def local(b=frozenset(),w=frozenset()):
    # All histories with arbitrary White gifts; B is the half-turn of A.
    assert all(w.intersection(g) or len(set(g)-b)>=2 for g in DUTY["A"])
    for c in ARM.keys()-b-w:
        local(b,w | {c})
        b1 = b | {c}
        y = reply_a(c,b1,w)
        assert y is None or y not in b1 | w
        w1 = w if y is None else w | {y}
        if c in "SE" and not w1.intersection("WS" if c=="S" else "NE"):
            assert y is None
        local(b1,w1)


def construction():
    local()
    ds = Counter()
    for i in range(1,9):
        z = i,0
        for side in "PQ":
            for u in payments(z,side):
                d = u-terminal(z,side)
                r = int(max(abs(d.real),abs(d.imag)))
                assert 1<=r<=3
                ds[r] += 1
    print("Payment distances",sorted(ds.items()))

    def prefix(z,side,stop,win):
        for u in payments(z,side):
            if u not in win:
                return False
            if u==stop:
                return True
        return False

    def guard(win):
        zs = set()
        for p in win:
            c, = [p-a for a in ARM.values() if ((p-a).real-2*(p-a).imag)%5==0]
            z = int((2*c.real+c.imag)/5),int((2*c.imag-c.real)/5)
            assert p in cross(z,ARM)
            zs.add(z)
        for z in zs:
            if label(z)=="F":
                if cross(z,"CWE") & win:
                    return "seed"
            elif any(cross(z,h)<=win for h in DUTY[label(z)]):
                return "duty"
        for name,U,V,shift in [("short","Q","P",(1,-1)),("long","P","Q",(0,-2))]:
            for z in zs:
                v = add(z,shift)
                if not all(label(p)!="F" and cross(p,"NE" if side=="Q" else "WS")<=win
                           for p,side in [(z,U),(v,V)]):
                    continue
                if (prefix(z,U,terminal(v,V),win) and
                    prefix(v,V,terminal(z,U),win)):
                    return name
        raise AssertionError(win)

    for d in [1,1j,1+1j,1-1j]:
        m = Counter()
        for i,h in product(range(9),ARM):
            a = cell((i,0),h)
            m[guard({a+d*t for t in range(7)})] += 1
        assert sum(m.values())==45
        print("Direction",d,"direct",m["seed"]+m["duty"],
              "short",m["short"],"long",m["long"])


if __name__=="__main__":
    audit()
    dual()
    construction()
    print("PASS")

