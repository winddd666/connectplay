"""Directed-arc charging bound for all stations of size <=8. Offline; Python 3.10+."""
from base64 import b85decode
from bisect import bisect_left
from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from itertools import combinations, product
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace
from zlib import decompress

HERE = Path(__file__).resolve().parent


def load(name, digest):
    f = HERE.parent / name / 'check.py'
    assert sha256(f.read_bytes()).hexdigest() == digest
    return SimpleNamespace(**run_path(str(f)))


A = load('eight-catalog', '3c35170f4c0b69bf805be6eeb11851e8911bae70fa3a0d35dfe16f788c600493')
B = load('eight-frontier', '24c9d432b1b4aef889fe60f185eb7237e84e4b9af03f298be9199769ccba929f')
D = 1_260_000
ADJ = (-257, -256, -255, -1, 1, 255, 256, 257)
BASE = 16*D//5
ADD = 3132
BOUND = 399*D//500
COSTS = (HERE / 'costs29.txt').read_text().strip().split('\n\n')
(lam4,lam5), flux, bare = [list(map(int,x.split())) for x in COSTS[:3]]
assert min(lam4,lam5,*bare) >= 0


def bits(M):
    while M:
        b = M & -M
        yield b.bit_length()-1
        M ^= b


@lru_cache(None)
def act(p, g):
    x,y = B.pair(p)
    if g & 1:
        x,y = y,x
    return 256*(-x if g&2 else x) + (-y if g&4 else y)


@lru_cache(None)
def image(S, g):
    return tuple(sorted((x-int(bool(g&2)), y-int(bool(g&4)), j)
                        for x,y,j in B.orient(S,g)))


def canon(S):
    return min(image(S,g) for g in range(8))


@lru_cache(None)
def port(d, S):
    """Relative to receiving y; d is x-y. e is the common part of the views."""
    a,b = B.pair(d)
    common = tuple((u,v,j) for u,v,j in S if -3<=u-a<3 and -3<=v-b<3)
    return min(((act(d,g),image(common,g)),g) for g in range(8))


@lru_cache(None)
def flip(e):
    d,t = e
    return next((g for g in range(1,8) if act(d,g)==d and image(t,g)==t),0)


def full_tag(e,S,g):
    t = image(S,g)
    return min(t,image(t,flip(e)))


def free(S):
    return set(ADJ).difference(*(B.ring_data(t)[0] for t in S))


def shape(X,H,g):
    out = []
    for w in H:
        d = act(B.STEP[w%4],g)
        start = act(w//4,g) + 6*min(0,d)
        out.append(4*start+B.STEP.index(abs(d)))
    return tuple(sorted(act(x,g) for x in X)),tuple(sorted(out))


def rooted(X,H,p):
    return tuple(x-p for x in X), tuple(w-4*p for w in H)


@lru_cache(None)
def offset(t,y):
    a,b,j = t
    u,v = B.pair(y)
    return a-u,b-v,j


class Roles:
    def __init__(self,records):
        T = {shape(X,H,g) for X,H in records if 29<=len(H)<=31 for g in range(8)}
        self.list = sorted({(len(H),*rooted(X,H,p)) for X,H in T for p in X})
        assert len(self.list)==4240
        assert sha256(repr(self.list).encode()).hexdigest()==(
            'b33810cd1711f9f9de08a1533f78922c240e637d2fbe0ee5aac9cdd0bb941edb')
        self.id = {(X,H):i for i,(_,X,H) in enumerate(self.list)}
        self.full = (1<<len(self.list))-1
        self.pts, self.win, self.miss = defaultdict(int), defaultdict(int), defaultdict(int)
        for i,(m,X,H) in enumerate(self.list):
            self.miss[m-29] |= 1<<i
            for x in X:
                self.pts[x] |= 1<<i
            for w in H:
                self.win[w] |= 1<<i
        self.perm = [[self.id[shape(X,H,g)] for _,X,H in self.list] for g in range(8)]

    @lru_cache(8192)
    def pullback(self, M, g):
        return sum(1<<i for i,j in enumerate(self.perm[g]) if M>>j&1)

    def avoid(self,X,H,p,extra):
        """Potential receivers at p disjoint from X, losing <= m-29+extra shared claims."""
        ok = self.full
        for x in X:
            ok &= ~self.pts.get(x-p,0)
        W = [ok]+[0]*(2+extra)
        for w in H:
            m = self.win.get(w-4*p,0)
            if m:
                for j in reversed(range(len(W))):
                    W[j] = (W[j]&~m) | ((W[j-1]&m) if j else 0)
        return sum(M & sum(W[:1+k+extra]) for k,M in self.miss.items())

    @lru_cache(None)
    def against_tile(self,t):
        return self.avoid(*B.ring_data(t),0,0)

    @lru_cache(8192)
    def against_station(self,X,H,p,extra):
        return self.avoid(X,H,p,extra)

    def possible(self,X,H,G,p,extra,forced):
        ok = self.against_station(X,H,p,extra)
        for t in G:
            ok &= self.against_tile(offset(t,p))
        for x,y,w in forced:
            ok &= ~(self.pts.get(x-p,0)|self.pts.get(y-p,0)) | self.win.get(w-4*p,0)
        return ok


class Arcs:
    def __init__(self,charts,roles):
        self.roles = roles
        tags = defaultdict(set)
        for S in charts:
            for d in free(S):
                e,g = port(d,S)
                tags[e].add(full_tag(e,S,g))
        self.tags = {e:sorted(t) for e,t in tags.items()}
        labels = sorted(tags)
        assert len(labels)==1592
        raw = decompress(b85decode(''.join(COSTS[4].split())))
        n = len(roles.list)//8
        assert len(raw)%n == 0
        masks = [int.from_bytes(raw[i:i+n],'little') for i in range(0,len(raw),n)]
        self.data = defaultdict(list)
        for line in COSTS[3].splitlines():
            k,v,*m = map(int,line.split())
            e = labels[k]
            assert k>=0 and v>0 and len(m)==len(tags[e]) and min(m)>=-1
            row = tuple(-1 if j<0 else masks[j] for j in m)
            assert all(x<0 or roles.pullback(x,flip(e))==x for x in row)
            self.data[e].append((row,v))

    def incoming(self,S):
        for d in free(S):
            e,g = port(d,S)
            if e not in self.data:
                continue
            t = self.tags[e].index(full_tag(e,S,g))
            for table,v in self.data[e]:
                if table[t]>=0:
                    yield d,self.roles.pullback(table[t],g),v

    @lru_cache(65536)
    def possible_views(self, X, y, s, e, g):
        D0 = {B.pair(act(x-y,g)) for x in X}
        D1 = {(a+u,b+v) for a,b in D0 for u,v in product(range(-3,3),repeat=2)}
        required = image(s,g)
        def ok(q):
            return tuple(z for z in q if z[:2] in D1)==required
        return tuple(i for i,T in enumerate(self.tags[e]) if ok(T) or ok(image(T,flip(e))))

    def transferred(self,X,H,G,extra):
        # Additional outgoing fees. The relief from forced pairs is only necessary.
        used = set(X).union(*(B.ring_data(t)[0] for t in G))
        forced = None
        fee = 0
        for y in {x+d for x in X for d in ADJ} - used:
            avail = None
            t = tuple(sorted((a,b,j) for u in G for a,b,j in [offset(u,y)]
                             if -3<=a<3 and -3<=b<3))
            for d in ADJ:
                if y+d not in X:
                    continue
                e,g = port(d,t)
                if e not in self.data:
                    continue
                V = self.possible_views(X,y,t,e,g)
                if not V:
                    return None  # no full view can extend this observation
                for table,v in self.data[e]:
                    M = 0
                    for i in V:
                        M |= table[i]
                    if M < 0:
                        continue
                    if M:
                        if avail is None:
                            if forced is None:
                                forced = forced_pairs(X,H,G,used)
                            avail = self.roles.possible(X,H,G,y,extra,forced)
                        if self.roles.pullback(M,g)&avail:
                            continue
                    fee += v
        return fee

def forced_pairs(X,H,G,used):
    a,b,c,h = B.mask(X,H)
    for t in G:
        u,v,w,r = B.unit(t)
        c ^= w ^ (b&v) ^ ((b^v)&a&u)
        b ^= v ^ (a&u)
        a ^= u
        h |= r
    assert not b&c&~h
    out = []
    for i in bits(a&c&~h):
        w = B.windows[i]
        x,y = {w//4+j*B.STEP[w%4] for j in range(7)} - used
        out.append((x,y,w))
    return out


def frames(roles):
    full,tiles,short = B.prepare()
    pairs,triples = B.extension()
    boxes = list(B.arrangements(full,tiles,short))
    assert len(boxes)==28923
    forms, charts = set(), set()
    oriented = {}
    for S in boxes:
        T = tuple(map(B.anchor,S))
        key,sign = B.minor(tuple(t for t in T if t[0]<5))
        if sign:
            forms.add(key)
        if all((3,3) not in B.tile(a)[0] for a in T):
            y = tuple((x-3,y-3,j) for x,y,j in T)
            charts.add(canon(y))
            oriented[T] = y
    assert (len(forms),len(charts),len(oriented))==(1884,2070,15931)
    arcs = Arcs(charts,roles)
    f = dict(zip(sorted(forms),flux,strict=True))
    q = dict(zip(sorted(charts),bare,strict=True))
    more = B.five()
    @lru_cache(None)
    def adjust(I):
        U = tuple(map(B.anchor,I))
        nu = 1
        for j in (0,1):
            a = [p[j] for p in U]
            nu *= 6-max(a)+min(a)
        common = tiles[I[0]][2]
        for i in I[1:]:
            common &= tiles[i][2]
        if len(I)==4:
            assert not common
        mark = B.origin(U)
        c4 = -1 if len(I)==2 and mark in pairs else int(len(I)==3 and mark in triples)
        c5 = sum(Fraction(s,len(O)) for s,O in more if mark in O)
        sign = -1 if len(I)==2 else 1
        return Fraction(sign*D*common.bit_count()-lam4*c4-lam5*c5,nu)

    @lru_cache(None)
    def weight(t):
        a,s = B.minor(t)
        return f[a]*s if s else 0

    def diff(t):
        A = tuple((x,y,j) for x,y,j in t if x<5)
        C = tuple((x-1,y,j) for x,y,j in t if x>0)
        return weight(A)-weight(C)

    peak = 0
    cards = []
    for S in boxes:
        T = tuple(map(B.anchor,S))
        z = Fraction(D*52*len(T),5*36)
        for k in (2,3,4):
            z += sum(map(adjust,combinations(S,k)))
        z -= diff(T)+diff(B.project(T,1))
        if T in oriented:
            s = oriented[T]
            base = q[canon(s)]+ADD
            received = tuple(arcs.incoming(s))
            cards.append((s,base,received))
            z += base + sum(v for d,M,v in received)
        peak = max(peak,z)
    print('Arc budget peak:',peak,'gap:',Fraction(4,5)-peak/D,flush=True)
    assert peak <= BOUND
    return arcs,cards


class Prices:
    def __init__(self,cost):
        self.cost = cost
        keys = defaultdict(int)
        for i,v in enumerate(cost):
            keys[v] |= 1<<i
        self.level = sorted(keys)
        self.before = [0]
        for v in self.level:
            self.before.append(self.before[-1]|keys[v])

    def cheap(self,b):
        return self.before[bisect_left(self.level,b)]

    def low(self,A):
        assert A
        i,j = 0,len(self.level)
        while i+1<j:
            h = (i+j)//2
            if A & self.before[h]:
                j = h
            else:
                i = h
        return self.level[i]


def verify(arcs,cards,records):
    base = [v for s,v,r in cards]
    view = [s for s,v,r in cards]
    occ,pay,has = defaultdict(int),defaultdict(int),defaultdict(int)
    linked = defaultdict(list)
    for i,(s,v,r) in enumerate(cards):
        bit = 1<<i
        for t in s:
            has[t] |= bit
            P,H = B.ring_data(t)
            for x in P:
                occ[x] |= bit
            for w in H:
                pay[w] |= bit
        for d,M,b in r:
            linked[d,M,b].append(i)
    atlas = (1<<len(cards))-1

    @lru_cache(32)
    def fees(interior,role):
        a = base.copy()
        for (d,M,b),I in linked.items():
            if d in interior or (role>=0 and M>>role&1):
                for i in I:
                    a[i] += b
        return Prices(a)

    @lru_cache(2048)
    def square(shift):
        a,b = B.pair(shift)
        return frozenset((x,y,j) for x,y,j in product(range(-3,3),range(-3,3),(0,1))
                         if -3<=x-a<3 and -3<=y-b<3)

    @lru_cache(24576)
    def agree(shift,common):
        v = atlas
        for t in common:
            v &= has[t]
        for t in square(shift)-common:
            v &= ~has[t]
        return v

    @lru_cache(160000)
    def common_view(i,shift):
        return frozenset(B.move(view[i],shift)) & square(shift)

    count = Counter()
    misses = []
    def test(X,H,marked):
        n,m = len(X),len(H)
        cap = 29 if marked else min(m,28)
        income = cap*D-n*BASE
        if income<=0:
            return
        C = {}
        b = B.mask(X,H)
        choices = {}
        for x in X:
            ix = arcs.roles.id[rooted(X,H,x)] if marked else -1
            f = fees(tuple(d for d in ADJ if x+d in X),ix)
            C[x] = f
            a = f.cheap(income)
            for y in X:
                a &= ~occ[y-x]
            # Suppress charts where a single site sees too many T8 duplicate claims.
            max_k = m-29 if marked else (m*D-n*BASE-1)//D
            Z = [a]+[0]*max_k
            for w in H:
                u = pay.get(w-4*x,0)
                if u:
                    for j in reversed(range(len(Z))):
                        Z[j] = (Z[j]&~u)|((Z[j-1]&u) if j else 0)
            choices[x] = sum(r & f.cheap(min(m-k,cap)*D-n*BASE) for k,r in enumerate(Z))
            if not choices[x]:
                return

        def run(todo,spent,G,dup):
            count['nodes'] += 1
            k = dup.bit_count()
            if marked and m-k<29:
                return
            top = min(m-k,cap)
            room = top*D-n*BASE-spent
            if room<=0:
                return
            if not todo:
                count['leaves'] += 1
                if not B.possible_union(X,b,G):
                    return
                count['calls'] += 1
                for loss in range(1 if marked else (room-1)//D+1):
                    add = arcs.transferred(X,H,G,m-k-top+loss)
                    if add is None:
                        return
                    deficit = room-loss*D-add
                    if deficit>0:
                        misses.append((deficit,X,H,G,top-loss))
                return
            lows = {p:C[p].low(v) for p,v in todo.items()}
            room -= sum(lows.values())
            if room<=0:
                return
            allowed = {p:v & C[p].cheap(room+lows[p]) for p,v in todo.items()}
            x = min(allowed,key=lambda p:allowed[p].bit_count())
            A0 = allowed.pop(x)
            for i in bits(A0):
                nxt = {}
                for y,sub in allowed.items():
                    shift = x-y
                    v = sub & agree(shift,common_view(i,shift))
                    if not v:
                        break
                    nxt[y] = v
                else:
                    added = frozenset(B.move(view[i],x))-G
                    joint = dup
                    for t in added:
                        joint |= b[3]&B.unit(t)[3]
                    run(nxt,spent+C[x].cost[i],G|added,joint)
        run(choices,0,frozenset(),0)

    for i,(X,H) in enumerate(records):
        if len(H)==36:
            continue
        if len(H)>=29:
            test(X,H,True)
        test(X,H,False)
    print('audit',count,'misses',len(misses))
    return misses


def run():
    records = A.catalogue()
    B.classify_seven()
    records += [(tuple(sorted(map(B.convert,X))),tuple(sorted(map(B.window,H))))
                for X,H in B.freeforms()]
    records.sort(key=lambda z:16*len(z[0])-5*len(z[1]))
    roles = Roles(records)
    arcs,cards = frames(roles)
    return verify(arcs,cards,records)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use python3 -B check.py.')
    assert not run()
    print('PASS: a full <=8 partition needs stations netting >=30 windows.')
