"""Force two distinct exposures in a single history, with no declared waiver."""
from functools import lru_cache
from hashlib import sha256
from itertools import product
from pathlib import Path
from runpy import run_path

if not __debug__:
    raise SystemExit("Assertions required")

base = Path(__file__).resolve().parents[1] / 'single-release' / 'check.py'
assert sha256(base.read_bytes()).hexdigest()==(
    'c4e132b29d25d3aaf52835e14c952f80217bcdb898e3ee4d1bf2ced60fccff78')
ref = run_path(str(base))
for key in ('add','gap','stations','cell','cross','duties','line','ordered','old',
            'missed','owner','pt','charge','forced','ne','debts','clean'):
    globals()[key] = ref[key]


def mainplan(r):
    if r>=6:
        u=(r,0)
        if r<8:return [(u,'W'),((r+1,-3),'W'),((r+1,-2),'WC'),((r+1,-1),'N'),((r+2,-5),'WC'),((r+2,-4),'W')]
        return [(u,'W'),((r,1),'WC'),((r+1,-3),'N'),((r+1,-2),'WC'),((r+1,-1),'W'if r>=10 else'N'),((r+2,-4),'W')]
    if r==4:
        return [((6,1),'NC'),((7,1),'WE'),((5,1),'NS'),((4,0),'N'),((6,4),'WE'),((7,2),'NC'),((7,3),'W'),((8,0),'WE')]
    return [((7,1),'NC'),((6,1),'WE'),((8,1),'NS'),((9,2),'N'),((5,4),'NS'),((5,3),'NC'),((5,2),'N'),((6,0),'NC')]


@lru_cache(None)
def partners(row):
    if row==line(min(row),3,0):
        lines = {line(min(row),3,i) for i in (-3,-2,-1,1,2,3)}
    else:
        lines = {line(x,3,i) for x in row for i in range(-6,1)}
    return [a for a in lines if old(a)]


@lru_cache(None)
def force_part(q,b,w,required,avoid):
    return min((u for u,v in forced(q,b,w) if required<=u and not avoid&v),
               key=lambda u:(len(u),sorted(u)),default=None)


def paired(row,d,z,b,w):
    """Leave two blanks on each line, one shared. Never rely on z."""
    cells = row|d
    if w&cells:
        return
    ext = stations(cells)-{z}
    orders = product((row&d)-b,(row-d)-b,(d-row)-b)
    for h,x,y in orders:
        needed = cells-b-{h,x,y}
        if needed&cross(z):
            continue
        end = b|{h}
        for q in sorted(stations(needed)):
            t = cross(q)
            s = force_part(q,t&b,t&w,t&needed,t&cells)
            if s is None or s&{h,x,y}:
                break
            end |= s
        else:
            assert row-end=={x} and d-end=={y}
            if clean(row,end):
                yield ext,(cells-b)&cross(z),len(end)+1
                return


def axes(z,a):
    charged = [charge(q,a&cross(q)) for q in stations(a)-{z}]
    if None not in charged:
        yield stations(a)-{z},[frozenset().union(*charged)]


def branches(row,z,b,w):
    """Necessary reply sites, scoped to a specific concrete prefix.
    No other free payments are included in b or w."""
    assert not row&w and clean(row,b)
    if len(row-b)==1:
        p, = row-b
        q = owner(p)[0]
        yield (frozenset({q}) if q!=z else frozenset(), (row-b)&cross(z),len(b)+1)
    for d in partners(row):
        yield from paired(row,d,z,b,w)
    touched = stations(b|w)-{z}
    for pair in ('WS','NE'):
        if cell(z,pair)<=b:
            for r,s in debts(z,pair):
                if not r&touched and clean(row,b|s):
                    yield r,frozenset(),len(b|s)+1
    for d in (0,1,2):
        for i in range(-5,1 if d==2 else 0):
            a = ordered(z,'W' if d==2 else 'C',d,i)
            if (d==2 and not old(a)) or a&w:
                continue
            holes = (a-b)&cross(z)
            if len(holes)>1:
                continue
            for r,caps in (ne if d==2 else axes)(z,a-b):
                if not r&touched and all(clean(row,b|s) for s in caps):
                    yield r,holes,max(len(b|s) for s in caps)+1

def required(row,z,b,w,earlier=None):
    regions = []
    for r,v,d in branches(row,z,b,w):
        assert z not in r and v<=cross(z)-b-w
        region = r|frozenset(t for t in 'WCENS' if pt(z,t) in v)
        if earlier not in region and d<=24:
            regions.append(region)
    return frozenset.intersection(*regions) if regions else None


def check_pivot(row,z,b,w,forced_white):
    possible = required(row,z,b,w)
    assert possible is not None,(row,z,b,w)
    count = 0
    for y in possible:
        p = pt(z,y) if isinstance(y,str) else None
        if p==forced_white:
            continue
        # A further Black in the exposed station. Both White payments
        # are accounted for by their sites, not assumed forced.
        assert any(required(row,z,b|{x},w,y)==frozenset()
                   for x in cross(z)-b-w-{p}),(row,z,b,w,y)
        count += 1
    return count


def prefix(i):
    row = frozenset(gap(i)[1:8])
    assert missed(min(row))==row
    b = w = frozenset()
    count = 0
    for z,ts in mainplan(i):
        assert cross(z).isdisjoint(b|w)
        for t in ts:
            x = pt(z,t)
            assert x not in b|w
            b |= {x}
            y, = {next(iter(a-b)) for a in duties(z) if not a&w and len(a-b)==1}
            count += check_pivot(row,z,b,w,y)
            w |= {y}
    if i<6:
        q,z = ((7,1),(8,2)) if i==4 else ((6,1),(5,0))
        d = line((9,14) if i==4 else (6,12),3,0)
        assert old(d) and not d&w
        x = pt(q,'S')
        assert x not in b|w
        b |= {x}
        y, = d-b
        assert y not in row and clean(row,b)
        w |= {y}
        assert cross(z).isdisjoint(b|w)
        b |= {pt(z,'N')}
        assert check_pivot(row,z,b,w,pt(z,'W'))==0
        w |= {pt(z,'W')}
        assert len(row-b)==1 and row.isdisjoint(w) and clean(row,b)
    else:
        d = line(min(row),3,2 if i<8 else -2)
        assert old(d) and not (row|d)&w
        m,n = row-b,d-b
        assert len(m)==len(n)==2 and len(m&n)==1
        assert clean(row,b|(m&n))
    print('phase',i,'prefix stones',len(b),'two-step branches',count)


if __name__=='__main__':
    for phase0 in range(4,12):
        prefix(phase0)
    print('PASS 8 online two-exposure tests, <=24 Black moves')
