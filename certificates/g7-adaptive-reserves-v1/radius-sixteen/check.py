"""B16: independent of project data. Python 3.10+, run with assertions enabled."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations, product
import ledger

O = (0, 0)
D = ((1, 0), (0, 1), (1, 1), (1, -1))
SPAN = range(-6, 7)


def step(t, i, k):
    return t[0] + k * D[i][0], t[1] + k * D[i][1]


def dist(p, q):
    return max(abs(p[0]-q[0]), abs(p[1]-q[1]))


def shift(S, a):
    return frozenset((x-a[0], y-a[1]) for x, y in S)


def urgent(S, p, wall=None):
    if p in S or p == wall:
        return False
    five = set(S) | {p}
    used = set()
    for j in range(max(five)-6, min(five)+1):
        win = set(range(j, j+7))
        if wall not in win:
            a, b = sorted(win - five)
            if b-a > 3 or {a, b} & used:
                return True
            used.update((a, b))
    return False


def braids():
    # Normalize L to the horizontal or rising diagonal, min Black coordinate 0.
    choices = defaultdict(list)
    for S in combinations([j for j in SPAN if j], 4):
        if urgent(S, 0):
            for j in S:
                choices[j].append(S)
    for i in (0, 2):
        for S in combinations(range(7), 4):
            if min(S):
                continue
            L = frozenset(step(O, i, s) for s in S)
            risers = defaultdict(list)
            for p in SPAN:
                if not urgent(S, p):
                    continue
                P = step(O, i, p)
                for d in range(4):
                    if d == i:
                        continue
                    for j, rows in choices.items():
                        y = step(P, d, j)
                        if y[1] < (y[0] if i else 0):
                            continue
                        R = [frozenset(step(P, d, t) for t in row if t != j) for row in rows]
                        risers[y].append((p, P, R))
            for y, lines in risers.items():
                for (p, P, a), (q, Q, b) in combinations(lines, 2):
                    assert p != q
                    if any(z not in S and dist(y, step(O, i, z)) <= 3 and
                           not urgent(S, p, z) and not urgent(S, q, z) for z in SPAN):
                        continue
                    for m, n in product(a, b):
                        assert len(L | m | n) == 10
                        yield i, L, m | n, frozenset((y, P, Q))


@lru_cache(None)
def images(p):
    x, y = p
    return ((x, y), (-x, y), (x, -y), (-x, -y),
            (y, x), (-y, x), (y, -x), (-y, -x))


@lru_cache(None)
def orbit(S):
    return tuple(map(frozenset, zip(*(images(p) for p in S))))


def supports():
    G = list(braids())
    patterns = {tuple(sorted(t[0] for t in L)) for _, L, _, _ in G}
    assert len(G) == 644
    assert patterns == {q for q in combinations(range(5), 4) if not min(q)}
    candidates = defaultdict(set)
    for i, L, R, reserved in G:
        for x in L:
            for b in range(4):
                if i == b:
                    continue
                for row in patterns:
                    for start in row:
                        B = frozenset(step(x, b, j-start) for j in row)
                        if B & reserved or not B & R:
                            continue
                        U = R - B
                        spare = 5 - len(U)
                        assert spare in (0, 1)
                        for left, right, u in zip(*(orbit(shift(v, x)) for v in (L, B, U))):
                            candidates[left, right].add((u, spare))
    print("Physical braids:", len(G), "ordered arm pairs:", len(candidates))
    return candidates


def lines(S):
    out = defaultdict(set)
    for x, y in S:
        for i, (a, b) in enumerate(D):
            out[i, a*y-b*x].add((x, y))
    return {key: frozenset(v) for key, v in out.items() if len(v) >= 3}


def ambiguous(table):
    for (L, B), A in table.items():
        if sorted(L) > sorted(B):
            continue
        # A quota-1 row may add one point from the reverse quota-0 row.
        maximal = set()
        for (u, m), (v, n) in product(A, table.get((B, L), ())):
            assert n + m <= 1
            if n:
                u, v = v, u
            c = u & v
            maximal.add(c)
            if m or n:
                maximal.update(c | {t} for t in v-u)
        seen = set()
        for U in maximal:
            if not U or any(U < V for V in maximal):
                continue
            a = lines((L | B | U) - {O})
            if not all(any(h & q and h != q-{O} for h in a.values()) for q in (L, B)):
                continue
            assert len(U) <= 3
            for k in range(1, len(U)+1):
                for w in combinations(U, k):
                    W = frozenset(w)
                    if W not in seen:
                        seen.add(W)
                        if max(map(len, lines(L | B | W).values())) <= 4:
                            yield L, B, W


def feasible(L, B, W, guard=None):
    # Histories before Black X=O. Track third-turn losses; fourth-turn
    # decisions between two previously missed lines cannot affect a later turn.
    Q = tuple(sorted((L | B | W) - {O}))
    G = lines(Q)
    A = list(G.values())
    dirs = [d for d, _ in G]
    arms = {A.index(q - {O}) for q in (L, B)}
    masks = [sum(1 << Q.index(x) for x in v) for v in A]

    @lru_cache(None)
    def rec(T, lost):
        if T == (1 << len(Q))-1:
            return True
        for j, t in enumerate(Q):
            x = 1 << j
            if T & x:
                continue
            U = T | x
            active = [i for i, m in enumerate(masks) if m & x and (m & U).bit_count() >= 3]
            H = lost
            if active:
                win = min(active, key=lambda i: (-((lost >> i) & 1), dirs[i]))
                if win in arms:
                    continue
                H |= sum(1 << i for i in active if i != win)
            elif guard:
                S = frozenset(q for i, q in enumerate(Q) if U >> i & 1)
                a = min(S)
                z = guard(shift(S, a), (t[0]-a[0], t[1]-a[1]))
                if z and (z[0]+a[0], z[1]+a[1]) in Q + (O,):
                    continue
            if rec(U, H):
                return True
        return False
    return rec(0, 0)


def verify():
    if not __debug__:
        raise SystemExit("Re-run without -O")
    ledger.verify()
    rows = [row for row in ambiguous(supports()) if feasible(*row)]
    by_size = Counter(len(w) for l, b, w in rows)
    assert by_size == {1: 6, 2: 72, 3: 62}
    freq = defaultdict(Counter)
    for l, b, w in rows:
        all_points = l | b | w
        for k in range(1, len(all_points)):
            for S in combinations(all_points - {O}, k):
                a = min(S)
                freq[shift(S, a)].update(shift(all_points - set(S), a))

    @lru_cache(None)
    def guard(S, t):
        def rank(z):
            return -freq[S][z], dist(t, z), z if len(S) % 2 else (-z[0], -z[1])
        return min((z for z in freq[S] if dist(t, z) <= 3), key=rank, default=None)

    assert len(freq) == 18626
    assert not any(feasible(*row, guard) for row in rows)
    print("Ambiguous histories by outsider count:", dict(by_size))
    print("Spare-turn prefix sets:", len(freq), "surviving ambiguous templates: 0")


if __name__ == "__main__":
    verify()
