"""One fully released station is not enough. Standard library, Python >= 3.9."""
from functools import lru_cache
from hashlib import sha256
from itertools import product
from pathlib import Path
from runpy import run_path

if not __debug__:
    raise SystemExit("Do not disable assertions")

base = Path(__file__).resolve().parents[1] / 'two-for-one' / 'check.py'
assert sha256(base.read_bytes()).hexdigest()==(
    'e1bcb53459fbe562eb0fefca36aca68aa21af2271afec53bd0192acadb6df265')
ref = run_path(str(base))
for key in ('add','ARM','D','H','pt','owner','sites','gap','A','phase'):
    globals()[key] = ref[key]


def stations(cells):
    return frozenset(owner(p)[0] for p in cells)


@lru_cache(None)
def cross(z):
    return sites(z,ARM)


@lru_cache(None)
def cell(z,t):
    return frozenset(pt(z,c) for c in t)


@lru_cache(None)
def duties(z):
    return tuple(cell(z,t) for t in H)


def line(p,d,i):
    return frozenset(add(p,D[d],k) for k in range(i,i+7))


def ordered(z,t,d,i):
    return line(pt(z,t),d,i if A(z) else -i-6)


@lru_cache(None)
def missed(p):
    z,c = owner(p)
    if c=='N' and phase(z) in (4,5):
        return line(p,2,0)
    if c=='E' and phase(z)>=6:
        return line(p,3,0)
    return frozenset()


def old(a):
    assert a==line(min(a),3,0) or a==line(min(a),2,0)
    return a!=missed(min(a))


@lru_cache(None)
def forced(z,b=frozenset(),w=frozenset()):
    """Black sets reachable using forced local replies only, from fresh."""
    out = {(b,w)}
    for x in cross(z)-b-w:
        nb = b|{x}
        for h in duties(z):
            if not h&w and len(h-nb)==1:
                out.update(forced(z,nb,w|(h-nb)))
    return out


def fork(a,d,z,b0):
    """Leave exactly two holes in each goal, one shared. Never use a
    short duty at z. Return the path's Black stones
    through the hub, excluding the initial fixed set and final win."""
    pre = b0
    assert pre<=cross(z)
    free = stations(a|d)-{z}
    states = {(a&pre,d&pre):frozenset()}
    for q in sorted(free):
        nxt = {}
        for (i,j),used in states.items():
            for b,w in sorted(forced(q),key=lambda p:(sorted(p[0]),sorted(p[1]))):
                if (a|d)&w:
                    continue
                k = i|(a&b),j|(d&b)
                if k not in nxt or len(nxt[k])>len(used|b):
                    nxt[k] = used|b
        states = nxt
    candidates = []
    for (i,j),used in states.items():
        m,n = a-i,d-j
        if len(m)==len(n)==2 and len(m&n)==1:
            candidates.append(used|(m&n))
    return min(candidates,key=lambda s:(len(s),sorted(s)),default=None)


@lru_cache(None)
def debts(z,pair):
    """Old falling seven meets z in exactly this full Black contact.
    Its other goal is a local duty at a different station."""
    scores = {}
    for i in range(-6,1):
        a = ordered(z,pair[1],3,i)
        if not old(a) or a&cross(z)!=cell(z,pair):
            continue
        region = stations(a)-{z}
        for q in sorted(region):
            for d in duties(q):
                if not d&a:
                    continue
                s = fork(a,d,z,cell(z,pair))
                if s is not None and (region not in scores or len(s)<len(scores[region])):
                    scores[region] = s
    return list(scores.items())


def charge(q,part):
    return min((b for b,w in forced(q) if part<=b),
               key=lambda s:(len(s),sorted(s)),default=None)


def ne(z,a):
    """A rising line. At most one blank is reserved at z."""
    other = stations(a)-{z}
    singles = frozenset()
    guards = []
    for q in sorted(other):
        part = a&cross(q)
        if len(part)==1:
            singles |= charge(q,part)
            continue
        if part!=cell(q,'SE'):
            return
        options = []
        for pair in ('WS','NE'):
            pre = cell(q,pair[0]+('E' if pair=='WS' else 'S'))
            assert (pre,cell(q,'NC' if pair=='WS' else 'WC')) in forced(q)
            for r,s in debts(q,pair):
                if r.isdisjoint(other|{z}):
                    options.append((r,pre|part,s))
        guards.append(options)
    for chosen in product(*guards):
        occupied = frozenset().union(*(r for r,p,s in chosen))
        if len(occupied)!=sum(len(r) for r,p,s in chosen):
            continue
        # Each path through this threat: at most one side punishment.
        prior = frozenset()
        caps = []
        for r,p,s in sorted(chosen,key=lambda x:-len(x[2])):
            prior |= p
            caps.append(prior|s)
        yield other|occupied,caps+[prior|singles]


def se(z,a,b):
    """A falling omission and its neighbour. Only need b at z."""
    for i in (-3,-2,-1,1,2,3):
        d = line(min(a),3,i)
        if not old(d) or (d-a)&cross(z):
            continue
        s = fork(a,d,z,b)
        if s is not None:
            yield stations(a|d)-{z},[s]


def corner(z):
    for j in range(-5,1):
        a = ordered(z,'W',2,j)
        assert a&cross(z)==cell(z,'WN')
        if old(a):
            yield from ne(z,a)


def horizontal(z):
    for j in range(-5,0):
        a = ordered(z,'C',0,j)
        assert a&cross(z)==cell(z,'WCE')
        r = stations(a)-{z}
        charged = [charge(q,a&cross(q)) for q in r]
        if None not in charged:
            yield r,[frozenset().union(*charged)]

def clean(row,cap):
    return all(not m or m==row or not m.issubset(cap) for m in map(missed,cap))


def choices(row,z,b,options,local=''):
    """Region of possible White defenses for each attack.
    A tuple is an external station, a string an actual point at z."""
    out = []
    for r,caps in options:
        assert z not in r
        assert all(stations(s)<=r|{z} for s in caps)
        if all(clean(row,b|s) for s in caps):
            n = max(len(b|s) for s in caps)+1
            if n<=14:
                out.append((r|frozenset(local),n))
    assert out
    return out


def solve(row,rising,z):
    part = row&cross(z)
    if rising and len(part)==1:
        options = choices(row,z,frozenset(),ne(z,row))
        return min(n for r,n in options)
    if rising:
        assert part==cell(z,'SE')
        x,y = 'E','N'
        early = choices(row,z,cell(z,x),ne(z,row),'S')
    elif part==cell(z,'C'):
        x,y = 'C','W'
        early = choices(row,z,cell(z,x),se(z,row,cell(z,x)))
    else:
        x, = (c for c in 'WN' if pt(z,c) in part)
        mate = 'N' if x=='W' else 'W'
        other = ''.join(t for t in 'SE' if pt(z,t) in part)
        assert part==cell(z,x+other)
        b = cell(z,x)
        early = choices(row,z,b,se(z,row,b),other)+choices(row,z,b,corner(z),mate)
        assert not frozenset.intersection(*(r for r,n in early))
        return max(n for r,n in early)
    first = frozenset.intersection(*(r for r,n in early))
    assert first==stations(row)-{z}|(frozenset('S') if rising else frozenset())
    assert y not in first
    b = cell(z,x+y)
    late = choices(row,z,b,corner(z),'W' if rising else 'N')
    if rising:
        late += choices(row,z,b,((r,[s]) for r,s in debts(z,'NE')))
    else:
        late += choices(row,z,b,horizontal(z),'E')
    for t in first:
        surviving = [r for r,n in late if t not in r]
        assert surviving and not frozenset.intersection(*surviving)
    return max(n for r,n in early+late)


def main():
    away = (100,100)
    for phase0 in range(4,12):
        row = frozenset(gap(phase0)[1:8])
        assert missed(min(row))==row and len(stations(row))==5
        rising = phase0<6
        attacks = ne(away,row) if rising else se(away,row,frozenset())
        options = choices(row,away,frozenset(),attacks)
        assert frozenset.intersection(*(r for r,n in options))==stations(row)
        depth = [solve(row,rising,z) for z in sorted(stations(row))]
        print('phase',phase0,'off-row bound',max(n for r,n in options),'on-row bounds',depth)
    print('PASS 8 omissions x (5 on-row sites or any off-row site), <=14 Black moves')


if __name__=='__main__':
    main()
