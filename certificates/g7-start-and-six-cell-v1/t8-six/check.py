"""Grid-free T8 spacing certificate. Offline, standard library, Python >= 3.10."""
from bisect import bisect_left
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations, permutations, product
from pathlib import Path

DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))
# Physical centre (1/2, 1/2); the two high-load cells are the arms' pivots.
BASE = ((0, 0), (1, 1), (0, 1), (1, 0), (-1, 1), (1, -1), (0, 2), (2, 0))
DEN = 63_000


def shift(p, d, k):
    return p[0]+k*d[0], p[1]+k*d[1]


@lru_cache(None)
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


def project(T, d, w=6):
    U = list(orient(T, d))
    return tuple(sorted((x + ((w-1) if d & 2 else 0),
                         y + (5 if d & 4 else 0), j) for x, y, j in U))


def minor(T):
    A = min(project(T, d, 5) for d in (0, 4))
    B = min(project(T, d, 5) for d in (2, 6))
    return min(A, B), int(A < B) - int(A > B)


def local():
    full, tiles, short = prepare()
    pairs, triples = extension()
    boxes = list(arrangements(full, tiles, short))
    assert len(boxes) == 28923
    forms, charts = set(), set()
    oriented = {}
    for S in boxes:
        T = tuple(map(anchor, S))
        key, sign = minor(tuple(a for a in T if a[0] < 5))
        if sign:
            forms.add(key)
        if all((3, 3) not in tile(a)[0] for a in T):
            key = min(project(T, d) for d in range(8))
            oriented[T] = key
            charts.add(key)
    assert (len(forms), len(charts), len(oriented)) == (1884, 2070, 15931)
    data = Path(__file__).with_name("values.txt").read_text().strip().split("\n\n")
    av, bv = [list(map(int, row.split())) for row in data]
    f = dict(zip(sorted(forms), av, strict=True))
    q = dict(zip(sorted(charts), bv, strict=True))
    assert min(q.values()) >= 0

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
        # Compute local inequality in units of 1/(2*DEN).
        z = 2*(DEN*common.bit_count() - (DEN*127//175)*marker)
        assert z % nu == 0
        return z // nu

    @lru_cache(None)
    def weight(t):
        k, sign = minor(t)
        return f[k]*sign if sign else 0

    def edge(t):
        left = tuple((x, y, j) for x, y, j in t if x < 5)
        right = tuple((x-1, y, j) for x, y, j in t if x > 0)
        return weight(left)-weight(right)

    best = 0
    for S in boxes:
        T = tuple(map(anchor, S))
        z = 2*DEN*52*len(T)//(5*36)
        z -= sum(map(adjustment, combinations(S, 2)))
        z += sum(map(adjustment, combinations(S, 3)))
        z -= 2*(edge(T)+edge(project(T, 1)))
        if T in oriented:
            z += 2*q[oriented[T]]
        best = max(best, z)
    assert 175*best == 2*DEN*138
    print("6x6 layouts:", len(boxes), "free charts:", len(oriented), "peak: 138/175")
    return sorted((q[k], tuple((x-3, y-3, j) for x, y, j in s))
                  for s, k in oriented.items() if 5*q[k] < 9*DEN)


def freeforms():
    # Three pairwise crossing lines, each has its two joints and one tip.
    # The hard pair joins two tips, or one tip and the opposite joint.
    def draw(H, pos, slack, paid):
        if not H:
            assert len(pos) == 6
            yield tuple(sorted(pos.values())), tuple(sorted(paid))
            return
        e = H[0]
        a = next(v for v in e if v in pos)
        active = [v for v in e if v not in pos]
        for miss, d in product(range(slack+1), DIRECTIONS):
            span = len(e)-1+miss
            for i in range(span+1):
                p = shift(pos[a], d, -i)
                row = {shift(p, d, k) for k in range(span+1)}
                if any(pos[x] not in row for x in e if x in pos):
                    continue
                for group in permutations(row-set(pos.values()), len(active)):
                    v = pos | dict(zip(active, group))
                    if not {p, shift(p, d, span)} <= {v[x] for x in e}:
                        continue
                    wins = {(shift(p, d, -k), d) for k in range(7-span)}
                    if len(paid & wins)+miss <= slack:
                        yield from draw(H[1:], v, slack-miss-len(paid & wins), paid | wins)

    def image(pts, wins, d):
        def act(p):
            x, y = p
            if d & 1:
                x, y = y, x
            return (-x if d & 2 else x, -y if d & 4 else y)
        x0, y0 = min(map(act, pts))
        def place(p):
            x, y = act(p)
            return x-x0, y-y0
        def tr(w):
            a, b = sorted((place(w[0]), place(shift(*w, 6))))
            return a, ((b[0]-a[0])//6, (b[1]-a[1])//6)
        return tuple(sorted(map(place, pts))), tuple(sorted(map(tr, wins)))

    reps = set()
    for pair in ((3, 4), (3, 2)):
        H = ((0, 1, 3), (1, 2, 4), (0, 2, 5), pair)
        for pts, wins in draw(H, {0: (0, 0)}, 1, set()):
            reps.add(min(image(pts, wins, d) for d in range(8)))
    assert Counter(len(w) for x, w in reps) == {20: 31, 21: 13}
    return sorted(reps)


def verify_stations(charts, stations):
    # Candidate observations for one free site, sorted by nondecreasing tariff.
    cost = [v for v, s in charts]
    occ = defaultdict(int)
    positions = []
    for i, (v, s) in enumerate(charts):
        positions.append(s)
        for a in s:
            for p in tile(a)[0]:
                occ[p] |= 1 << i

    @lru_cache(None)
    def cheap(limit):
        return (1 << bisect_left(cost, limit))-1

    def move(t, delta):
        x, y = delta
        return tuple((a+x, b+y, j) for a, b, j in t)

    def crop(t, delta):
        x, y = delta
        return tuple((a, b, j) for a, b, j in t if -3 <= a-x < 3 and -3 <= b-y < 3)

    @lru_cache(None)
    def common(delta):
        back = -delta[0], -delta[1]
        table = defaultdict(int)
        for j, t in enumerate(positions):
            table[move(crop(t, back), delta)] |= 1 << j
        return table

    def low(v):
        return cost[(v & -v).bit_length()-1]

    @lru_cache(None)
    def charged(i, p):
        return set().union(*(tile(a)[2] for a in move(positions[i], p)))

    nodes = 0
    for pts, wins in stations:
        excess = DEN*(5*len(wins)-16*len(pts))//5
        H = set(wins)
        domains = {}
        for p in pts:
            a = cheap(excess)
            for r in pts:
                a &= ~occ[shift(r, p, -1)]
            domains[p] = a

        def check(left, debt, met):
            # Seek compatible views giving strictly LESS than the required cost.
            nonlocal nodes
            nodes += 1
            if debt <= 0 or any(not m for m in left.values()):
                return
            assert left, (pts, wins, debt)
            room = debt - sum(low(v) for v in left.values())
            if room <= 0:
                return
            valid = {p: v & cheap(room + low(v)) for p, v in left.items()}
            p = min(valid, key=lambda x: valid[x].bit_count())
            a = valid.pop(p)
            while a:
                b = a & -a
                a ^= b
                i = b.bit_length()-1
                joint = met | (H & charged(i, p))
                due = debt - cost[i] - DEN*(len(joint)-len(met))
                if due <= 0:
                    continue
                nxt = {}
                for r, v in valid.items():
                    delta = shift(r, p, -1)
                    m = v & common(delta)[crop(positions[i], delta)]
                    if not m:
                        break
                    nxt[r] = m
                else:
                    check(nxt, due, joint)

        check(domains, excess, set())
    print("Six-site station geometries:", len(stations), "compatible-view search nodes:", nodes)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Use python3 -B check.py without -O.")
    verify_stations(local(), freeforms())
    print("PASS: T8 + any components of size <=6: 25829/25830.")
