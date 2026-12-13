"""Exhaustive controls for G7_CYCLE_DEFENSE. Run from the repository root."""

from collections import Counter
from itertools import combinations, product

from connectplay.cycle_defense import cut_and_pair, cut_points
from tools.audit_response_transfer import check_local


def verify_plan(edges):
    # Check the actual targets after every possible first move, including
    # private stones. An arbitrary disjoint matching is enough from then on.
    cells = set().union(*edges)
    for b in cells:
        w, pairs = cut_and_pair(edges, b)
        free = cells - {b, w}
        if w == b or w not in cells:
            raise ValueError("illegal cut")
        for x, y in pairs:
            if x == y or not {x, y} <= free:
                raise ValueError("overlapping or illegal pair")
            free -= {x, y}
        if any(w not in edge and not any({x, y} <= set(edge) for x, y in pairs) for edge in edges):
            raise ValueError("missed target")


def connected(n, edges):
    seen = {0}
    for _ in range(n - 1):
        for e in edges:
            if seen.intersection(e[:2]):
                seen.update(e[:2])
    return len(seen) == n


def audit(n):
    possible = list(combinations(range(n), 2))
    counts = Counter()
    for states in product(range(3), repeat=len(possible)):
        edges = [
            (u, v) if states[j] == 1 else (u, v, n + j)
            for j, (u, v) in enumerate(possible)
            if states[j]
        ]
        if not connected(n, edges):
            continue
        decision = len(cut_points(edges)) >= 2
        # A weaker Maker cannot occupy private cells. Even that weaker
        # Maker must win in every rejected case. Positive cases are also
        # checked above against the full physical game.
        hard = [(1 << e[0]) | (1 << e[1]) for e in edges if len(e) == 2]
        soft = [(1 << e[0]) | (1 << e[1]) for e in edges if len(e) == 3]
        if decision != check_local(hard, soft):
            raise ValueError(f"disagreement on {edges}")
        if decision:
            verify_plan(edges)
        counts[decision] += 1
    return counts


if __name__ == "__main__":
    for size in range(2, 6):
        print(size, audit(size), flush=True)
