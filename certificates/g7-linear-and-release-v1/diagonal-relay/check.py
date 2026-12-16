"""Physical diagonal ledger, fresh-station reserves and seeded relay."""
from functools import lru_cache
from itertools import product

# One period of station prototypes. Bit j is the j-th point in the row.
GROUPS = (
    (((4, 2), (5, 3), (5, 2), (6, 2), (4, 3), (4, 4), (3, 3), (5, 1), (7, 2), (8, 1), (5, 0), (6, 1)),
     (3, 768, 42, 49, 82, 3328, 269, 1158, 2688)),
    (((4, -3), (5, -2), (5, -3), (6, -3), (4, -2), (4, -1), (3, -2), (5, -4), (3, 1), (4, 0), (2, -2), (3, -1)),
     (3, 768, 13, 42, 134, 3584, 561, 1106, 2368)),
    (((8, -1), (9, -2), (9, -1), (10, -1), (8, -2), (8, -3), (7, -2), (9, 0)),
     (3, 13, 42, 49, 82, 134, 193)),
    (((1, 0), (2, -1), (2, 0), (3, 0), (1, -1), (1, -2), (0, -1), (2, 1)),
     (3, 13, 42, 49, 82, 134, 193)),
    (((6, -4), (7, -5), (7, -4), (8, -4), (6, -5), (6, -6), (5, -5), (7, -3)),
     (3, 13, 42, 49, 82, 134, 193)),
    (((6, 0), (7, -1), (7, 0), (8, 0), (6, -1), (6, -2), (5, -1), (7, 1)),
     (3, 13, 42, 49, 82, 134, 193)),
    (((3, 2), (4, 1)),
     (3,)),
    (((3, -3), (4, -4)),
     (3,)),
)

DX = ((1,0),(0,1),(1,1),(1,-1))
T = (6,-6)


def move(u, d, t):
    return (u[0]+t*d[0], u[1]+t*d[1])


def seven(d, u):
    return frozenset(move(u, d, k) for k in range(7))


def shift(q, n):
    return move(q, T, n)


def label(q):
    x,y = q
    return 6*((x+y)%10) + ((x-y)%12)//2


def key(s):
    x,y = min(s)
    return label((x,y)), tuple(sorted((a-x,b-y) for a,b in s))


def mirror(q):
    x,y = q
    return (y+7,x-2)


def local(mask, points):
    return frozenset(p for j,p in enumerate(points) if mask & (1<<j))


def bits(mask):
    while mask:
        yield mask & -mask
        mask &= mask-1


@lru_cache(None)
def safe(f):
    if not f:
        return True
    if min(e.bit_count() for e in f) < 2:
        return False
    active = 0
    for e in f:
        active |= e
    for b in bits(active):
        if not any(safe(after(f,b,w)) for w in bits(active ^ b)):
            return False
    return True


def after(f,b=0,w=0):
    return frozenset(e & ~b for e in f if not e & w)


def mask(i,*labels):
    ps = [label(p) for p in GROUPS[i][0]]
    return sum(1 << ps.index(x) for x in labels)


def geometry():
    pos = {label(p):(i,j,p) for i,(ps,_) in enumerate(GROUPS) for j,p in enumerate(ps)}
    assert len(pos) == sum(len(ps) for ps,_ in GROUPS) == 60
    duties = [local(e,ps) for ps,f in GROUPS for e in f]
    assert len(duties) == len({key(e) for e in duties}) == 48
    assert {key(tuple(map(mirror,e))) for e in duties} == {key(e) for e in duties}
    gaps = set()
    counts = []
    for d in DX:
        covered = 0
        for i,j,p in pos.values():
            z = seven(d,p)
            by_station = {}
            for x,y in z:
                k,l,(a,b) = pos[label((x,y))]
                ref = k,x-a,y-b
                by_station[ref] = by_station.get(ref,0) | (1<<l)
            if any(e & m == e for (k,_,_),m in by_station.items() for e in GROUPS[k][1]):
                covered += 1
            else:
                gaps.add(key(z))
        counts.append(covered)
    assert counts == [57,57,60,58]
    assert {key(tuple(map(mirror,seven(d,p)))) for d in DX for _,_,p in pos.values()
            if key(seven(d,p)) in gaps} == gaps
    print('old physical coverage', counts, '=', sum(counts), '/240')
    return gaps


def inventory():
    # Keep every other short obligation of this station. Which first
    # hits on a released duty can be answered entirely outside it?
    spare = {}
    for i,(ps,fs) in enumerate(GROUPS):
        f = frozenset(fs)
        assert safe(f)
        for e in f:
            a = tuple(sorted(label(p) for p in local(e,ps)))
            viable = tuple(sorted(label(ps[b.bit_length()-1]) for b in bits(e)
                                  if safe(after(f-{e}, b))))
            if viable:
                spare[a] = viable
    assert spare == {(36,42,49):(36,), (10,16,21):(10,), (3,4):(3,4),
                     (30,31):(30,31), (25,26):(25,26), (56,57):(56,57)}
    print('single releases with a first-hit reserve:', sorted(spare.items()))


def relay(gaps):
    h = [seven((1,0),(x,1)) for x in (0,1,6)]
    assert len(set(map(key,h))) == 3 and all(key(s) in gaps for s in h)
    q = (7,2)
    p = lambda k: move(q, (1,-1), k)
    assert (p(1),p(2),p(-5),p(-4)) == ((8,1),(9,0),shift((8,1),-1),shift((9,0),-1))
    f = frozenset(GROUPS[0][1])
    b56,b57,w44 = [mask(0,j) for j in (56,57,44)]
    pair = b56 | b57
    bridge = mask(0,38,44)
    assert pair in f and local(pair,GROUPS[0][0]) == {p(0),p(1)}
    assert local(bridge,GROUPS[0][0]) == h[0] & h[1] & set(GROUPS[0][0])
    assert (p(1) in h[2] and (6,1) in set.intersection(*map(set,h))
            and local(w44,GROUPS[0][0]) == {(6,1)})
    # Left and right white anchors cover every actual seven using the pair.
    for a,r in product(range(-5,0),range(2,7)):
        if r-a <= 7:
            assert all({p(a),p(r)} & seven((1,-1),p(t)) for t in range(-5,1))
    # First hit can cross stations; 57 can also insure H0 and H1.
    crop = f-{pair}
    assert all(safe(after(crop,b)) for b in (b56,b57))
    assert safe(after(crop|{bridge},b57))
    assert not safe(after(crop|{bridge},b56))
    assert not safe(f|{bridge})
    # Either first hit, followed by the other, allows W44.
    assert safe(after(crop|{bridge},pair,w44))
    # A fresh receiving station with W57 simultaneously covers H6 and
    # can add the bridge without retracting any duty.
    assert safe(after(f|{bridge},0,b57))
    # Reach the right seed W58 under the ordinary 8-cell local rules.
    assert local(mask(2,58),GROUPS[2][0]) == {p(2)}
    a = after(GROUPS[2][1],mask(2,46),mask(2,47))
    assert safe(a)
    assert safe(after(a,mask(2,34),mask(2,58)))
    # At each step the neighbouring seed lies four steps behind this pair.
    assert shift(p(2),-1) == p(-4)
    print('seed, propagation, two-station closeout and both-black follow-up PASS')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('run without -O')
    gap_set = geometry()
    inventory()
    relay(gap_set)
