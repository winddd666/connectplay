"""All ≥4-Black line incidence ledgers, then necessary local service times."""
from collections import Counter
from itertools import combinations, permutations, product


def signatures(k):
    # A side line: mask on k outsiders; one optional incidence with L,M; direction.
    rows = [(m, l, r, d) for m, l, r, d in product(range(1 << k), range(2), range(2), range(4))
            if m.bit_count() + l + r >= 4 and not (d == 0 and l or d == 1 and r)]

    def canonical(t):
        # Permute the side lines, then sort outsider incidence columns.
        def key(u):
            return (tuple(a[1:] for a in u), tuple(sorted(
                sum(1 << i for i, a in enumerate(u) if a[0] >> j & 1) for j in range(k))))
        t = sorted(t, key=lambda a: a[1:])
        if len({a[1:] for a in t}) == len(t):
            return key(t)
        return min(key(u) for u in permutations(t)
                   if all(a[1:] <= b[1:] for a, b in zip(u, u[1:])))

    layer = {(): ()}
    while layer:
        nxt = {}
        for t in layer.values():
            if any(a[1] for a in t) and any(a[2] for a in t):
                yield t
            for a in rows:
                if all((a[0] & b[0]).bit_count() <= int(a[3] != b[3]) for b in t):
                    nxt[canonical(t + (a,))] = t + (a,)
        layer = nxt


def incidences(k):
    for t in signatures(k):
        # Partition each main line's side-line incidences into actual Black points.
        def group(todo, parts=()):
            if not todo:
                yield parts
                return
            a, *rest = todo
            if len(parts) < 4:
                yield from group(rest, parts + ((a,),))
            for j, block in enumerate(parts):
                if all(t[a][3] != t[b][3] and not t[a][0] & t[b][0] for b in block):
                    yield from group(rest, parts[:j] + (block + (a,),) + parts[j+1:])

        axes = [list(group([i for i, a in enumerate(t) if a[j]])) for j in (1, 2)]
        for left, right in product(*axes):
            if any(len(set(u) & set(v)) > 1 for u, v in product(left, right)):
                continue
            P = [set(range(5, 9)), set(range(9, 13))]
            for i, a in enumerate(t):
                w = {j for j in range(k) if a[0] >> j & 1}
                w.update(5+j for j, u in enumerate(left) if i in u)
                w.update(9+j for j, u in enumerate(right) if i in u)
                P.append(w)
            assert all(len(v) >= 4 for v in P)
            yield tuple(map(frozenset, P)), (0, 1) + tuple(a[3] for a in t)


def ledgers(k):
    for P, dirs in incidences(k):
        ids = range(len(P))
        slots = [[i for i in ids if v in P[i]] for v in range(13)]
        cap = [6-k, 6-k] + [len(v)-3 for v in P[2:]]
        for b, d in product(ids[2:], repeat=2):
            if not (P[b] & P[0] and P[d] & P[1]):
                continue
            x, = P[b] & P[0]
            y, = P[d] & P[1]
            for c, top in product(ids, range(4)):
                # c=d: d has already lost twice. Otherwise c is its old witness.
                if c != d and (P[d] & P[c] or dirs[c] == dirs[d]):
                    continue

                def fill(paid):
                    wins = Counter(paid.values())
                    for i in ids:
                        req = 2 if i in (0, 1, c) else int(wins[i] > 0)
                        if wins[i] + req > cap[i] + 1:
                            return
                        # A non-top direction gets one unconstrained first loss.
                        have = int(dirs[i] != top) + sum(
                            v in P[i] and a != i and (v != y or i == 1)
                            for v, a in paid.items())
                        if have < req:
                            for v in P[i] - paid.keys():
                                for j in slots[v]:
                                    if j != i and wins[j] < cap[j]:
                                        yield from fill({**paid, v: j})
                            return
                    yield paid
                for paid in fill({x: b, y: d}):
                    yield P, dirs, x, y, b, d, c, top, paid


def acyclic(edges):
    while edges:
        incoming = {v for u, v in edges}
        rest = {(u, v) for u, v in edges if u in incoming}
        if len(rest) == len(edges):
            return False
        edges = rest
    return True


def possible(P, dirs, x, y, d, top, paid):
    # Four side lines. All six high lines must have lost their third turn.
    assert len(P) == 6 and sorted(paid.values()) == [2, 3, 4, 5]
    assert len(P[d]) == 5 and sum(map(len, P)) == 25
    low = [(frozenset(Q), h) for h in range(4) for Q in combinations(range(13), 3)
           if all(len(v.intersection(Q)) <= int(h != e) for v, e in zip(P, dirs))]

    def visit(todo, before, chosen):
        if not todo:
            return True
        i, *rest = todo
        early = P[i] - {fourth[i], y}
        assert len(early) == 3
        for t in early:
            timing = before | {(q, t) for q in early - {t}}
            if t in paid:
                if acyclic(timing) and visit(rest, timing, chosen):
                    return True
                continue
            for a, h in low:
                if t not in a or dirs[i] == top:
                    continue
                if t in chosen and chosen[t] != (a, h):
                    continue
                if any((a, h) != u and len(u[0] & a) > int(h != u[1])
                       for u in chosen.values()):
                    continue
                new = timing | {(q, t) for q in a - {t}}
                if acyclic(new) and visit(rest, new, {**chosen, t: (a, h)}):
                    return True
        return False

    for z in P[d] & paid.keys() - {y}:
        fourth = {0: x, 1: y, **{a: p for p, a in paid.items()}}
        fourth[d] = z
        times = {(v, y) for v in range(13) if v != y}
        for i, p in fourth.items():
            times.update((q, p) for q in P[i] - {p, y})
        if acyclic(times) and visit(list(fourth), times, {}):
            return True
    return False


def verify():
    counts = Counter()
    for k in (4, 5):
        for P, dirs, x, y, b, d, c, top, paid in ledgers(k):
            if k == 5 and c == d:
                assert not possible(P, dirs, x, y, d, top, paid)
                counts["timing"] += 1
                continue
            if k == 5 and max(map(len, P)) == 4:
                assert c == 0
                counts["four"] += 1
                continue
            assert len(P) == 4 and b != d and len(set(dirs)) == 4
            assert len(P[b] & P[1]) == len(P[b] & P[d]) == 1
            assert paid[x] == b and paid[y] == d
            rest = {p: i for p, i in paid.items() if p not in (x, y)}
            f, = P[b] & P[1]
            g, = P[b] & P[d]
            if k == 4:
                assert dirs[b] == top and len(P[b]) == 4
                if c == d:
                    a, = P[d] & P[0]
                    assert len(P[d]) == 5 and rest == {a: 0, f: 1}
                    counts["k4a"] += 1
                else:
                    assert c == 0 and len(P[d]) == 4 and rest == {f: 1}
                    counts["k4b"] += 1
            elif len(P[d]) == 5:
                assert c == 0 and len(P[b]) == 4 and dirs[b] == top and rest == {g: d}
                counts["d5"] += 1
            else:
                assert c == 0 and len(P[b]) == 5 and len(P[d]) == 4
                assert (rest == {f: b} and dirs[1] == top or
                        rest == {g: b} and dirs[d] == top)
                counts["b5"] += 1
    assert counts == dict(k4a=2, k4b=2, timing=56, four=146, d5=2, b5=4)
    print("High-line ledgers:", dict(counts))


if __name__ == "__main__":
    verify()
