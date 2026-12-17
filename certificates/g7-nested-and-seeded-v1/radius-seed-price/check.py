"""Exact seed cost for the A/B/Z contract at radii three and four."""
from collections import Counter
from functools import lru_cache
from itertools import product
from pathlib import Path

if not __debug__:
    raise SystemExit("Assertions required")

ARM = dict(W=(-1,0), N=(0,1), E=(1,0), S=(0,-1), C=(0,0))
DUTY = {"A": ("WCE","SCN","WN"), "B": ("WCE","SCN","SE"), "Z": ("WS","NE")}
TURN = str.maketrans("ABab", "BAba")
O = (0,0)


def add(a,b,k=1):
    return a[0]+k*b[0],a[1]+k*b[1]


def distance(a,b):
    return max(abs(x-y) for x,y in zip(a,b))


def cell(z,h):
    i,j = z
    return add((2*i-j,i+2*j), ARM[h])


def owner(p):
    for h,d in ARM.items():
        x,y = add(p,d,-1)
        if (x-2*y)%5 == 0:
            z = ((2*x+y)//5, (2*y-x)//5)
            assert cell(z,h)==p
            return z,h
    raise AssertionError


def sites(z,hh):
    return frozenset(cell(z,h) for h in hh)


def line(x,y,s):
    return frozenset((x+i,y+i*s) for i in range(7))


# . means ordinary; lower-case a,b also allow Z. Coordinates within rules
# are in stations; each line start and slope are literal physical data.
ALLOW = {".":"AB", "a":"AZ", "b":"BZ", "Z":"Z", "A":"A", "B":"B"}
TRAPS = [
    ({O:"a",(1,0):".",(2,0):"b"}, [line(-1,-2,1)]),
    ({O:"A",(0,1):".",(0,2):"B"}, [line(-4,5,-1)]),
    ({O:"Z",(-1,0):".",(2,1):".",(1,1):"a"}, [line(-2,-1,1)]),
    ({O:"B",(0,1):".",(1,-1):".",(1,-2):".",(1,-3):"."},
     [line(-2,3,-1),line(1,0,-1)]),
    ({O:"B",(1,1):"a",(-1,0):".",(2,1):".",(0,1):".",(0,2):"."},
     [line(-2,-1,1),line(-4,5,-1)]),
    ({O:"A",(2,0):"b",(1,0):".",(0,1):".",(0,2):"."},
     [line(-1,-2,1),line(-4,5,-1)]),
    ({O:"A",(2,0):"b",(1,0):".",(0,-1):".",(0,-2):"."},
     [line(-1,-2,1),line(-2,1,-1)]),
]


def reach(z,t,avoid):
    # All chargeable subsets at one station. Only compulsory White moves;
    # their distance does not matter as we may grant White extra reach.
    goals = [sites(z,w) for w in DUTY[t]]
    pts = sites(z,ARM)
    def grow(b,w):
        if w & avoid:
            return
        yield b
        for p in pts-b-w:
            b1 = b | {p}
            for g in goals:
                if not g & w and len(g-b1)==1:
                    yield from grow(b1,w | (g-b1))
    return set(grow(frozenset(),sites(z,"C") if t=="Z" else frozenset()))


def verify_traps():
    for pattern,goals in TRAPS:
        union = frozenset.union(*goals)
        keys = sorted({owner(p)[0] for p in union})
        assert pattern.keys() <= set(keys)
        table = {}
        for z in keys:
            for t in ALLOW.get(pattern.get(z), "ABZ"):
                ids = sites(z,ARM)
                if len(goals)==1:
                    # Leave only the two prescribed endpoints four apart,
                    # possibly fewer if a seeded station charges both arms.
                    keep = ({p for i,p in enumerate(sorted(union)) if i in (1,5)}
                            if pattern[O]!="Z" else sites((1,1),"SE"))
                    limit = 0 if t=="Z" else 1
                    choices = [b for b in reach(z,t,union)
                               if (union & ids)-b <= keep and len((union & ids)-b)<=limit]
                else:
                    parts = [g & ids for g in goals]
                    choices = [b for b in reach(z,t,union)
                               if all(len(r-b)==len(r)//2 for r in parts)
                               and len((union & ids)-b)<=1]
                table[z,t] = min(choices,key=len)
        count = horizon = 0
        for types in product(*(ALLOW.get(pattern.get(z),"ABZ") for z in keys)):
            b = frozenset.union(*(table[z,t] for z,t in zip(keys,types)))
            if len(goals)==1:
                rest = union-b
                assert len(rest)<=1 or len(rest)==2 and distance(*rest)==4
                if pattern[O]=="a" and any(t=="Z" and z in (O,(2,0))
                                            for z,t in zip(keys,types)):
                    assert len(rest)<=1
                tail = max(1,len(rest))
            else:
                l,r = (g-b for g in goals)
                assert len(l)==len(r)==2 and len(l & r)==1
                tail = 2
            count += 1
            horizon = max(horizon,len(b)+tail)
        print("Trap:",count,"assignments, Black <=",horizon)


# The same two physical scales work with or without a response radius.
MODEL = {3: ("ZZZBABABABABAZBABABABABA",-14), 4: ("ZBABABA",2)}
BAR = ("aa","bb","ZZ","ZB","BA","AZ","AB")


def standard(r,x,y):
    w,beta = MODEL[r]
    return {"".join(w[(k+i+beta*j)%len(w)] for j in range(y) for i in range(x))
            for k in range(len(w))}


def allowed(r,x,y):
    rules = [t for t,g in TRAPS[:5]] if r==3 else [
        {**TRAPS[0][0],O:"Z"}] + [t for t,g in TRAPS[2:]]
    rules += [{(-i,-j):a.translate(TURN) for (i,j),a in t.items()}
              for t in rules]
    forms = [[] for _ in range(y)]
    for rule in rules:
        for u in range(-min(i for i,j in rule),x-max(i for i,j in rule)):
            for v in range(-min(j for i,j in rule),y-max(j for i,j in rule)):
                q = [(v+j,u+i,ALLOW[t]) for (i,j),t in rule.items()]
                forms[max(j for j,i,l in q)].append(q)
    letters = "abZBA" if r==3 else "ABZ"
    rows = ["".join(row) for row in product(letters,repeat=x)
            if r==4 or all(a+b in BAR for a,b in zip(row,row[1:]))]
    def visit(w):
        if len(w)==y:
            yield w
            return
        for row in rows:
            z = w+[row]
            if all(any(z[j][i].upper() not in l for j,i,l in q)
                   for q in forms[len(w)]):
                yield from visit(z)
    yield from visit([])


def potential(edges):
    # Only the common transfer Y is stored. Recover a bounded telescoping
    # potential on each strip graph, and explicitly check every inequality.
    val = {}
    for u,v,c in edges:
        val[u] = val[v] = 0
    for step in range(64):
        changes = 0
        for u,v,c in edges:
            if val[u]>val[v]+c:
                val[u] = val[v]+c
                changes += 1
        if not changes:
            break
    assert all(val[u]-val[v]<=c for u,v,c in edges)
    return len(val),min(val.values()),step


def rigid(g2,g4):
    # All compatible six-high pairs of columns. Build up to width six.
    def cols(w,x):
        return tuple(w[i::x] for i in range(x))
    a = [cols(w,2) for w in g2]
    b = {cols(w,4) for w in g4}
    pair = {(l+s[-1],r+t[-1]) for l,r in a for s,t in a
            if l[1:]==s[:-1] and r[1:]==t[:-1]}
    assert len(pair)==23
    q = pair
    for n in range(3,7):
        p = {u+(t,) for u in q for s,t in pair if u[-1]==s}
        q = {u for u in p if n<4 or
             all(tuple(z[i:i+3] for z in u[-4:]) in b for i in range(4))}
    assert q == {cols(w,6) for w in standard(3,6,6)}
    assert len(q)==len(standard(3,5,6))==len(standard(3,6,5))==24
    assert len(standard(4,4,3))==len(standard(4,3,3))==len(standard(4,4,2))==7
    print("Rigidity: 24/7 distinct phases and overlap restrictions")


def dual(r):
    pairs = BAR if r==3 else tuple(a+b for a,b in product("ABZ",repeat=2))
    values = Path(__file__).with_name("y%d.txt"%r).read_text().split()
    assert len(values)==len(pairs)**3
    Y = {"".join(w):int(v) for w,v in zip(product(pairs,repeat=3),values)}
    g2 = standard(r,2,5)
    g4 = standard(r,4,3)
    if r==3:
        g2.add("ZZABBAABZZ")
        g4.add("ABAZBABAZBAB")
        rigid(g2,g4)
    for x,y,n in [(2,5,9617 if r==3 else 52569),(4,3,1934 if r==3 else 37779)]:
        edges = []
        for w in allowed(r,x,y):
            full = "".join(w)
            fee = Y["".join(a[:2] for a in w[:3])]
            z = int(w[0][0]=="Z")
            if x==2:
                cost = (10*(6*z-1)-int(full not in g2) if r==3 else 128*(7*z-1))
                edges.append((full[:-2],full[2:],cost-fee))
            else:
                left,right = ("".join(a[s:s+3] for a in w) for s in (0,1))
                edges.append((left,right,fee-(1 if r==3 else 8)*int(full not in g4)))
        assert len(edges)==n,len(edges)
        print("Radius",r,"patch",x,y,"arcs",n,"checks",potential(edges))



# The paired constructions. P=WS and Q=NE (physical directions).
STEP = (1,-1)
SKIP = (0,-2)


def phase(z):
    i,j = z
    return (i+BETA*j) % len(WORD)


def label(z):
    return WORD[phase(z)]


def terminal(z,side):
    return cell(z,{"A":{"P":"S","Q":"E"},"B":{"P":"W","Q":"N"}}[label(z)][side])


def payments(z,side):
    if side == "P":
        q = add(z,STEP,-1)
        if phase(q) in SHORT:
            yield terminal(q,"Q")
        if phase(z) in LONG:
            yield terminal(add(z,SKIP),"Q")
    else:
        p = add(z,SKIP,-1)
        if phase(z) in SHORT:
            yield terminal(add(z,STEP),"P")
        if phase(p) in LONG:
            yield terminal(p,"P")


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


def verify_construction(r):
    global WORD, BETA, SHORT, LONG
    WORD,BETA = MODEL[r]
    SHORT = {4,5,6,7,12,17,18,23} if r==3 else {2,4,6}
    LONG = {3,4,5,6,7,8,14,15,16,17,18,19} if r==3 else {1,3,5,6}
    assert len(WORD)==(6 if r==3 else 7)*WORD.count("Z")
    assert {(x-2*y)%5 for x,y in ARM.values()}==set(range(5))
    local()
    reps = [(k,0) for k in range(len(WORD))]
    counts = Counter()
    for z in reps:
        if label(z)=="Z":
            continue
        for side in "PQ":
            a = terminal(z,side)
            for u in payments(z,side):
                assert 1<=distance(a,u)<=r
                counts[distance(a,u)] += 1
    assert counts==({1:4,2:12,3:24} if r==3 else {1:6,3:4,4:4})
    print("Terminal payment distances",sorted(counts.items()))

    def prefix(z,r,stop,win):
        for u in payments(z,r):
            if u not in win:
                return False
            if u==stop:
                return True
        return False

    def guard(win):
        zs = {owner(x)[0] for x in win}
        for z in zs:
            if label(z)=="Z" and cell(z,"C") in win:
                return "hard"
            if any(sites(z,d)<=win for d in DUTY[label(z)]):
                return "hard"
        for name,U,V in [("short","Q","P"),("long","P","Q")]:
            for z in zs:
                v = add(z,STEP if name=="short" else SKIP)
                if not all(sites(p,"NE" if side=="Q" else "WS")<=win
                           for p,side in [(z,U),(v,V)]):
                    continue
                if (prefix(z,U,terminal(v,V),win) and
                    prefix(v,V,terminal(z,U),win)):
                    return name
        raise AssertionError(win)

    for d in ((1,0),(0,1),(1,1),(1,-1)):
        m = Counter()
        for z,c in product(reps,ARM):
            a = cell(z,c)
            assert owner(a)==(z,c)
            m[guard({add(a,d,i) for i in range(7)})] += 1
        assert sum(m.values())==5*len(WORD)
        if d==(1,-1):
            assert m==({"hard":76,"short":24,"long":20} if r==3
                       else {"hard":19,"short":12,"long":4})
        else:
            assert m=={"hard":5*len(WORD)}
        print("Direction",d,sorted(m.items()))
    print("PASS seeds:",WORD.count("Z"),"/",5*len(WORD),
          "; actual windows:",20*len(WORD),"at radius",r)



if __name__ == "__main__":
    verify_traps()
    for radius in (3,4):
        dual(radius)
        verify_construction(radius)
