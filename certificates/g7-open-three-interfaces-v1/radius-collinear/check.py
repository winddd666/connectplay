"""Earliest universal single-diagonal charge probes for Lee crosses."""
from collections import defaultdict
from functools import lru_cache
from itertools import product,combinations

if not __debug__:
    raise SystemExit("Assertions required")

ARM = {"W":-1,"N":1j,"E":1,"S":-1j,"O":0}
CORNERS = ("WN","SE","NE","WS")
P,M = 1+1j,1-1j


def charges(goals,b=frozenset(),w=frozenset()):
    yield b,w
    for g in goals:
        if w&g or len(g-b)!=2:
            continue
        a,c = g-b
        yield from charges(goals,b|{a},w|{c})
        yield from charges(goals,b|{c},w|{a})


OPTIONS = [set(charges([{ARM[a] for a in g} for g in ("WOE","SON",q)]))
           for q in CORNERS]
assert [len(s) for s in OPTIONS]==[7]*4


def ij(c):
    i,j = int((2*c.real+c.imag)/5),int((2*c.imag-c.real)/5)
    assert 2*i-j+(i+2*j)*1j==c
    return i,j


@lru_cache(None)
def owner(p):
    c, = [p-a for a in ARM.values() if ((p-a).real-2*(p-a).imag)%5==0]
    return c


@lru_cache(None)
def costs(need,free):
    return tuple(min((len(b) for b,w in s if need<=b and not (b|w)&free),
                     default=99) for s in OPTIONS)


def normalized(row):
    a,b = min(p for p,t in row)
    return tuple(sorted(((i-a,j-b),t) for (i,j),t in row))


def probes(target,holes,h):
    touched = defaultdict(set)
    for p in target:
        z = owner(p)
        touched[z].add(p-z)
    rates = {}
    for z,g in touched.items():
        free = frozenset(x for x in g if x+z in holes)
        rates[ij(z)] = costs(frozenset(g-free),free)
    base = sum(min(c) for c in rates.values())
    if base+2>h:
        return
    # For each site choose any realized local cost not already too high.
    menus = [sorted({k for k in c if base-min(c)+k+2<=h}) for c in rates.values()]
    for prices in product(*menus):
        if sum(prices)+2<=h:
            yield normalized([(p,sum(1<<a for a,n in enumerate(c) if n<=t))
                              for (p,c),t in zip(rates.items(),prices)])


def seven(p,d,k):
    return frozenset(p+(j-k)*d for j in range(7))


def raw(h,reach):
    out = set()
    for p in ARM.values():
        for d in (P,M):
            for k in range(7):
                X = seven(p,d,k)
                if reach<=3:
                    for q in X:
                        if abs((p-q).real)>reach:
                            out.update(probes(X,{p,q},h))
                for j in range(k+1,7):
                    Y = seven(p,d,j)
                    for q,r in product(X-Y,Y-X):
                        v = set(probes(X|Y,{p,q,r},h))
                        if v:
                            assert 2<=j-k<=3
                            out.update(v)
    return out


def merge(rows):
    # A union of product patterns differing at one position is a product.
    groups = defaultdict(set)
    for row in rows:
        z,m = zip(*row)
        groups[z].add(m)
    ans = set()
    for sites,words in groups.items():
        while True:
            count = len(words)
            for i in range(len(sites)):
                bins = defaultdict(int)
                for w in words:
                    bins[w[:i]+w[i+1:]] |= w[i]
                words = {r[:i]+(m,)+r[i:] for r,m in bins.items()}
            if len(words)==count:
                break
        ans.update(tuple(zip(sites,w)) for w in words)
    return ans


def reduced(rows):
    # Sites accepting every corner need no color test. The remaining sites
    # have one parity and use the coordinates (u,v)=((i+j)/2,(i-j)/2).
    ans = set()
    for r in merge(rows):
        # Erased sites extend the bounding box in (u,v) by at most one.
        for sign,side in product((-1,1),repeat=2):
            full = max(sign*(i+side*j) for (i,j),m in r)
            kept = max(sign*(i+side*j) for (i,j),m in r if m!=15)
            assert full-kept<=2
        w = normalized([(p,m) for p,m in r if m!=15])
        assert all((i+j)%2==0 for (i,j),m in w)
        ans.add(normalized([(((i+j)//2,(i-j)//2),m) for (i,j),m in w]))
    return ans


def turn(w):
    # Clockwise in the physical plane is (u,v) -> (-v,u).
    return normalized([((-v,u),[4,8,2,1][m.bit_length()-1]) for (u,v),m in w])


def clauses(rows):
    # All translates contained in the actual 6x6 patch. Each clause needs
    # some position to choose a color outside the forbidden mask.
    out = set()
    for u,v in product(range(6),repeat=2):
        for w in rows:
            L = []
            for (x,y),m in w:
                if not (0<=x+u<6 and 0<=y+v<6):
                    break
                if m!=15:
                    L.append((6*(x+u)+y+v,15^m))
            else:
                out.add(tuple(L))
    return sorted(out)

def contradiction(rows,domains):
    while True:
        changed = False
        keep = []
        freq = defaultdict(int)
        for row in rows:
            pending = []
            for i,t in row:
                if not domains[i]&t:
                    continue
                if not domains[i]&~t:
                    break
                pending.append((i,t))
            else:
                if not pending:
                    return True
                if len(pending)==1:
                    i,t = pending[0]
                    domains[i] &= t
                    changed = True
                else:
                    keep.append(pending)
                    for pair in pending:
                        freq[pair] += 8**(6-len(pending))
        rows = keep
        if not changed:
            break
    if not rows:
        return False
    i,t = max(freq,key=freq.get)
    alt = domains.copy()
    alt[i] &= t
    domains[i] &= ~t
    return contradiction(rows,alt) and contradiction(rows,domains)


PLAN = {
    10: [[0,1,2,3,4,5,6,7,10,12,13,14,15,16,17,18,19,20,21,25,29,32,33,34,35,36,37,39,40,41,42,43,48,49,50,51,52,53,54,57,58,61,62],[8,9,11,22,23,24,26,27,28,30,31,38,44,45,46,47,55,56,59,60,63]],
    12: [
        [0,2,4,7,8,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,36,37,39,40,43,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63],
        [1,3,5,6,9,33,34,35,38,41,42,44,45,46,47],
    ],
    13: [
        [0,4,5,7,8,16,20,21,23,24,32,36,40,48,50,51,52,54,55,56,58,59,62,63],
        [2,6,14,34,46],
        [3,11,22,26,28,31,33,35,37,38,39,41,42,57],
        [1,10,12,15,19,25,43,49,60],
        [9,13,17,18,27,29,30,44,45,47,53,61],
    ],
}


def block(n):
    return [((0,0),1),((0,1),1<<(n%4)),((1,0),1<<(n//4%4)),((1,1),1<<(n//16))]


def proof(h):
    radius = {10:2,12:3,13:4}[h]
    base = raw(h,radius)
    rules = reduced(base)
    print("Horizon",h,"raw",len(base),"compressed",len(rules))
    rejected = set()
    excluded = set()
    for stage in PLAN[h]:
        C = clauses(rules|merge(rejected))
        for n in stage:
            assert 0<=n<64 and n not in excluded
            V = [15]*36
            row = block(n)
            for (x,y),m in row:
                V[6*(2+x)+2+y] = m
            assert contradiction(C,V),n
            for _ in range(4):
                rejected.add(normalized(row))
                row = turn(row)
            excluded.add(n)
        print("Rejected",len(excluded),"/64; this layer uses",len(C),"clauses")
    assert excluded==set(range(64))



def before_threshold(h,radius,word):
    d = len(word)
    before = raw(h-1,radius)
    for a,b in product(range(d),repeat=2):
        for row in before:
            assert any(not m & (1<<"ABCD".index(word[(j+b)%d][(i+a)%d]))
                       for (i,j),m in row)
    print(word,"evades",len(before),"raw probes at",h-1)


def final_step():
    # Local states before the pivot and all possible pivot moves.
    for a,Q in enumerate(OPTIONS):
        goals = [{ARM[c] for c in g} for g in ("WOE","SON",CORNERS[a])]
        for b,w in Q:
            assert all(g&w or len(g-b)>=2 for g in goals)
            assert all(not {ARM[x] for x in k}<=b for k in CORNERS)
            for x in set(ARM.values())-(b|w):
                urgent = [g-b-{x} for g in goals if not w&g and len(g-b-{x})==1]
                assert len(urgent)<=1
                if urgent:
                    y, = urgent[0]
                    assert max(abs((x-y).real),abs((x-y).imag))==1
                    for k in CORNERS:
                        contact = {ARM[z] for z in k}
                        assert not contact<=b|{x}
    for p in ARM.values():
        for d in (1,1j,P,M):
            T = seven(p,d,0)
            parts = [{x-c for x in T if owner(x)==c} for c in {owner(z) for z in T}]
            if d in (1,1j):
                assert {0,d,-d} in parts
                continue
            contacts = [g for g in parts if len(g)==2]
            assert len(contacts)>=2
            assert all(g in [{ARM[z] for z in k} for k in CORNERS] for g in contacts)
            if len(contacts)==2:
                all_points = [x.real for x in T if sum(owner(y)==owner(x) for y in T)==2]
                assert max(all_points)-min(all_points)<=4
    # Mixed diagonal forks, even at 13, have no feasible local charge.
    for p,i,j in product(ARM.values(),range(7),range(7)):
        X,Y = seven(p,P,i),seven(p,M,j)
        for q,r in product(X-Y,Y-X):
            assert not any(probes(X|Y,{p,q,r},13))


if __name__=="__main__":
    final_step()
    for h in (10,12,13):
        proof(h)
    before_threshold(10,1,("BAB","DAD","CCB"))
    before_threshold(10,2,("BAA","CBB","ACC"))
    before_threshold(12,3,("A",))
    before_threshold(13,4,("CDD","CBB","AAD"))
    print("PASS")

