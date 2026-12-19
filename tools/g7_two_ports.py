"""Two shared cells in a Maker-Breaker residual game. Bits 0,1 are the ports."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations
from random import Random

if __package__:
    from .audit_g7_column import black_wins, minimal
else:
    from audit_g7_column import black_wins, minimal

PAIR = (3,)
TRIPLE = (67,)  # a,b,z (z is bit 6, outside the column)
PATH = (193, 322)  # a,x,z and b,y,z, where z is bit 6


def win(game, external=()):
    return black_wins(minimal(game + external))


def occupancy(game):
    return tuple(
        win(tuple(e & ~b for e in game if not e & w))
        for b in range(4)
        for w in range(4)
        if not b & w
    )


def signature(game):
    return (*occupancy(game), win(game, PAIR), win(game, TRIPLE))


def contexts(vertices=5, cap=3):
    candidates = [x for x in range(1 << vertices) if x.bit_count() >= 2]
    for n in range(1, cap + 1):
        for g in combinations(candidates, n):
            if len(minimal(g)) == n and not win(g):
                yield g


def columns():
    result = set()
    for height in range(7, 14):
        for k in range(2, 7):
            for free in combinations(range(height), k):
                game = minimal(
                    sum(1 << i for i, y in enumerate(free) if j <= y < j + 7)
                    for j in range(height - 6)
                )
                if win(game):
                    continue
                for ports in combinations(range(k), 2):
                    if all(any(e & (1 << p) for e in game) for p in ports):
                        order = [*ports, *(i for i in range(k) if i not in ports)]
                        result.add(
                            minimal(
                                sum(1 << i for i, x in enumerate(order) if e & (1 << x))
                                for e in game
                            )
                        )
    return sorted(result)


def external(game):
    return tuple((e & 3) | ((e & ~3) << 4) for e in game)


def example(free):
    """Build all 4x10 edges from coordinates, retaining no artificially cut lines."""
    lines = [
        {4 * (y + s * x) + x for x in range(4)}
        for y in range(10)
        for s in (-1, 0, 1)
        if 0 <= y + 3 * s < 10
    ]
    lines += [{4 * (y + i) + x for i in range(7)} for x in range(4) for y in range(4)]
    live = set(range(0, 40, 4)) | {9, 14, 19, 22, 25}
    empty = free | {9, 19, 25}
    order = [4, 28, *sorted(free - {4, 28}), 19, 9, 25]
    # Place the crossing center and two private cells at bits 6,7,8.
    masks = {c: 1 << i for i, c in enumerate(order[:-3])}
    masks.update({19: 64, 9: 128, 25: 256})

    def residual(size):
        return minimal(
            sum(masks[c] for c in e & empty) for e in lines if len(e) == size and e <= live
        )

    assert residual(4) == PATH
    return residual(7)


def witness():
    good = example({4, 8, 24, 28})
    bad = example({0, 4, 8, 28, 32})
    assert occupancy(good) == occupancy(bad)
    assert not win(good, PATH) and win(bad, PATH)
    assert not win(good, TRIPLE) and win(bad, TRIPLE)
    return good, bad


def random_contexts():
    rng = Random(113)
    candidates = [x for x in range(128) if 2 <= x.bit_count() <= 4]
    for _ in range(1800):
        t = minimal(external(rng.sample(candidates, rng.randint(2, 7))))
        if not win(t):
            yield t


def experiment(holdout=False):
    witness()
    games = columns()
    groups = defaultdict(list)
    for g in games:
        groups[signature(g)].append(g)
    print(
        "columns, occupancy classes, extended classes:",
        len(games),
        len({occupancy(g) for g in games}),
        len(groups),
        flush=True,
    )
    assert len(games) == 353 and len(groups) == 14
    counts = Counter()

    def compare(name, t):
        for group in groups.values():
            expected = win(group[0], t)
            for g in group[1:]:
                if win(g, t) != expected:
                    raise AssertionError((name, group[0], g, t))
        counts[name] += 1
        if black_wins.cache_info().currsize > 150000:
            black_wins.cache_clear()

    for g in contexts(cap=6):
        assert win(g, TRIPLE) == win(g, PATH)
        counts["path"] += 1
        if len(g) <= 3:
            compare("small", external(g))
    for g in games:
        compare("column", external(g))
    if holdout:
        for t in random_contexts():
            compare("sampled", t)
    print(dict(counts), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--holdout", action="store_true")
    experiment(parser.parse_args().holdout)
