"""Grid-free T8 + seven certificate. Offline, standard library, Python >= 3.10."""
from bisect import bisect_left
from collections import Counter, defaultdict
from fractions import Fraction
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


@lru_cache(None)
def white(h):
    if not h:
        return True
    if min(map(len, h)) < 2:
        return False
    pts = frozenset().union(*h)
    for x in pts:
        if not any(white(frozenset(e-{x} for e in h if y not in e))
                   for y in pts-{x}):
            return False
    return True


def clash(hard, lines):
    for support in list(hard)+lines:
        for x, y in combinations(support, 2):
            others = [t for t in lines if len(t & {x, y}) == 1]
            for four in combinations(others, 4):
                if (sum(x in t for t in four) == 2
                        and all(i & j for i, j in combinations(four, 2))):
                    return True
    return False


def classify_seven():
    count = Counter()
    for p in range(3):
        hard = tuple(frozenset((2*i, 2*i+1)) for i in range(p))
        blocked = frozenset().union(*hard)
        def ok(t):
            return len(t-blocked) >= 2 and not any(e <= t for e in hard)
        def choices():
            for r in (3, 4, 5):
                for points in combinations(range(7), r):
                    t = frozenset(points)
                    if ok(t):
                        yield (8-r, t, (t,))
                    # For multiple duties on one line keep two incomparable
                    # duties including one of smallest size.
                    opts = [frozenset(e) for k in range(3, r)
                            for e in combinations(t, k) if ok(frozenset(e))]
                    for i, j in combinations(opts, 2):
                        if not (i <= j or j <= i):
                            yield (r+8-2*min(len(i), len(j)), t, (i,j))
        def visit(C, left, lines, H):
            if left <= 0:
                if clash(hard, lines):
                    count["axes"] += 1
                else:
                    assert p == 1 and len(H) == 5 and len(lines) == 4
                    assert all(len(t) == 3 and len(t & blocked) == 1 for t in lines)
                    assert frozenset().union(*lines) == frozenset(range(7))
                    for v in blocked:
                        a, b = [t-{v} for t in lines if v in t]
                        assert not a & b
                    count["path"] += 1
            if left > sum(e[0] for e in C):
                return
            for i, (w, t, duties) in enumerate(C):
                new = H | frozenset(duties)
                if white(new):
                    visit([z for z in C[i+1:] if len(t & z[1]) <= 1],
                          left-w, lines+[t], new)
        visit(sorted(choices(), key=lambda z:-len(z[1])), 23-6*p, [], frozenset(hard))
    assert count == {"axes": 780, "path": 120}
    print("Seven-site relabelled witnesses:", sorted(count.items()))


def five():
    # ABDE and BCDE cannot both extend BDE.
    a, b, c, d, e = ((0, 0, 0), (1, 3, 0), (2, 6, 0), (4, 1, 0), (5, 4, 0))
    v = (a, b, c, d, e)
    pts = set().union(*(tile(t)[0] for t in v))
    assert len(pts) == 40
    see = set().union(*(tile(t)[1] for t in v))
    get = set().union(*(tile(t)[2] for t in v))
    residual = {frozenset(shift(*w, k) for k in range(7))-pts for w in see-get}
    wanted = frozenset(map(frozenset, [
        [(-1, 0), (1, 2), (3, 4)], [(1, 2), (3, 4), (6, 7)],
        [(3, 0), (3, 1), (3, 4)],
        [(0, -2), (3, 1), (5, 3)], [(3, 1), (5, 3), (7, 5)]]))
    assert wanted <= residual and not white(wanted)
    return [(1, orbit((a, b, d, e))), (1, orbit((b, c, d, e))),
            (-1, orbit((b, d, e)))]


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
    (first, second), av, bv = [list(map(int, row.split())) for row in data]
    assert min(first, second) >= 0
    more = five()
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
        if len(I) == 4:
            assert not common
        mark = origin(U)
        old = (-1 if len(I) == 2 and mark in pairs else
               1 if len(I) == 3 and mark in triples else 0)
        new = sum(Fraction(s, len(O)) for s, O in more if mark in O)
        sign = -1 if len(I) == 2 else 1
        return Fraction(sign * DEN * common.bit_count() - first * old - second * new, nu)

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
        z = DEN*52*len(T)//(5*36)
        for k in (2, 3, 4):
            z += sum(map(adjustment, combinations(S, k)))
        z -= edge(T)+edge(project(T, 1))
        if T in oriented:
            z += q[oriented[T]]
        best = max(best, z)
    assert best == 50263 and best*500 < DEN*399, best/DEN
    print("6x6 layouts:", len(boxes), "free charts:", len(oriented), "peak:", best/DEN)
    return sorted((q[k], tuple((x-3, y-3, j) for x, y, j in s))
                  for s, k in oriented.items() if 5*q[k] < 18*DEN)


def freeforms():
    # Three pairwise crossing lines, each has its two joints and one tip.
    # The hard pair joins two tips, or one tip and the opposite joint.
    def draw(H, pos, slack, paid):
        if not H:
            assert len(pos) in (6, 7)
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
    path = ((0, 1), (0, 2, 3), (1, 3, 4), (0, 4, 5), (1, 5, 6))
    for pts, wins in draw(path, {0: (0, 0)}, 3, set()):
        reps.add(min(image(pts, wins, d) for d in range(8)))
    assert Counter(len(w) for x, w in reps if len(x) == 7) == {23: 29, 24: 19, 25: 11, 26: 5}
    return sorted(reps)


@lru_cache(None)
def sites(w):
    return frozenset(shift(*w, k) for k in range(7))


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

    nodes = bad = 0
    for pts, wins in stations:
        excess = DEN*(5*len(wins)-16*len(pts))//5
        H = set(wins)
        domains = {}
        for p in pts:
            a = cheap(excess)
            for r in pts:
                a &= ~occ[shift(r, p, -1)]
            domains[p] = a

        # All windows hitting this station or the observed rings are guaranteed.
        # Represent them by their full infinite-plane windows, without clipping.
        hit = {(shift(p, d, -i), d) for p, d, i in product(pts, DIRECTIONS, range(7))}

        def impossible(group):
            occupied = set(pts).union(*(tile(a)[0] for a in group))
            if len(occupied) != len(pts)+8*len(group):
                return True
            touched = hit.union(*(tile(a)[1] for a in group))
            paid = H.union(*(tile(a)[2] for a in group))
            pairs, ends, few = set(), set(), []
            for w in touched-paid:
                v = sites(w)-occupied
                if len(v) < 2:
                    return True
                if len(v) == 2 and v not in pairs:
                    if v & ends:
                        return True
                    pairs.add(v)
                    ends.update(v)
                few.append(v)
            return bool(pairs) and any(len(v-ends)<2 and not any(p<=v for p in pairs)
                                       for v in few)

        def check(left, debt, met, group):
            # Seek compatible views giving strictly LESS than the required cost.
            nonlocal nodes, bad
            nodes += 1
            if debt <= 0 or any(not m for m in left.values()):
                return
            if not left:
                assert impossible(group), (pts, wins, debt, group)
                bad += 1
                return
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
                    check(nxt, due, joint, group.union(move(positions[i], p)))

        check(domains, excess, set(), set())
    print("Station geometries:", len(stations), "nodes:", nodes, "excluded endings:", bad)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Use python3 -B check.py without -O.")
    classify_seven()
    verify_stations(local(), freeforms())
    print("PASS: T8 + any components of size <=7: at most 147599/147600.")
