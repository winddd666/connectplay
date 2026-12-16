"""Grid-free T8 spacing certificate. Offline, standard library, Python >= 3.10."""
from collections import Counter
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path

DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))
# Physical centre (1/2, 1/2); the two high-load cells are the arms' pivots.
BASE = ((0, 0), (1, 1), (0, 1), (1, 0), (-1, 1), (1, -1), (0, 2), (2, 0))
DEN = 18_000


def shift(p, d, k):
    return p[0]+k*d[0], p[1]+k*d[1]


def tile(a):
    x, y, j = a
    points = tuple((x + u, y + (1 - v if j else v)) for u, v in BASE)
    hard = {points[0], points[1]}
    tasks = [hard]
    for z in points[:2]:
        for d in DIRECTIONS:
            line = {shift(z, d, k) for k in range(-2, 3)} & set(points)
            if len(line) == 3 and line & hard == {z}:
                tasks.append(line)
    assert len(tasks) == 7
    for z in points[:2]:
        assert sorted(q for t in tasks[1:] if z in t for q in t - {z}) == sorted(points[2:])
    meets, claims = set(), set()
    for q, d, k in product(points, DIRECTIONS, range(7)):
        w = shift(q, d, -k), d
        meets.add(w)
    for w in meets:
        cells = {shift(*w, t) for t in range(7)}
        if any(task <= cells for task in tasks):
            claims.add(w)
    assert len(claims) == 36
    return points, meets, claims


def anchor(i):
    return i // 12, i // 2 % 6, i % 2


def origin(U):
    x0 = min(x for x, y, j in U)
    y0 = min(y for x, y, j in U)
    return tuple(sorted((x-x0, y-y0, j) for x, y, j in U))


def orient(U, d):
    for x, y, j in U:
        if d & 1:
            x, y = y, x
        if d & 2:
            x, j = -x, 1-j
        if d & 4:
            y, j = -y, 1-j
        yield x, y, j


def orbit(U):
    return {origin(list(orient(U, d))) for d in range(8)}


def extension():
    # Relative anchors; these four simultaneous occurrences leave a singleton.
    a, b = (0, 0, 0), (-1, 7, 0)
    c, d = (-2, 3, 0), (1, 4, 0)
    q = (a, b, c, d)
    cells = set().union(*(set(tile(i)[0]) for i in q))
    claimed = set().union(*(tile(i)[2] for i in q))
    assert len(cells) == 32
    w = ((0, 1), (0, 1))
    assert w not in claimed
    assert len({shift(*w, k) for k in range(7)} - cells) == 1
    pairs, triples = orbit((c, d)), orbit((a, c, d))
    assert len(pairs) == 4 and len(triples) == 8
    # Each middle pair has exactly two possible marked extensions. They are
    # precisely the two end tiles of one forbidden translated/reflected q.
    extensions = {}
    for u in orbit(q):
        m, = [s for s in combinations(u, 2) if origin(s) in pairs]
        x0 = min(x for x, y, j in m)
        y0 = min(y for x, y, j in m)
        ends = frozenset((x-x0, y-y0, j) for x, y, j in u if (x, y, j) not in m)
        assert extensions.setdefault(origin(m), ends) == ends
    assert set(extensions) == pairs
    for t in triples:
        m, = [s for s in combinations(t, 2) if origin(s) in pairs]
        x, y, j = next(v for v in t if v not in m)
        e = x-min(p[0] for p in m), y-min(p[1] for p in m), j
        assert e in extensions[origin(m)]
    return pairs, triples


def prepare():
    data = [tile(anchor(i)) for i in range(72)]
    windows = sorted(set().union(*(m for pts, m, c in data)))
    cells = sorted({shift(*w, k) for w in windows for k in range(7)})
    ci = {p: 1 << i for i, p in enumerate(cells)}
    wi = {w: 1 << i for i, w in enumerate(windows)}
    full = [sum(ci[shift(*w, k)] for k in range(7)) for w in windows]
    tiles = [(sum(ci[p] for p in pts), sum(wi[w] for w in m), sum(wi[w] for w in c))
             for pts, m, c in data]
    # All sets with 0/1/2 residual cells must lie in this short list.
    possible = 0
    for x, m, c in tiles:
        possible |= x
    short = [i for i, w in enumerate(full) if (w & possible).bit_count() >= 5]
    return full, tiles, short


def possible(occ, unpaid, full, short):
    forced = set()
    endpoints = 0
    for i in short:
        if not (unpaid >> i & 1):
            continue
        u = full[i] & ~occ
        if u.bit_count() <= 1:
            return False
        if u.bit_count() == 2 and u not in forced:
            if u & endpoints:
                return False
            forced.add(u)
            endpoints |= u
    if forced:
        while unpaid:
            b = unpaid & -unpaid
            unpaid ^= b
            u = full[b.bit_length()-1] & ~occ
            if (u & ~endpoints).bit_count() < 2 and not any(u & p == p for p in forced):
                return False
    return True


def arrangements(full, tiles, short):
    def visit(T, occ, touched, claims):
        yield T
        for i in range(T[-1]+1 if T else 0, len(tiles)):
            pts, hit, paid = tiles[i]
            if pts & occ:
                continue
            x, m, c = occ | pts, touched | hit, claims | paid
            if possible(x, m & ~c, full, short):
                yield from visit(T + (i,), x, m, c)
    yield from visit((), 0, 0, 0)


def flux():
    table = {}
    for row in Path(__file__).with_name("flux.txt").read_text().splitlines():
        v, *k = map(int, row.split())
        assert tuple(k) == tuple(sorted(set(k))) and k and min(k) >= 0 and max(k) < 60
        for d in (0, 2, 4, 6):
            rep = tuple(sorted(12*((4-x) if d & 2 else x) +
                               2*((5-y) if d & 4 else y) + (j ^ bool(d & 2) ^ bool(d & 4))
                               for x, y, j in map(anchor, k)))
            z = -v if d & 2 else v
            assert table.setdefault(rep, z) == z
    assert () not in table
    def edge(T):
        return table.get(tuple(i for i in T if i < 60), 0) - table.get(
            tuple(i-12 for i in T if i >= 12), 0)
    def net(T):
        tr = tuple(sorted(12*y+2*x+j for x, y, j in map(anchor, T)))
        return edge(T) + edge(tr)
    return net


def run():
    if not __debug__:
        raise RuntimeError("Assertions required. Use python3 -B check.py without -O.")
    full, tiles, short = prepare()
    pairs, triples = extension()
    divergence = flux()

    @lru_cache(None)
    def adjustment(I):
        U = tuple(map(anchor, I))
        nu = 1
        for v in (0, 1):
            a = [p[v] for p in U]
            nu *= 6 - max(a) + min(a)
        common = tiles[I[0]][2]
        for i in I[1:]:
            common &= tiles[i][2]
        marker = int(origin(U) in (pairs if len(I) == 2 else triples))
        # Signs: score subtracts pairs, adds triples. Move the forbidden
        # extension cut to the LHS with multiplier 41/50.
        z = (DEN*common.bit_count() - (DEN*41//50)*marker)
        assert z % nu == 0
        return z // nu

    counts = Counter()
    best = 0
    for T in arrangements(full, tiles, short):
        counts[len(T)] += 1
        z = DEN*52*len(T)//(5*36)
        z -= sum(map(adjustment, combinations(T, 2)))
        z += sum(map(adjustment, combinations(T, 3)))
        z -= divergence(T)
        assert 50*z <= 39*DEN, (T, z)
        best = max(best, z)
    print("Local configurations:", sorted(counts.items()), "total", sum(counts.values()))
    assert sum(counts.values()) == 28923 and 50*best == 39*DEN
    print("PASS, local excess <= 39/50; T8 + low background <= 14759/14760.")


if __name__ == "__main__":
    run()
