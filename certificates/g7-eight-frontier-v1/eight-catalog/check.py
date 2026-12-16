"""Plane, no prescribed grid: high-value eight-site components.

Python 3.10+ standard library. No input files or solver calls. See README.md.
"""
from collections import Counter, defaultdict
from functools import lru_cache, reduce
from operator import or_
from itertools import combinations, permutations, product
from hashlib import sha256


def bits(x):
    while x:
        v = x & -x
        yield v
        x ^= v


def minimal(edges):
    low = []
    for s in sorted(set(edges), key=int.bit_count):
        if not any((s & t == t for t in low)):
            low.append(s)
    return tuple(sorted(low))

@lru_cache(None)
def white(H):
    occupied = 0
    hard = 0
    for m in H:
        occupied |= m
        if m.bit_count() <= 2:
            if m.bit_count() < 2 or m & hard:
                return False
            hard |= m
    if occupied.bit_count() <= 4:
        return True
    for b in bits(occupied):
        if not any((white(tuple(sorted({m & ~b for m in H if not m & w}))) for w in bits(occupied ^ b))):
            return False
    return True


def threshold(n):
    assert n == 8
    return 26


def options(U, P):
    """Only necessary witnesses; score is an upper bound for the WHOLE line."""

    def allowed(h):
        return (h & ~sum(P)).bit_count() >= 2 and all((h & e != e for e in P))
    r = U.bit_count()
    if allowed(U):
        yield (8 - r, U, (U,))
    if r == 3:
        return
    pool = [sum(s) for k in range(3, r) for s in combinations(bits(U), k) if allowed(sum(s))]
    for x, y in combinations(pool, 2):
        if x & y in (x, y):
            continue
        k = min(x.bit_count(), y.bit_count())
        w = r + 8 - 2 * k
        if k == 4 and any((e & U == e for e in P)):
            w = 3
        yield (w, U, (x, y))


def candidates(n, p):
    """Enumerate necessary witnesses; continue past the first threshold crossing."""
    P = tuple((3 << 2 * i for i in range(p)))
    q = n - 2 * p
    if q <= 2:
        return

    def compatible(x, y):
        return (x & y).bit_count() <= 1

    def extend(left, choices, groups):
        if left <= 0:
            H = minimal(P + sum((h for _, _, h in groups), ()))
            if white(H):
                yield (threshold(n) - left, P, groups)
        credit = sum((w for w, _, _ in choices))
        for i, (w, U, H) in enumerate(choices):
            if credit < left:
                return
            rest = [a for a in choices[i + 1:] if compatible(U, a[1])]
            yield from extend(left - w, rest, groups + ((w, U, H),))
            credit -= w
    for r in range(3, min(5, n) + 1):
        for a in product(range(3), repeat=p):
            b = r - sum(a)
            if not 0 <= b <= q:
                continue
            U = ((1 << b) - 1 << 2 * p) + sum(((1 << k) - 1 << 2 * i for i, k in enumerate(a)))
            L = sorted((e for k in range(3, min(r, n - r + 1) + 1) for V in combinations(bits((1 << n) - 1), k) if compatible(U, sum(V)) for e in options(sum(V), P)), reverse=True)
            for first in options(U, P):
                yield from extend(threshold(n) - 6 * p - first[0], L, (first,))


def four_lines(P, groups):
    """Four pairwise crossing lines cannot all avoid a fifth direction."""
    lines = [U for _, U, _ in groups]
    for axis in list(P) + lines:
        for x, y in combinations(bits(axis), 2):
            pool = [U for U in lines if (U & (x | y)).bit_count() == 1]
            for Q in combinations(pool, 4):
                if sum((bool(U & x) for U in Q)) == 2 and all((i & j for i, j in combinations(Q, 2))):
                    return True
    return False


def check_ring(P, groups):
    assert P == (3,) and len(groups) == 6
    assert all((w == 5 and U.bit_count() == 3 and (h == (U,)) and ((U & 3).bit_count() == 1) for w, U, h in groups))
    for anchor in (1, 2):
        A = [U for w, U, h in groups if U & anchor]
        assert len(A) == 3 and sum((U ^ anchor for U in A)) == 252
        assert reduce(or_, A) == 252 | anchor
D = ((1, 0), (0, 1), (1, 1), (1, -1))


def connected(items):
    x = 1
    while True:
        y = x
        for e in items:
            if e & x:
                x |= e
        if y == x:
            return x == 255


def orbit(P, G):
    """All relabelings keeping hard pairs fixed as a set; when no pair
    occurs, keep at least one largest line on the lowest labels."""
    if P:
        orders = (sum(q, ()) + free for Q in permutations(P) for q in product(*(permutations(bits(p)) for p in Q)) for free in permutations(bits(255 ^ sum(P))))
    else:
        r = max((m.bit_count() for w, m in G))
        orders = (a + b for _, m in G if m.bit_count() == r for a in permutations(bits(m)) for b in permutations(bits(255 ^ m)))
    roles = [(w, tuple(bits(m))) for w, m in G]
    for order in orders:
        image = {v: 1 << i for i, v in enumerate(order)}
        yield tuple(sorted(((w, sum((image[u] for u in g))) for w, g in roles)))


def templates():
    for p in range(3):
        seen = set()
        for s, P, G in candidates(8, p):
            if four_lines(P, G):
                continue
            if s == 36:
                check_ring(P, G)
            if not connected(P + tuple((m for w, m, h in G))):
                continue
            if any((sum((bool(m & v) for w, m, h in G)) > 4 for v in bits(255))):
                continue
            for w, m, h in G:
                assert h == (m,) and w == 8 - m.bit_count() or (len(h) == 2 and w == m.bit_count() + 2)
            Q = tuple(sorted(((w, m) for w, m, h in G)))
            if Q in seen:
                continue
            seen.update(orbit(P, Q))
            assert Q in seen
            yield (s, P, Q)
D = (1, 256, 257, 255)


def xy(p):
    return ((p + 128) // 256, (p + 128) % 256 - 128)


def trans(p, g):
    x, y = xy(p)
    if g & 1:
        x, y = (y, x)
    return (-x if g & 2 else x) * 256 + (-y if g & 4 else y)


def rotate(T, g):
    X, H = T
    Y = {trans(z, g) for z in X}
    a = min(Y)

    def tf(w):
        d = trans(D[w % 4], g)
        return 4 * (trans(w // 4, g) + min(0, d * 6) - a) + D.index(abs(d))
    return (tuple(sorted((p - a for p in Y))), tuple(sorted(map(tf, H))))


def norm(T):
    return min((rotate(T, g) for g in range(8)))


def layouts(H, pos, slack, P):
    """Embed one duty at a time. Slack pays excess span and duplicate windows."""
    if not H:
        yield (tuple(pos.values()), P)
        return
    T = max(H, key=lambda e: ((e & sum(pos)).bit_count(), -e.bit_count()))
    first = tuple((v for v in bits(T) if v in pos))
    if not first:
        raise ValueError((H, pos))
    fresh = tuple((v for v in bits(T) if v not in pos))
    p = pos[first[0]]
    k = T.bit_count()
    for l in range(k - 1, min(6, k - 1 + slack) + 1):
        for d, i in product((1, 257) if len(pos) == 1 else D, range(l + 1)):
            anchor = p - i * d
            if any(((pos[x] - anchor) % d or not 0 <= (pos[x] - anchor) // d <= l for x in first)):
                continue
            hard = {anchor, anchor + l * d} - {pos[x] for x in first}
            if len(hard) > len(fresh) or hard & set(pos.values()):
                continue
            other = [anchor + j * d for j in range(1, l) if anchor + j * d not in pos.values()]
            hit = tuple(((anchor - j * d) * 4 + D.index(d) for j in range(7 - l)))
            hit = tuple((w for w in hit if w not in P))
            if len(hit) + slack + k - 1 < 7:
                continue
            for L in combinations(other, len(fresh) - len(hard)):
                for z in permutations(tuple(hard) + L):
                    yield from layouts(tuple((e for e in H if e != T)), pos | dict(zip(fresh, z)), slack + k - 8 + len(hit), P + hit)


def ring(axial):
    pts = (0, 257, 1, 256, -255, 255, 2, 512)
    if axial:
        pts = (0, 512, 2, -2, 514, 510, 257, 255)
    duties = [{pts[0], pts[1]}]
    for a in pts[:2]:
        for d in D:
            u = set(pts) & {a + t * d for t in range(-6, 7)}
            if len(u) == 3 and len(u & duties[0]) == 1:
                duties.append(u)
    assert len(duties) == 7
    wins = set()
    for i, d in enumerate(D):
        for p in pts:
            for j in range(7):
                z = p - j * d
                if any((y <= set(range(z, z + 7 * d, d)) for y in duties)):
                    wins.add(z * 4 + i)
    assert len(wins) == (31 if axial else 36)
    return norm((pts, wins))


def L5():
    """A five-site line with two hard sites; upper envelope of all possible starts."""
    for pp in combinations(range(13), 5):
        if pp[0]:
            continue
        for Hard in combinations(pp, 2):
            if Hard[1] - Hard[0] > 6:
                continue
            E = set(pp)
            P = set(Hard)
            F = E - P
            f = [z for z in range(-6, 13) if len(set(range(z, z + 7)) & F) >= 2 and len(E & set(range(z, z + 7))) >= 3]
            ss = tuple(sorted(set(f) | set(range(Hard[1] - 6, Hard[0] + 1))))
            if len(ss) < 11:
                continue
            places = [set(c) for j in (3, 4) for c in combinations(pp, j) if c[-1] - c[0] <= 6 and P - set(c) and (len(F & set(c)) >= 2)]
            if set().union(*places) != E:
                continue
            assert len(ss) == 11
            yield (pp, P, ss)
fives = list(L5())


def L4(s):
    """Two three-site duties on four points; include gaps in the central pair."""
    for a, b, k in product(range(1, 6), range(1, 3), range(1, 6)):
        if a + b > 6 or k + b > 6:
            continue
        S = tuple(sorted(set(range(b - 6, 1 - a)) | set(range(b + k - 6, 1))))
        if len(S) + s >= 32:
            yield ((-a, 0, b, b + k), S)


def nonlin(n, s, p, h):
    pr = next((m for w, m in h if w != 8 - m.bit_count()))
    H = tuple((m for w, m in h if m != pr))
    for u in permutations(bits(pr)):
        if pr.bit_count() == 5:
            for pp, P, V in fives:
                if sum((x for z, x in zip(pp, u) if z in P)) != p[0]:
                    continue
                for d in (1, 257):
                    pos = {x: d * z for x, z in zip(u, pp)}
                    hs = tuple((4 * z * d + (0 if d == 1 else 2) for z in V))
                    for X, S in layouts(H, pos, 0, hs):
                        yield norm((X, S))
        else:
            if any((e & pr == e for e in p)):
                continue
            if not white(minimal(H + p + (pr ^ u[0], pr ^ u[-1]))):
                continue
            for pp, V in L4(s):
                for d in (1, 257):
                    pos = {x: d * z for x, z in zip(u, pp)}
                    hs = tuple((4 * z * d + (0 if d == 1 else 2) for z in V))
                    for X, S in layouts(H + p, pos, s - 32 + len(V), hs):
                        yield norm((X, S))


def obtain():
    C = set()
    cnt = Counter()
    for s, P, G in templates():
        cnt[len(P), s] += 1
        if s == 36:
            C.update((ring(v) for v in (0, 1)))
        elif all((w == 8 - m.bit_count() for w, m in G)):
            H = P + tuple((m for _, m in G))
            assert white(tuple(sorted(H)))
            v = max(bits(255), key=lambda i: sum((bool(m & i) for m in H)))
            C.update((norm(t) for t in layouts(H, {v: 0}, s - 26, ())))
        else:
            assert sum((w != 8 - m.bit_count() for w, m in G)) == 1
            if any((m.bit_count() == 5 for w, m in G)):
                assert len(P) == 1 and all((P[0] & m == P[0] for w, m in G if m.bit_count() == 5))
            res = set(nonlin(8, s, P, G))
            if any((m.bit_count() == 5 for w, m in G)):
                assert not res
            C.update(res)
    assert cnt == {(1, 26): 22, (1, 27): 12, (1, 30): 5, (2, 26): 5, (0, 26): 4, (1, 28): 3, (0, 30): 2, (1, 31): 2, (1, 36): 1}
    print('Abstract templates:', sum(cnt.values()))
    return C


def verify(X, H):
    """Check the whole payment table via actual intersections in this placement."""
    F = []
    for w in H:
        S = sum((1 << i for i, x in enumerate(X) if x in range(w // 4, w // 4 + 7 * D[w % 4], D[w % 4])))
        F.append(S)
    return white(minimal(tuple(F)))


def catalogue():
    C = obtain()
    V = defaultdict(set)
    for t in C:
        assert len(t[0]) == len(set(t[0])) == 8 and len(t[1]) == len(set(t[1]))
        assert verify(*t)
        for g in range(8):
            X, H = rotate(t, g)
            V[X].add(frozenset(H))
    A = sorted(((X, H) for X, H in C if not any((set(H) < s for s in V[X]))))
    assert Counter((len(H) for X, H in C)) == {26: 1743, 27: 135, 28: 73, 29: 42, 30: 25, 31: 10, 36: 1}
    assert Counter((len(H) for X, H in A)) == {26: 1690, 27: 131, 28: 65, 29: 39, 30: 23, 31: 8, 36: 1}
    digest = sha256(repr(A).encode()).hexdigest()
    assert digest == '6f96bc4144d5a71e5e969d44e102165fcc9f86107f85d3352028e8308b2427ef'
    print('All tables:', len(C), 'maximal:', len(A), 'SHA256:', digest)
    return A


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without -O')
    catalogue()
