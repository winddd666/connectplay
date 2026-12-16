"""Nested comparison with collinear internal duties; standard library."""
from collections import defaultdict, Counter
from itertools import product
from hashlib import sha256
from pathlib import Path
import runpy
if not __debug__:
    raise RuntimeError('run without -O')
sibling = Path(__file__).resolve().parents[1] / 'nested-infinite' / 'check.py'
assert sha256(sibling.read_bytes()).hexdigest() == 'c77bc5d510912cff9cc4acd81e334c31418c532c505afda344eb3ff2a1fbc446'
D = runpy.run_path(str(sibling))
terms = D['terms']


def model(t, left):
    """Bounded-degree gate model. A lock is a list of three token IDs."""
    cursor = 9

    def fresh():
        nonlocal cursor
        cursor += 1
        return cursor - 1
    goals = []
    sinks = defaultdict(list)

    def put(*p):
        assert len(p) == len(set(p))
        goals.append(tuple(p))

    def incoming(clauses):
        """The same three mandatory pairs fire on any incoming clause."""
        z = [fresh() for _ in range(3)]
        for v in z:
            mate = fresh()
            for a in clauses:
                put(*a, v, mate)
        return z

    def merge(clauses):
        if clauses == [None] or clauses == [[]]:
            return []
        while len(clauses) > 1:
            clauses.append(incoming([clauses.pop(), clauses.pop()]))
        return incoming(clauses)

    def walk(t, prefix=None):
        if isinstance(t, str):
            sinks[t].append(prefix)
            return
        k = [] if prefix is None else incoming([prefix])
        op, l, r = t
        g, x, y, p, q = [fresh() for _ in range(5)]
        put(*k, g, x, y)
        put(*k, g, x, p)
        put(*k, g, y, q)
        if op == 'j':
            put(*k, x, y)
        z = incoming([k + [g]])
        walk(l, z + [x])
        walk(r, z + [y])
    walk(t)
    a, b, c, pads = (2, 1, 0, [3]) if left else (6, 7, 8, [4, 5])
    X, Y = (fresh(), fresh())
    extra = []
    common = []
    for label, clauses in sinks.items():
        key = merge(clauses)
        common.append(key)
        if label in 'BDF':
            extra.append(key)
        if label == 'A':
            put(*key, a, b)
        if label == 'D':
            put(*key, b, c, Y)
        if label == 'E':
            put(*key, a, c)
        if label == 'F':
            put(*key, a, c, Y)
    if extra:
        put(*merge(extra), b, X)
    k = merge(common)
    for pad in pads:
        put(*k, pad, fresh())
    return goals


def step(origin, dx, dy, k):
    return (origin[0] + dx * k, origin[1] + dy * k)


def short(wire, q):
    """Straight axis segment, no obstacles."""
    px, py = wire[-1][0]
    x, y = q
    assert x == px or y == py
    L = max(abs(px - x), abs(py - y))
    dx = (x > px) - (x < px)
    dy = (y > py) - (y < py)
    while L:
        assert L >= 2
        d = min(L, 6) if L != 7 else 5
        wire.append((step((px, py), dx, dy, d), step((px, py), dx, dy, d - 1)))
        px += d * dx
        py += d * dy
        L -= d


def origin_ray(p, dx, dy, j, extra=0):

    def t(i):
        return step(p, dx, dy, i)
    w = [(t(4 + j), t(1 + j))]
    for k in range(extra + 1):
        d = 8 + 2 * j + 6 * k
        w.append((t(d), t(d - 1)))
    return w


def collinear(z):
    assert len(z) == len(set(z)), z
    x, y = zip(*z)
    return max(x) - min(x) <= 6 and max(y) - min(y) <= 6 and any((len({a * u + b * v for u, v in z}) == 1 for a, b in ((1, 0), (0, 1), (1, 1), (1, -1))))


def finish(bundle, core):
    """Route each top socket to y=150, skipping occupied points."""
    used = set(core)
    wires = [v for q in bundle for v in bundle[q]]
    for v in wires:
        for pair in v:
            for a in pair:
                assert a not in used, (a, v)
                used.add(a)
    assert len(wires) == len({v[-1][0][0] for v in wires})
    for v in wires:
        x, y = v[-1][0]
        trail = {y: []}
        for j in range(y + 1, 151):
            if (x, j) in used:
                continue
            for k in range(j - 6, j - 1):
                if k not in trail:
                    continue
                w = next((i for i in range(k + 1, j) if (x, i) not in used), None)
                if w != None:
                    trail[j] = trail[k] + [((x, j), (x, w))]
                    break
        assert 150 in trail, (x, y, sorted((i for u, i in used if u == x)))
        v.extend(trail[150])
    for p, paths in bundle.items():
        for wire in paths:
            s = p
            for q, r in wire:
                assert collinear((s, q, r))
                s = q
    return bundle


def normal():
    paths = []
    for dx, dy in product((-1, 0, 1), repeat=2):
        if not dx and (not dy):
            continue
        for j in range(3):
            w = origin_ray((0, 0), dx, dy, j)
            x, y = w[-1][0]
            if dx == 0:
                short(w, (dy * (2 + 2 * j), y))
            elif dy == 1:
                short(w, (x + 6 * dx, y))
            elif dy == -1:
                short(w, (x - 5 * dx, y))
            paths.append(w)
    return finish({(0, 0): paths}, [(0, 0)])[0, 0]


def fixed():
    """Shared packed tile, without using the opposite half-plane."""
    bundles = defaultdict(list)

    def launch(x, dx, dy, j, n, out):
        w = origin_ray((x, 0), dx, dy, j, n)
        short(w, (out, w[-1][0][1]))
        bundles[x, 0].append(w)
    for s in (-1, 1):
        a = 0 if s == -1 else 8
        e = 1 if s == -1 else 8
        for j in range(3):
            launch(e, s, 1, j, 0, a + s * (50 - j))
            for t in range(3):
                launch(a - s * t, s, -1, j, t, a + s * (85 + 3 * t + j))
            for t in range(4 if s == -1 else 5):
                if s == -1 and t == j == 0:
                    continue
                launch(a - s * t, 0, 1, j, t + 1, a + s * (30 - 3 * t - j))
    launch(0, -1, 0, 0, 0, -65)
    return finish(bundles, [(x, 0) for x in range(9)])


def cross(u, v, y):
    assert v - u >= 2
    while v > u:
        d = min(v - u, 6) if v - u != 7 else 5
        yield ((u + d, y), (u + d - 1, y))
        u += d


def rise(u, y, t):
    """Vertical wires avoid every strictly intermediate multiple-of-six row."""
    assert y % 6 == t % 6 == 0 and y < t
    for k in range(y, t, 6):
        yield ((u, k + 3), (u, k + 2))
    yield ((u, t), (u, t - 1))


def sites(left, h):
    fixed_ports = fixed()
    universal = normal()

    def turn(p):
        x, y = p
        return (-x if left else x - 8, y)
    loc = {x: turn((x, 0)) for x in range(9)}
    rays = {x: [[(turn(q), turn(r)) for q, r in wire] for wire in w] for (x, _), w in fixed_ports.items()}
    for i, z in enumerate(sorted({v for e in h for v in e if v >= 9})):
        u = 140 + 50 * i
        loc[z] = (u, 0)
        rays[z] = [[((u + x, y), (u + s, t)) for (x, y), (s, t) in v] for v in universal]
    return (loc, rays, 190 + 50 * (len(loc) - 9))


def instances(left, h):
    """Oriented coordinates u=-x on the left and u=x-8 on the right."""
    loc, rays, start = sites(left, h)
    N = sum((3 * len(e) for e in h))
    Y = 156 + 6 * N
    walk = 0
    for j, e in enumerate(h):
        station = start + 60 * j
        terminals = []
        for k in range(3):
            base = station + 12 * k
            spine = None
            for i, z in enumerate(e):
                wires = rays[z].pop()
                yield ('leaf', z, *wires[0])
                at = wires[0][0]
                for r, s in wires[1:]:
                    yield ('one', at, r, s)
                    at = r
                lane = base + (1, -1, -2, -3, 2, 3)[i]
                level = 156 + 6 * walk
                walk += 1
                gy = Y + 6 * max(0, i - 1)
                for fn in (rise(at[0], 150, level), cross(at[0], lane, level), rise(lane, level, gy)):
                    for r, s in fn:
                        yield ('one', at, r, s)
                        at = r
                if spine is None:
                    spine = at
                    continue
                if spine[1] < gy:
                    for r, s in rise(spine[0], spine[1], gy):
                        yield ('one', spine, r, s)
                        spine = r
                cp = base + 1 - i % 2
                mp = next((a for a in range(base - 3, base + 4) if a not in (cp, lane, spine[0])))
                yield ('two', spine, at, (cp, gy), (mp, gy))
                spine = (cp, gy)
            into = station + 36 + k
            row = Y + 36 + 6 * k
            for fn in (rise(spine[0], spine[1], row), cross(spine[0], into, row), rise(into, row, Y + 60)):
                for r, s in fn:
                    yield ('one', spine, r, s)
                    spine = r
            terminals.append(spine)
        assert terminals == [(station + 36 + k, Y + 60) for k in range(3)]
        yield ('terminal', *terminals + [(station + 36 + k, Y + 60) for k in range(3, 7)])
END = (11, 21, 46, 102)


def materialize(left, h):
    """Convert tagged assembly instructions back to physical coordinates."""
    loc = {x: (x, 0) for x in range(9)}

    def direct(z):
        x, y = z
        return (-x if left else x + 8, y)
    for i, z in enumerate(sorted({v for e in h for v in e if v >= 9})):
        loc[z] = direct((140 + 50 * i, 0))
    for kind, *pts in instances(left, h):
        if kind == 'leaf':
            yield (loc[pts[0]], direct(pts[1]), direct(pts[2]))
        elif kind == 'terminal':
            for m in END:
                yield tuple((direct(pts[i]) for i in range(7) if m >> i & 1))
        else:
            yield tuple((direct(q) for q in pts))


def audit(left, h):
    """Consume each selector once; rebuild its leaf set while checking geometry."""
    loc, _, _ = sites(left, h)
    pool = {loc[i] for e in h for i in e}
    saved = Counter()
    debt = {}

    def fresh(q):
        assert q not in pool, q
        pool.add(q)

    def req(q):
        assert q in debt, q
        return debt.pop(q)
    for kind, *pts in instances(left, h):
        if kind == 'terminal':
            for q in pts[3:]:
                fresh(q)
            assert collinear(pts)
            z = [req(p) for p in pts[:3]]
            assert z[0] == z[1] == z[2]
            saved[z[0]] += 1
            continue
        a, b = pts[-2:]
        fresh(a)
        fresh(b)
        if kind == 'leaf':
            x = pts[0]
            pts[0] = loc[x]
            debt[a] = frozenset({x})
        else:
            cs = [req(q) for q in pts[:-2]]
            debt[a] = frozenset().union(*cs)
            assert len(debt[a]) == sum(map(len, cs))
        assert collinear(pts), pts
    assert not debt
    assert saved == Counter(map(frozenset, h))
    assert min((q[0] for q in pool)) >= (-3 if left else -4)
    return len(pool)


def terminal_checks():
    white = D['white']
    for i in range(7):
        assert white(tuple((e & ~(1 << i) for e in END)))
    for i in range(7):
        assert not white(tuple((e & ~7 for e in END if not e & 1 << i)))
    print('three-root terminal: 7 single early hits survive; 7 late blocks fail')


def audit_sockets():
    normal_ports, boundary_ports = (normal(), fixed())
    assert len(normal_ports) == 24
    assert sum(map(len, normal_ports)) == 677
    assert [len(boundary_ports[x, 0]) for x in range(9)] == [6, 9, 6, 3, 3, 3, 6, 6, 9]
    assert sum((len(wire) for bunch in boundary_ports.values() for wire in bunch)) == 1807

    def verify(groups, old, start):
        seen = set(old)
        exits = set()
        for origin, wires in groups.items():
            for wire in wires:
                prev = origin
                for q, r in wire:
                    assert collinear((prev, q, r)) and q not in seen and (r not in seen)
                    seen.update((q, r))
                    for a, b in (q, r):
                        assert -24 <= b <= 150
                        if start:
                            u = -a if origin[0] <= 3 else a - 8
                            assert (-3 if origin[0] <= 3 else -4) <= u <= 93
                        else:
                            assert abs(a) <= 18
                    prev = q
                assert prev[1] == 150 and prev[0] not in exits
                exits.add(prev[0])
        return len(seen)
    assert verify({(0, 0): normal_ports}, [(0, 0)], False) == 1355
    assert verify(boundary_ports, [(i, 0) for i in range(9)], True) == 3623
    print('24 separate universal outputs; 51 contiguous-line outputs across the cut')


def audit_program():
    limits = (2, 3, 2, 1, 1, 1, 2, 2, 3)
    for n in (0, 1, 2, 3, 5, 8, 13):
        for left, pair in zip((True, False), terms(n, n)):
            for expression in pair:
                h = model(expression, left)
                deg = Counter((z for e in h for z in e))
                assert max(deg.values()) <= 8
                assert all((deg[i] <= w for i, w in enumerate(limits)))
                assert all((deg[x] == 0 for x in range(9) if (x < 4) != left))
                assert all((2 <= len(e) <= 6 and len(set(e)) == len(e) for e in h))
                if not n:
                    audit(left, h)
    for rank in range(2, 7):
        h = [tuple(range(9 + j, 9 + j + rank)) for j in range(8)]
        audit(True, h)
    h = [(9, 10 + i) for i in range(8)]
    assert audit(False, h) > 0
    print('program rank <=6, degree <=8; streaming layout replay on leaves and sockets')


def board(n, m, i=0, j=0):
    """Yield every internal short duty, then precisely three target sevens."""
    left, right = terms(n, m)
    yield from materialize(True, model(left[i], True))
    yield from materialize(False, model(right[j], False))
    for x in range(3):
        yield tuple(((u, 0) for u in range(x, x + 7)))


def main():
    D['boundaries']()
    D['induction']()
    terminal_checks()
    audit_sockets()
    audit_program()
    short = Counter()
    for e in board(0, 0):
        assert collinear(e)
        short[len(e)] += 1
    assert set(short) == {3, 4, 7} and short[7] == 3
    print('L0/R0: numbers of duties by size', dict(sorted(short.items())))
if __name__ == '__main__':
    main()
