"""Cover three entire directions and a sparse fourth, from empty. Python stdlib."""
from collections import defaultdict, deque
from functools import lru_cache
from itertools import product

CELL = dict(O=(0, 0), W=(-1, 0), N=(0, 1), E=(1, 0), S=(0, -1))
HARD = dict(A="WN", B="SE", C="NE", D="WS")
ROT = str.maketrans("WNES", "NESW")
TURNS = dict(A=0, B=2, C=1, D=3)
TAB = [("WN OES", "NW OSE", "SN OWE", "EW ONS", "OW SNE"),
       ("WN OES", "NW OSE", "SW ONE", "EN OWS", "OW SNE")]
ALPH = "ABCD"


def local():
    can = defaultdict(set)
    for a in ALPH:
        contacts = [set(h) for h in ("WN", "SE") if h != HARD[a]]
        openings = set()
        for row in TAB[a in "CD"]:
            for _ in range(TURNS[a]):
                row = row.translate(ROT)
            b, w, p, q, t = row.replace(" ", "")
            openings.add(b)
            assert {b, w, p, q, t} == set(CELL)
            for h in ("WOE", "SON", HARD[a]):
                assert w in h or {p, q} <= set(h)
            for h in contacts:
                if w not in h:
                    assert t in h
                    can[a, "".join(sorted(h))].add(t)
        assert openings == set(CELL)
    assert can == {("A", "ES"): set("ES"), ("B", "NW"): set("NW"),
                   ("C", "NW"): {"W"}, ("C", "ES"): {"S"},
                   ("D", "NW"): {"N"}, ("D", "ES"): {"E"}}
    return can


def add(x, y):
    return x[0]+y[0], x[1]+y[1]


def sub(x, y):
    return x[0]-y[0], x[1]-y[1]


def center(p):
    return (p[0]-2*p[1]) % 5 == 0


def cells(z, letters):
    return {add(z, CELL[c]) for c in letters}


def geometry(can):
    assert len({(x-2*y) % 5 for x, y in CELL.values()}) == 5
    # Along NE from W of a center, contacts are at 0,1 and 2,3 mod 5.
    X, Y, U = (0, 0), (1, 3), (5, 5)
    assert all(center(p) for p in (X, Y, U))
    assert [sum(p) for p in (X, Y, U)] == [0, 4, 10]
    stream = [(j-1, j) for j in range(12)]
    assert [add(X, CELL[c]) for c in "WN"] == stream[:2]
    assert [add(Y, CELL[c]) for c in "SE"] == stream[2:4]
    assert [add(U, CELL[c]) for c in "WN"] == stream[5:7]
    for r in range(5):
        for step, targets in (((1, 0), ["WOE"]), ((0, 1), ["SON"]), ((1, -1), ["NE", "WS"])):
            line = {(r+j*step[0], j*step[1]) for j in range(7)}
            for h in targets:
                assert any(center(z) and cells(z, h) <= line
                           for p in line for z in (sub(p, CELL[h[0]]),))
        assert any(set(stream[j:j+4]) <= set(stream[r:r+7])
                   or set(stream[j+2:j+4] + stream[j+5:j+7]) <= set(stream[r:r+7])
                   for j in (0, 5))
    for a, b in product(ALPH, repeat=2):
        for p in can.get((a, "NW"), ()):
            for q in can.get((b, "ES"), ()):
                assert max(map(abs, sub(add(X, CELL[p]), add(Y, CELL[q])))) <= 3
        ds = [max(map(abs, sub(add(Y, CELL[p]), add(U, CELL[q]))))
              for p in can.get((a, "ES"), ()) for q in can.get((b, "NW"), ())]
        assert max(ds, default=0) <= 4
        assert (4 in ds) == (a in "AC" and b in "BD")


def machine(radius):
    # Each transition appends one letter. At the tail, c[-2] and c[-1]
    # decide the request. Trim states that have no arbitrary left/right extension.
    out = defaultdict(set)
    for a, b, c, d, e, f in product(ALPH, repeat=6):
        if "A" not in (a, f) and c != "B":
            continue
        if "B" not in (a, f) and d != "A":
            continue
        if radius == 3 and c in "AC" and f in "BD":
            continue
        out[a+b+c+d+e].add(b+c+d+e+f)
    V = frozenset(out)
    while True:
        W = {v for u in V for v in out[u] if v in V} & {u for u in V if out[u] & V}
        if W == V:
            break
        V = frozenset(W)
    assert len(V) == {3: 206, 4: 300}[radius]

    @lru_cache(None)
    def step(U, need):
        return frozenset(v for u in U for v in out[u] & V
                         if not need or u[-1] == "C" or v[-1] == "D")
    return V, step


def verify(radius, cap, width=None):
    V, step = machine(radius)
    # A suffix of at most width-1 prior positions. If width=None,
    # count all requests since the beginning rather than expiring them.
    queue = deque([(V, ())])
    seen = defaultdict(list)
    seen[()].append(V)
    checked = 0
    while queue:
        U, ages = queue.popleft()
        checked += 1
        for b in range(1 + (len(ages) < cap)):
            N = step(U, b)
            assert N
            tail = tuple(i+1 for i in ages if not width or i < width-1) if width else ages
            if b:
                tail += (1,)
            # If a stricter prefix with the same ages has been enqueued,
            # any continuation possible there is possible here.
            if not any(Z <= N for Z in seen[tail]):
                seen[tail] = [Z for Z in seen[tail] if not N < Z] + [N]
                queue.append((N, tail))
    print("R, cap, width, tested states:", radius, cap, width, checked)


def grammar_limit(radius, word):
    V, step = machine(radius)
    for b in word:
        V = step(V, int(b))
    assert not V


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions")
    geometry(local())
    verify(3, 3)
    for cap, width in ((1, 4), (2, 8), (3, 15)):
        verify(4, cap, width)
    for r in (3, 4):
        grammar_limit(r, "1111")
    for cap, width, word in ((1, 3, "100100010010001001001"),
                             (2, 7, "10010001001000100000100100010010001001"),
                             (3, 14, "100110000000001001100000000010011")):
        assert all(word[j:j+width].count("1") <= cap for j in range(len(word)))
        grammar_limit(4, word)
    print("PASS: local play, contacts, infinite-word safety, grammar-only tight witnesses")
