"""Sharp count of initially omitted real sevens. Depends on two-for-one."""
from hashlib import sha256
from itertools import product
from pathlib import Path
from runpy import run_path

if not __debug__:
    raise SystemExit("Assertions required")

BASE = Path(__file__).resolve().parents[1] / "two-for-one" / "check.py"
assert sha256(BASE.read_bytes()).hexdigest()==(
    "e1bcb53459fbe562eb0fefca36aca68aa21af2271afec53bd0192acadb6df265")
api = run_path(str(BASE))
for key in ("add","arm","center","lab","owner","phase","pt","sent","move",
            "gap","incidence","mark","D","F","ARM","H"):
    globals()[key] = api[key]

T = (1,1)
# For each column the six normalized stations are R,Z,L,X,Y,U.
# Entries are bit numbers for a hit on the left and right cut.
LEFT = (
    ((0,"W"),(3,"N")), ((0,"NE"),(1,"W")), ((1,"NE"),(2,"W")),
    ((2,"WS"),), (), ((4,"SE"),))
RIGHT = (
    ((3,"SE"),), (), ((0,"WS"),),
    ((0,"W"),(1,"NE")), ((1,"W"),(2,"NE")), ((2,"W"),(4,"N")))
POT = (10,7,6,2,5,2,-1,-5,8,3,4,-2,3,-2,-3,-9,
       7,4,3,-1,1,-2,-4,-8,5,0,1,-5,-1,-6,-6,-12)


def column(x):
    return [add(x,F,j) for j in range(-3,3)]


def check_cuts():
    for eps in (0,1):
        x = (eps,0)
        prev,now = column(add(x,T,-1)),column(x)
        starts = [*now[:3],add(now[0],(4,2),-1),prev[-1]]
        assert list(map(phase,starts))==[6+eps,8+eps,10+eps,4+eps,4+eps]
        for i,a in enumerate(starts):
            point = arm(a,'E' if i<3 else 'N')
            win = {add(point,D[3 if i<3 else 2],j) for j in range(7)}
            billed = {pt(z,t) for col,parts in ((prev,RIGHT),(now,LEFT))
                      for z,entries in zip(col,parts) for bit,letters in entries
                      if bit==i for t in letters}
            assert billed<=win and len(billed)==(6 if i<3 else 3)
    # Every actual send tries its own ordinary partner first.
    for r,s in product(range(12),'PQ'):
        z = r,0
        q,c = owner(sent(z,s)[0])
        assert q==add(z,F,1 if s=='Q' else -1)
        assert c in ('WS' if s=='Q' else 'NE')


def station(j):
    # Symbol 2 = hit by white, 1 = both black, 0 = otherwise.
    def contact(b,w,u):
        return 2 if w.intersection(u) else int(set(u)<=b)
    def mask(w,side):
        return sum(1<<bit for bit,u in side[j] if w.intersection(u))
    forms = {}
    for colors in product('BW.',repeat=5):
        b,w = ({c for c,v in zip(ARM,colors) if v==a} for a in 'BW')
        if b and w.isdisjoint('WN'):
            continue
        if any(w.isdisjoint(u) and len(set(u)-b)<2 for u in H):
            continue
        p,q = ('NE','WS') if j<3 else ('WS','NE')
        key = contact(b,w,p),contact(b,w,q),mask(w,LEFT),mask(w,RIGHT)
        forms[key] = max(forms.get(key,-1),len(b))
    return forms


def bound():
    # The initial 2 releases the left end; the last q is unrestricted.
    dp = {(2,0,0):0}
    counts = []
    for j in range(6):
        nd = {}
        for (p,q,u,v),n in station(j).items():
            for (tail,l,r),m in dp.items():
                if tail==1 and p!=2 or p==1 and tail!=2:
                    continue
                key = q,l|u,r|v
                nd[key] = max(nd.get(key,-1),m+n)
        dp = nd
        counts.append(len(dp))
    assert counts==[12,28,56,144,320,1536]
    ties = 0
    for (_,l,r),m in dp.items():
        for prev in range(32):
            u = l|prev
            cost = 8*(u&7).bit_count()+4*(u>>3).bit_count()
            slack = cost+POT[prev]-POT[r]-m
            assert slack>=0
            ties += slack==0
    assert ties==120
    print('PASS n/8 cut potential:',counts,'final comparisons',32*len(dp),'ties',ties)


def sharp():
    # All prefixes of the same eight-step play realize just one safe omission.
    line = gap(8)[1:-1]
    groups = {owner(p)[0] for p in line}
    seq = []
    for z in sorted(groups):
        part = {lab(z,c) for q,c in map(owner,line) if q==z}
        if part=={'C'}:
            continue
        assert part in ({'W'},set('NE'))
        seq.extend([pt(z,'W' if len(part)==2 else 'N'),pt(z,'C')])
    assert len(seq)==8
    dues = incidence()
    assert all(not mark(frozenset(),frozenset(),frozenset(u))
               for entry in dues.values() for u in entry.values())
    b,w = set(),set()
    for x in seq:
        assert x not in b|w
        b.add(x)
        y = move(x,b,w)
        assert y and y not in b|w and owner(y)[0]==owner(x)[0]
        w.add(y)
        marks = set()
        for z in groups:
            a,h = (frozenset(lab(z,c) for q,c in map(owner,o) if q==z)
                   for o in (b,w))
            for (r,d),u in dues[phase(z)].items():
                if mark(a,h,frozenset(u)):
                    marks.add((r,add(center(z),d)))
        assert w.intersection(line) and marks=={(8,line[0])}
    for stones in (b,w):
        # No unrelated seven can intervene during the prefix.
        for x in stones:
            for i,d in product(range(7),D):
                assert not {add(x,d,j-i) for j in range(7)}<=stones
    assert max(sum(p[0]*d[1]-p[1]*d[0]==x*d[1]-y*d[0] for p in b)
               for x,y in b for d in D)==3
    print('PASS all eight prefixes: exactly one hit, one direct-safe, one permanent')


if __name__=='__main__':
    # The companion establishes the 2n end and the necessary mark condition.
    for name in ('check_local','geometry','sweep','price_proof'):
        if name=='check_local':
            for switched in (False,True):
                api[name](switched)
        else:
            api[name]()
    check_cuts()
    bound()
    sharp()
