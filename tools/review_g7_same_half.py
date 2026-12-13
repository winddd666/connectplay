"""Compare preassigned targets with same-half replies that see both halves.

Run from the repository root with .venv/bin/python -m tools.review_g7_same_half.
Every local result is replayed before use. Failure to find a short attack is
UNKNOWN, never a defense. See docs/G7_STRATEGY_REVIEW.md for the composition proof.
"""

import gzip
import json
from collections import Counter
from functools import cache
from itertools import combinations
from pathlib import Path

from connectplay.block_grouped import GroupedTiling
from connectplay.block_search import LocalGame, bits, replay_local
from connectplay.joint_defense import repair_trials
from connectplay.joint_structure import gap_exchange_questions, normalized_targets


@cache
def guardable(size, family):
    if not family:
        return True
    game = LocalGame(size, family)
    safe = game.safe()
    replay_local(size, list(family), game.certificate(safe), safe)
    return safe


def split_test(family, boards):
    """At a black turn, certify a static defense or an ordered two-stage attack."""
    left, right = boards
    if left & right or any(s.bit_count() % 2 for s in boards):
        raise ValueError("halves must be disjoint and even")
    if any(not e or e & ~(left | right) for e in family):
        raise ValueError("invalid residual target")
    internal = [[e for e in family if not e & ~side] for side in boards]
    bridges = [e for e in family if e & left and e & right]

    @cache
    def can(side, selected):
        cells = tuple(bits(boards[side]))
        edges = internal[side] + [e for j, e in enumerate(bridges) if selected >> j & 1]
        projected = [sum(1 << j for j, b in enumerate(cells) if b & e) for e in edges]
        return guardable(len(cells), normalized_targets(len(cells), projected))

    if not can(0, 0) or not can(1, 0):
        return "attack"
    required = []
    for side in range(2):
        must = sum(1 << j for j in range(len(bridges)) if not can(1 - side, 1 << j))
        if not can(side, must):
            return "attack"
        required.append(must)

    all_edges = (1 << len(bridges)) - 1
    for s in range(all_edges + 1):
        if s & required[0] != required[0] or s & required[1]:
            continue
        if can(0, s) and can(1, all_edges ^ s):
            return "static"
    return "unknown"


@cache
def classify(family, boards, depth):
    status = split_test(family, boards)
    if status != "unknown" or depth == 0:
        return status

    def score(b):
        return -sum(8 ** (7 - e.bit_count()) for e in family if b & e)

    for b in sorted(bits(boards[0] | boards[1]), key=score):
        side = 0 if b & boards[0] else 1
        # No reply pruning: include every idle cell in the attacked half.
        for w in sorted(bits(boards[side] ^ b), key=score):
            remaining = [e & ~b for e in family if not e & w]
            if 0 in remaining:
                continue
            child = normalized_targets((boards[0] | boards[1]).bit_length(), remaining)
            smaller = tuple(mask & ~(b | w) for mask in boards)
            if classify(child, smaller, depth - 1) != "attack":
                break
        else:
            return "attack"
    return "unknown"


HALVES = (4095, 4095 << 12)


def additions(row, k):
    if k:
        yield from gap_exchange_questions(row, min_additions=k, max_additions=k)
        return
    for cert in row["baseline"]["certificates"]:
        pairs = [t for t in cert["targets"] if t.bit_count() == 2]
        for n in range(5):
            for removed in combinations(pairs, n):
                yield {"targets": normalized_targets(24, set(cert["targets"]) - set(removed))}


def census():
    cases = []
    for c in (2, 3, 8, 9):
        path = Path(f"certificates/defense-joint-v1/remote/results/case-{c:02d}/result.json.gz")
        with gzip.open(path) as file:
            row = json.load(file)
        regenerated = repair_trials(
            GroupedTiling.from_dict(row["tiling"]), 7, row["baseline"]["certificates"]
        )
        if row["planned"] != regenerated:
            raise ValueError("source gap list differs from geometry")
        cases.append(row)

    seen = set()
    for k in range(7):
        families = {tuple(q["targets"]) for row in cases for q in additions(row, k)}
        if not families.isdisjoint(seen):
            raise ValueError("family appears under two addition counts")
        seen.update(families)
        counts = Counter()
        for f in sorted(families):
            for depth in range(3):
                result = classify(f, HALVES, depth)
                if result != "unknown":
                    break
            counts[f"attack{depth}" if result == "attack" else result] += 1
        print(k, len(families), dict(sorted(counts.items())), flush=True)
    print("local games (including empty families)", guardable.cache_info().currsize)


if __name__ == "__main__":
    census()
