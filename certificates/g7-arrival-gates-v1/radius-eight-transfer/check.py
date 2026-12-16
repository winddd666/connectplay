"""A finite opening attack under stated short duties. No solver dependencies."""
from collections import Counter
from itertools import combinations
from pathlib import Path

STATIONS = [(u, v) for v in range(3) for u in range(3) if u or v]
ARMS = "NEWS"
OFF = dict(N=(0, 1), E=(1, 0), W=(-1, 0), S=(0, -1), O=(0, 0))
AXES = ("H", "V", "HV", "HV", "HV", "V", "HV", "HV")
LINKS = ((1, 0, "WN", "SE"), (0, 1, "NE", "WS"),
         (-1, -1, "WN", "SE"), (1, -1, "NE", "WS"))


def point(i, a):
    u, v = STATIONS[i]
    x, y = OFF[a]
    return u+3*v+x, 3*u-v+y


def cells(i, letters):
    return frozenset(point(i, a) for a in letters)


def targets():
    assert len(set().union(*(cells(i, OFF) for i in range(8)))) == 40
    T = [cells(i, "WOE" if d == "H" else "SON") for i in range(8) for d in AXES[i]]
    Q = []
    for i, (u, v) in enumerate(STATIONS):
        for a, b, h, k in LINKS:
            if (u+a, v+b) not in STATIONS:
                continue
            j = STATIONS.index((u+a, v+b))
            if (i, j) not in ((0, 1), (2, 5)):
                Q.append(((i, h), (j, k)))
    for (i, h), (j, k) in Q:
        z = cells(i, h) | cells(j, k)
        assert len(z) == 4
        x, y = min(z)
        assert any(z <= {(x+t, y+s*t) for t in range(7)} for s in (-1, 1))
        T.append(z)
    assert len(Q) == 15 and len(T) == len(set(T)) == 28
    return set(T), Q


def verify():
    T, Q = targets()
    stream = iter("".join(Path(__file__).with_name("policy.txt").read_text().split()))
    leaves, branches = Counter(), Counter()

    def visit(live, B, W, forced):
        residual = []
        for (i, u), (j, v) in Q:
            if i not in live or j not in live:
                continue
            z = cells(i, u) | cells(j, v)
            if z & W:
                continue
            charge = frozenset(k for k, h in ((i, u), (j, v)) if not cells(k, h) & B)
            assert charge <= forced.keys()
            residual.append((z, charge))
        attacks = []
        for (z, a), (r, b) in combinations(residual, 2):
            moves = a | b
            black = B | {forced[j] for j in moves}
            p, q = z-black, r-black
            if len(p) == len(q) == 2 and len(p & q) == 1:
                attacks.append((len(moves), moves, z, r))
        if attacks:
            size, moves, z, r = min(attacks, key=lambda t: t[0])
            for j in sorted(moves):
                x, y = forced[j], point(j, "O")
                assert {x, y}.isdisjoint(B | W)
                B = B | {x}
                assert any(d.isdisjoint(W) and d-B == {y} for d in T)
                W = W | {y}   # Else Black finishes on y.
            assert (z | r).isdisjoint(W)
            pivot, = (z & r)-B
            B = B | {pivot}
            p, = z-B
            q, = r-B
            assert p != q and {p, q}.isdisjoint(B | W)
            leaves[len(live), size] += 1
            return
        i, k = divmod(int(next(stream), 32), 4)
        assert i not in live
        b, opp = ARMS[k], ARMS[3-k]
        assert cells(i, b+"O"+opp) in T
        branches[len(live)] += 1
        for w in ARMS:
            if w == b:
                continue
            # On the opposite-arm branch also grant White the center.
            # This subsumes center-only and every response outside the box.
            add = w+"O" if w == opp else w
            new = forced if w == opp else {**forced, i: point(i, opp)}
            visit(live | {i}, B | cells(i, b), W | cells(i, add), new)
    visit(set(), set(), set(), {})
    assert next(stream, None) is None
    lengths = Counter()
    for (i, k), n in leaves.items():
        lengths[i] += n
    assert sum(branches.values()) == 579 and sum(leaves.values()) == 1159
    assert lengths == {4: 13, 5: 67, 6: 210, 7: 470, 8: 399}
    horizon = max(i+k+2 for i, k in leaves)
    assert horizon == 12
    print("Salvo decisions, fork leaves:", sum(branches.values()), sum(leaves.values()))
    print("Salvo lengths:", dict(sorted(lengths.items())))
    print("Worst total Black horizon:", horizon)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions")
    verify()
