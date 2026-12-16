"""No seven normal rows in the A/B/Z contract. Standalone standard library."""
from itertools import product

OFF = dict(W=(-1, 0), N=(0, 1), E=(1, 0), S=(0, -1), O=(0, 0))
DUTIES = {"A": ("WOE", "SON", "WN"), "B": ("WOE", "SON", "SE"),
          "Z": ("WS", "NE")}
ALLOW = {".": "AB", "-": "ABZ", "A": "A", "B": "B", "a": "AZ", "b": "BZ"}
TURN = str.maketrans("ABab", "BAba")
P = (0, 0)
# Two physical seven starts and slopes, plus forbidden fields in STATION offsets.
TRAPS = [
    ((-2, 3, -1), (1, 0, -1),
     {P: "B", (0, 1): ".", (1, -1): ".", (1, -2): ".", (1, -3): "."}),
    ((-1, -2, 1), (-2, 1, -1),
     {P: "A", (1, 0): ".", (2, 0): "b", (0, -1): ".", (0, -2): "."}),
    ((-1, -2, 1), (-4, 5, -1),
     {P: "A", (1, 0): ".", (2, 0): "b", (0, 1): ".", (0, 2): "."}),
    ((-2, -1, 1), (-4, 5, -1),
     {P: "B", (1, 1): "a", (-1, 0): ".", (2, 1): ".", (0, 1): ".", (0, 2): "."}),
]


def sites(z, letters):
    i, j = z
    return {(2*i-j+OFF[h][0], i+2*j+OFF[h][1]) for h in letters}


def split(start):
    x, y, slope = start
    D = {}
    for t in range(7):
        p = (x+t, y+t*slope)
        candidates = []
        for dx, dy in OFF.values():
            a, b = p[0]-dx, p[1]-dy
            if (a-2*b) % 5 == 0:
                z = ((2*a+b)//5, (2*b-a)//5)
                assert p in sites(z, OFF)
                candidates.append(z)
        z, = candidates
        D.setdefault(z, set()).add(p)
    return D


def charge(z, left, right, name):
    goals = [sites(z, letters) for letters in DUTIES[name]]
    initial = sites(z, "O") if name == "Z" else set()
    assert not initial & (left | right)

    def visit(B, W):
        if (len(left-B) == len(left)//2 and len(right-B) == len(right)//2
                and len((left | right)-B) <= 1):
            yield len(B)
        for u in sites(z, OFF)-B-W:
            moved = B | {u}
            for g in goals:
                rest = g-moved
                if len(rest) == 1 and not g & W and not rest & (left | right):
                    yield from visit(moved, W | rest)

    return min(visit(set(), initial))


def fork(first, second, rule):
    X, Y = split(first), split(second)
    full = [{z for z in d if len(d[z]) == 2} for d in (X, Y)]
    assert [len(g) for g in full] == [2, 2] and len(full[0] & full[1]) == 1
    n = worst = 0
    stations = X.keys() | Y.keys()
    assert rule.keys() <= stations
    for z in stations:
        L, R = X.get(z, set()), Y.get(z, set())
        assert max(len(L), len(R)) <= 2
        t = [charge(z, L, R, c) for c in ALLOW[rule.get(z, "-")]]
        n += len(t)
        worst += max(t)
    return n, worst+2


def row_pattern(rule):
    # At most one offset needs A and at most one needs B.
    for c in "ab":
        assert sum(x.lower() == c for x in rule.values()) <= 1
    rows = {}
    for (i, j), x in rule.items():
        y = i+2*j
        rows[y] = rows.get(y, set("ABZ")) & set(ALLOW[x])
    pattern = ""
    for k in range(min(rows), max(rows)+1):
        x, = [c for c, names in ALLOW.items() if set(names) == rows.get(k, set("ABZ"))]
        pattern += x
    return pattern


def check():
    bad = set()
    for first, second, rule in TRAPS:
        n, horizon = fork(first, second, rule)
        p = row_pattern(rule)
        print(p, n, "local cases, Black <=", horizon)
        bad.add(p)
        bad.add(p[::-1].translate(TURN))

    def legal(s):
        return not any(all(u in ALLOW[x] for u, x in zip(s[i:], p))
                       for p in bad for i in range(len(s)-len(p)+1))

    for n, expected in [(8, []), (7, []), (6, ["ZBABABAZ"])]:
        border = "" if n == 8 else "Z"
        words = [border+"".join(t)+border for t in product("AB", repeat=n)]
        found = [t for t in words if legal(t)]
        assert found == expected
        print(n, len(words), "tested, remaining:", found)
    for n in (5, 4):
        words = [a+"Z"+"".join(t)+"Z"+b
                 for a,b in product("AB", repeat=2) for t in product("AB", repeat=n)]
        found = [t for t in words if legal(t)]
        assert found == ([] if n == 5 else [a+"ZBABAZ"+b for a,b in product("AB", repeat=2)])
        print(n, "with ordinary neighbors:", len(words), "tested, remaining:", found)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions.")
    check()
