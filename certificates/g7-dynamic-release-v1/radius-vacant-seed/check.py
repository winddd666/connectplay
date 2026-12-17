"""Two disjoint wings. True diagonals plus explicitly scoped short duties."""
from collections import Counter


ORIGIN = (0, 0)
ARM = dict(W=(-1, 0), E=(1, 0), N=(0, 1), S=(0, -1), O=(0, 0))
CORNERS = ("WN", "SE", "NE", "WS")
# Each two letters stand for a Black move and its forced White answer.
PLAY = {
    (-1, 2): "NW", (-2, 4): "WNOE", (4, -3): "NW", (3, -1): "WNOE",
    (2, 1): "SENO", (3, 4): "WNEO", (5, 5): "SEON", (7, 6): "WN",
}


def scale(p, sign):
    x, y = p
    return x*sign, y*sign


def sites(z, h):
    x, y = z
    return {(x+ARM[a][0], y+ARM[a][1]) for a in h}


def seven(p, slope):
    x, y = p
    return {(x+i, y+i*slope) for i in range(7)}


def line_pair(sign):
    return tuple({scale(p, sign) for p in w}
                 for w in (seven(ORIGIN, 1), seven((-2, 4), -1)))


def fixed(sign, duties):
    U, V = line_pair(sign)
    B, W = {ORIGIN}, set()
    paid = Counter()
    for z, script in PLAY.items():
        x, y = t = scale(z, sign)
        assert (x-2*y) % 5 == 0 and y % 7
        phase = y % 7
        hard = ("WOE", "SON", "WN" if phase % 2 == 0 else "SE")
        goals = [sites(t, h) for h in hard]
        for b, w in zip(script[::2], script[1::2]):
            u = scale(next(iter(sites(z, b))), sign)
            v = scale(next(iter(sites(z, w))), sign)
            assert u != v and {u, v}.isdisjoint(B | W)
            B.add(u)
            i, = [i for i, e in enumerate(goals) if not e & W and e-B == {v}]
            W.add(v)
            duties.add((t, hard[i]))
            paid[i] += 1
    assert not (U | V) & W
    assert U-B == {scale(p, sign) for p in [(1, 1), (3, 3)]}
    assert V-B == {scale(p, sign) for p in [(1, 1), (0, 2)]}
    assert len(B)+2 == 16 and paid[2] == 8
    return (B | W | U | V)-{ORIGIN}


def charge_cost(z, L, R, h):
    F = [sites(z, k) for k in ("WOE", "SON", h)]

    def charge(black, white):
        if (len(L-black) == len(L)//2 and len(R-black) == len(R)//2
                and len((L | R)-black) <= 1):
            yield len(black)
        for x in sites(z, ARM)-black-white:
            moved = black | {x}
            for e in F:
                rest = e-moved
                if len(rest) == 1 and not e & white and not rest & (L | R):
                    yield from charge(moved, white | rest)

    return min(charge(set(), set()))


def flexible():
    U, V = line_pair(1)
    rows = 0
    worst = 0
    for z in PLAY:
        S = sites(z, ARM)
        L, R = S & U, S & V
        ok = []
        for h in CORNERS:
            pair = sites(z, h)
            if pair == L or pair == R:
                continue
            ok.append(charge_cost(z, L, R, h))
        rows += len(ok)
        worst += max(ok)
    assert rows == 28 and worst == 16
    assert sum(len(sites(z, ARM) & U) == 2 for z in PLAY) == 2
    assert sum(len(sites(z, ARM) & V) == 2 for z in PLAY) == 2
    assert sum(len(sites(z, ARM) & U & V) for z in PLAY) == 1
    print("Alternative corner checks:", rows, "worst total Black moves:", worst+3)


def rigidity():
    # Each tuple: center row, two starts relative to that center, common slope,
    # and corner requirements *only* on centers indicated by their offsets.
    cases = [
        (2, (-2, 3), (1, 0), -1, {ORIGIN: "SE"}),
        (3, (-7, 6), (-4, 3), -1, {ORIGIN: "WN"}),
        (1, (-3, -4), (-1, -2), 1, {ORIGIN: "WN", (4, 2): "SE", (-1, -3): "SE"}),
    ]

    def split(line):
        D = {}
        for p in line:
            matches = []
            for dx, dy in ARM.values():
                z = p[0]-dx, p[1]-dy
                if (z[0]-2*z[1]) % 5 == 0:
                    matches.append(z)
            z, = matches
            D.setdefault(z, set()).add(p)
        return D

    for r, start, end, slope, pins in cases:
        U, V = seven(start, slope), seven(end, slope)
        A, B = split(U), split(V)
        full = [{z for z in D if len(D[z]) == 2} for D in (A, B)]
        assert [len(F) for F in full] == [2, 2] and len(full[0] & full[1]) == 1
        assert pins.keys() <= (A.keys() | B.keys())
        assert all((r+y) % 7 for x, y in A.keys() | B.keys())
        length, cases_at_sites = 0, 0
        for z in A.keys() | B.keys():
            L, R = A.get(z, set()), B.get(z, set())
            assert max(len(L), len(R)) <= 2
            steps = []
            for h in ([pins[z]] if z in pins else ["WN", "SE"]):
                steps.append(charge_cost(z, L, R, h))
            length += max(steps)
            cases_at_sites += len(steps)
        assert (cases_at_sites, length+2) == ((9, 14) if r == 1 else (13, 13))
        print("Wrong phase", r, "station tests", cases_at_sites, "Black <=", length+2)


def verify():
    stars = [sites(scale(z, d), ARM) for d in (1, -1) for z in PLAY]
    assert len(set().union(*stars)) == 80
    duties = set()
    X, Y = [fixed(d, duties) for d in (1, -1)]
    assert not X & Y and len(X) == len(Y) == 29
    assert len(duties) == 26
    multiplicity = Counter((z[1] % 7, h) for z, h in duties)
    assert max(multiplicity.values()) == 3
    assert len({((1 if not i else -1), min(w)[1] % 7)
                for d in (1, -1) for i, w in enumerate(line_pair(d))}) == 4
    print("Two disjoint wings; 26 local duties and 4 actual sevens; Black <= 16")
    flexible()
    rigidity()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions.")
    verify()
