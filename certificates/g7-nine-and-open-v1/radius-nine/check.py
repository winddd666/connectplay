"""Empty-plane pure blocking: a distance-two-or-longer payment by turn 9."""
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from hashlib import sha256
import sys

if not __debug__:
    raise SystemExit('Enable assertions.')

# Footprint: row heights -7 to 7, x coordinates -8 to 8.
SHAPE = """
...#####.###.....
...#########.....
...#############.
...#############.
.###############.
.###############.
.###############.
#.#############.#
.###############.
.###############.
.###############.
.#############...
.#############...
.....#########...
.....###.#####...
""".split()
NEAR = (0, 1, 1j, 1+1j, -1+1j, -1, -1j, -1-1j, 1-1j)
TURN = (1, 1j, -1, -1j)
assert len(SHAPE) == 15 and all(len(row) == 17 for row in SHAPE)
T = {x-8+(y-7)*1j for y,row in enumerate(SHAPE)
     for x,t in enumerate(row) if t == '#'}


def residue(z):
    return int(z.real - 28*z.imag) % 211


reps = {residue(z):z for z in T}
assert len(T) == len(reps) == 191
inner = {z for z in T if all(reps.get(residue(z+d), z+d) == z+d for d in NEAR)}
assert len(inner) == 153


@lru_cache(None)
def lines(p):
    return [tuple(p+(j-k)*d for j in range(7))
            for d in (1, 1j, 1+1j, 1-1j) for k in range(7)]


def finish(e, b, w):
    if any(z in w for z in e):
        return False
    g = tuple(z for z in e if z not in b)
    if len(g) > 4 or any(x-y in NEAR for x,y in combinations(g,2)):
        return False
    if len(g) <= 3:
        # All except possibly the winning move are inner.
        return all(all(z*r in T for z in e) and
                   sum(z*r not in inner for z in g) <= 1 for r in TURN)
    assert g == e[::2]
    d = e[1]-e[0]
    assert all(z not in w for z in (e[0]-d, e[-1]+d))
    # Only the two middle holes are played in a surviving history.
    return all(all(z*r in T for z in e) and g[1]*r in inner and
               g[2]*r in inner and
               ((e[0]-d)*r in T or (e[-1]+d)*r in T) for r in TURN)


def replay(recipes, i, b, w):
    x,y,*go = recipes[i]
    assert (x%2, y%2) == (0,0) and len(go) == 9
    p = x+y*1j
    assert p not in b|w and all(p*r in inner for r in TURN)
    b = b|{p}
    assert len(b) <= 7
    # Quarter-turns on first reply. Pass there is simulated by gifting E.
    if len(b) == 1:
        assert p == 0
    count = 0
    for d,v in zip(NEAR,go):
        if (len(b) == 1 and d not in (1,1+1j)) or p+d in w:
            continue
        assert d == 0 or p+d not in b
        w1 = w|{p+d} if d else w
        if v:
            assert 0 < v < i
            count += replay(recipes, v, b, w1)
        else:
            assert any(finish(e,b,w1) for e in lines(p))
            count += 1
    return count


if __name__ == '__main__':
    folder = Path(__file__).resolve().parent
    if len(sys.argv) > 1:
        source = Path(sys.argv[1])
    elif (folder/'moves.txt').exists():
        source = folder/'moves.txt'
    else:
        source = folder.parent.parent/'g7-planning-gates-v1'/'radius-one-eleven'/'moves.txt'
    table = source.read_bytes()
    assert sha256(table).hexdigest() == (
        'b8fa6b84f2a316a6f1749db925f97662f29d4e441ff7700c47328e697dbe04d6')
    words = [None] + [tuple(map(int,row.split())) for row in table.splitlines()]
    print('residues', len(T), 'interior',len(inner), 'recipes',len(words)-1)
    leaves = replay(words,len(words)-1,set(),set())
    assert leaves == 91917
    print('setup leaves', leaves)
    print('Pure blocking: by B9/W9, pay at distance >=2 or lose; spatial density >=1/211.')
