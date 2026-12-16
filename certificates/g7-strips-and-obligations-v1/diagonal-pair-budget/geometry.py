"""The W10 #6 and W12 #5 tables; masks use each group's own bit order."""
from collections import Counter
from itertools import product

# #6, constructions/verify_phase1.py, d_w10_groups
RING_DUTIES=(3,13,42,49,82,134,193)
W10 = [
        (((0, -14), (1, -13), (1, -14), (2, -14), (0, -13), (0, -12), (-1, -13), (1, -15), (3, -14), (4, -15), (1, -16), (2, -15)),
         (3, 768, 42, 49, 82, 3328, 269, 1158, 2688)),
        (((0, -19), (1, -18), (1, -19), (2, -19), (0, -18), (0, -17), (-1, -18), (1, -20), (-1, -15), (0, -16), (-2, -18), (-1, -17)),
         (3, 768, 13, 42, 134, 3584, 561, 1106, 2368)),
        (((0, -33), (1, -34), (1, -33), (2, -33), (0, -34), (0, -35), (-1, -34), (1, -32)), RING_DUTIES),
        (((0, -49), (1, -50), (1, -49), (2, -49), (0, -50), (0, -51), (-1, -50), (1, -48)), RING_DUTIES),
        (((0, -58), (1, -59), (1, -58), (2, -58), (0, -59), (0, -60), (-1, -59), (1, -57)), RING_DUTIES),
        (((0, -54), (1, -55), (1, -54), (2, -54), (0, -55), (0, -56), (-1, -55), (1, -53)), RING_DUTIES),
        (((0, -25), (1, -26)), (3,)),
        (((0, -30), (1, -31)), (3,)),
    ]
# #5, diagonal-twelve/check.py
OLD = (
    ((0,1),(1,2)),
    ((4,-4),(5,-3)),
    ((4,4),(5,5),(5,4),(6,4),(4,5),(4,6),(3,5),(5,3)),
    ((1,1),(2,0),(2,1),(3,1),(1,0),(1,-1),(0,0),(2,2)),
    ((2,7),(3,6),(3,7),(4,7),(2,6),(2,5),(1,6),(3,8)),
    ((0,11),(1,10)),
    ((2,-2),(3,-3)),
    ((1,7),(2,8)),
    ((1,8),(2,9)),
    ((3,-2),(4,-1),(4,-2),(5,-2),(3,-1),(3,0),(2,-1),(4,-3)),
    ((0,4),(1,5),(1,4),(2,4),(0,5),(0,6),(-1,5),(1,3)),
    ((3,2),(4,3),(4,2),(5,2),(3,3),(3,4),(2,3),(4,1)),
)
D=((1,0),(0,1),(1,1),(1,-1))
RING=(3,13,42,49,82,134,193)
GROUPS=(((1,1),(4,0),(6,1)),((3,1),(5,0),(8,0)))+tuple(
    ((j,0),) for j in (0,2,7,9,10,11))
SWITCH=((3,12,53,168,196,328,1560,2562,3073),
        (3,13,42,134,338,1600,2097,2816,3072))
GAPS={(0,3,-3),(0,3,3),(0,4,3),(1,1,4),(1,1,9),(1,1,10),(2,2,0),(2,3,6)}
g5=[(tuple((x+j,y+11*j) for i,j in zero for x,y in OLD[i]), SWITCH[h] if h<2 else (RING if len(OLD[zero[0][0]])>2 else (3,))) for h,zero in enumerate(GROUPS)]


def add(p, v):
    return p[0] + v[0], p[1] + v[1]


def sub(p, v):
    return p[0] - v[0], p[1] - v[1]


def step(p, d, k):
    return p[0] + k*d[0], p[1] + k*d[1]


def tag(p):
    """Class modulo (6,-6) and (5,5), in W10 coordinates."""
    x, y = p
    a, r = divmod(x + y, 10)
    return r, (x - 5*a) % 6


def shape(points):
    a = min(points)
    return (tag(a), tuple(sorted(sub(x, a) for x in points)))


def rot(p):
    x, y = p
    return 5-y, 1+x


def line(p, d):
    return tuple(step(p, d, k) for k in range(7))


def points(q, mask):
    return tuple(t for i, t in enumerate(q) if mask >> i & 1)


def families(groups):
    blocks = set()
    for cells, duties in groups:
        blocks.add((shape(cells), tuple(sorted(shape(points(cells, m)) for m in duties))))
    return blocks


def check():
    w12 = [(tuple(rot(q) for q in cells), f) for cells, f in g5]
    assert families(w12) == families(W10)
    assert len({tag(q) for cells, f in W10 for q in cells}) == 60
    assert sum(len(q) for q, f in W10) == 60
    assert sum(len(f) for q, f in W10) == 48
    assert tag((5, 5)) == tag((-11, 1)) == (0, 0)
    owners = {tag(q): (i, j, q) for i, (cells, _) in enumerate(W10)
              for j, q in enumerate(cells)}
    misses = set()
    counts = Counter()
    for k, d in enumerate(D):
        for r, h in product(range(10), range(6)):
            w = line((h, r-h), d)
            fragments = Counter()
            for t in w:
                i, j, original = owners[tag(t)]
                fragments[i, sub(t, original)] |= 1 << j
            if any(u & m == m for (i, _), u in fragments.items() for m in W10[i][1]):
                counts[k] += 1
            else:
                misses.add(shape(w))
    assert tuple(counts[i] for i in range(4)) == (57, 57, 60, 58)
    assert len(misses) == 8
    assert misses == {shape(tuple(rot(q) for q in line((x, y), D[d])))
                      for d, x, y in GAPS}
    print('W12 -> W10: 8 groups, 48 duties, 8 gaps identical; H/V/NE/SE = 57/57/60/58')


if __name__ == '__main__':
    check()
