"""Three virtual points are strictly necessary for two mirrored monotone gates."""
from collections import Counter
from functools import lru_cache
from itertools import product
from math import prod

L = [(0, 0), (0, 1), (0, 2)]
R = [(6, 0), (5, 0), (5, 1), (6, 1)]
F = ((7,), (9,))
ARMS = ((1, 2), (3, 12))
N = (3, 4)
PADS = [((x, y), (x, -1 if y == 0 else 2)) for x in range(1, 5) for y in (0, 1)]
LINES = [set((x, y) for x in range(7)) for y in (0, 1)]
GATE = ((1,), (3, 6))


def bits(n):
    while n:
        b = n & -n
        yield b
        n -= b


def geometry():
    cells = L + R + [p for edge in PADS for p in edge]
    assert len(cells) == len(set(cells)) == 23
    assert LINES[0].isdisjoint(LINES[1])
    assert all(a[0] == b[0] and abs(a[1] - b[1]) == 1 for a, b in PADS)
    for h, side in enumerate((L, R)):
        for e in F[h]:
            ps = [p for i, p in enumerate(side) if e & (1 << i)]
            assert len({x for x, y in ps}) == 1
            assert sorted(y for x, y in ps) == list(range(len(ps)))
    for j, line in enumerate(LINES):
        assert line <= set(cells)
        assert sum(p in line for p in L + [p for e in PADS[:4] for p in e]) == 3
        for h, side in enumerate((L, R)):
            assert sum(1 << i for i, p in enumerate(side) if p in line) == ARMS[h][j]


def game(n, goals):
    full = (1 << n) - 1
    assert all(0 <= t <= full for t in goals)

    @lru_cache(None)
    def safe(b, w):
        if any(t & b == t for t in goals):
            return False
        return all(reply(b, w, x) is not None for x in bits(full ^ (b | w)))

    @lru_cache(None)
    def reply(b, w, x):
        assert not (b & w or (b | w) & x) and x.bit_count() == 1
        bb = b | x
        free = full ^ (bb | w)
        for y in bits(free):
            if safe(bb, w | y):
                return y
        return 0 if not free and safe(bb, w) else None

    return safe(0, 0), reply


def on(f, m):
    return any(e & m == e for e in f)


def functions(k):
    def gen(lo, row):
        yield row
        for e in range(lo, 1 << k):
            if not on(row, e):
                yield from gen(e + 1, row + (e,))
    return tuple(gen(0, ()))


def dual(f, k):
    return next(g for g in functions(k)
                if all(on(f, m) != on(g, ((1 << k)-1) ^ m) for m in range(1 << k)))


def local(h, pair, k):
    goals = F[h] + tuple(a | (t << N[h]) for a, g in zip(ARMS[h], pair) for t in g)
    return game(N[h] + k, goals)


def classify():
    assert game(7, (7, 9 << 3, 1 | (3 << 3), 2 | (12 << 3)))[0]
    for k in range(4):
        gates = functions(k)
        assert len(gates) == (2, 3, 6, 20)[k]
        ds = {g: dual(g, k) for g in gates}
        good = set()
        for pair in product(gates, repeat=2):
            if not local(0, pair, k)[0]:
                continue
            if local(1, tuple(ds[p] for p in pair), k)[0]:
                good.add(pair)
        assert len(good) == (0, 0, 0, 18)[k]
        print(k, "ports:", len(good), "of", len(gates)**2)
        if k < 3:
            assert not good
        else:
            assert GATE in good
            assert tuple(ds[p] for p in GATE) == ((1,), (2, 5))


def replay():
    games = [local(0, GATE, 3), local(1, ((1,), (2, 5)), 3)]
    assert all(ok for ok, _ in games)
    cnt = Counter()

    def walk(b, w, gifts):
        free = [((1 << N[h])-1) & ~(b[h] | w[h] | gifts[h]) for h in (0, 1)]
        if not any(free):
            cnt["history"] += 1
        for home in (0, 1):
            for point in bits(free[home]):
                bb, ww = b[:], w[:]
                h, x, hops = home, point, 0
                gg = gifts[:]
                while True:
                    y = games[h][1](bb[h], ww[h], x)
                    assert y is not None
                    bb[h] |= x
                    assert all(bb[h] & t != t for t in F[h])
                    assert all(bb[0] & a != a or bb[1] & c != c for a, c in zip(*ARMS))
                    if y == 0:
                        break
                    assert not (bb[h] | ww[h]) & y
                    ww[h] |= y
                    if y < 1 << N[h]:
                        break
                    x, h = (y >> N[h]) << N[1-h], 1-h
                    hops += 1
                    assert hops <= 3
                assert all(bb[h] >> N[h] == ww[1-h] >> N[1-h] for h in (0, 1))
                if y == 0 or (y & gg[h]):
                    cnt["spare"] += 1
                    for side in range(2):
                        choices = ((1 << N[side]) - 1) & ~(bb[side] | ww[side] | gg[side])
                        if choices:
                            gg[side] |= choices & -choices
                            break
                cnt[hops] += 1
                walk(bb, ww, gg)
    walk([0, 0], [0, 0], [0, 0])
    assert cnt["history"] == prod(range(1, 8, 2))
    assert cnt[3] > 0
    print("actual core branches", cnt)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run without -O")
    geometry()
    classify()
    replay()
    print("PASS")
