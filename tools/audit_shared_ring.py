"""Reproduce the shared-ring lower bound and two distinct restricted upper bounds."""

from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations, product

from connectplay.block_search import LocalGame, replay_local
from connectplay.response_transfer import strength
from connectplay.shared_ring import POINTS, TARGETS, first_response, locate

DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))
WEIGHTED = {6, 7, 12, 14, 15, 18, 22, 23, 27, 30}


def mask(indices):
    return sum(1 << i for i in indices)


def check_strategy():
    """Construct the entire physical reply table, independently replay it."""
    choices = []
    leaves = 0

    def visit(black, white, pairs):
        nonlocal leaves
        if any(set(t) <= black for t in TARGETS):
            raise ValueError("black has completed a target")
        if len(black) == 4:
            leaves += 1
            return
        for b in sorted(set(range(8)) - black - white):
            if not black:
                w, rest = first_response(b)
            else:
                (pair,) = [p for p in pairs if b in p]
                w = next(x for x in pair if x != b)
                rest = tuple(p for p in pairs if p != pair)
            if w in black | white | {b} or w not in range(8):
                raise ValueError("illegal response")
            choices.append((mask(black | {b}), mask(white), w))
            visit(black | {b}, white | {w}, rest)

    visit(set(), set(), ())
    # Different physical histories may merge. Fix the first reply at each such
    # state, then verify this memoryless policy from scratch.
    policy = {}
    for b, w, move in choices:
        policy.setdefault((b, w), move)
    states = replay_local(
        8, list(map(mask, TARGETS)), [[b, w, m] for (b, w), m in policy.items()], True
    )
    return leaves, states


def window(x, y, d):
    dx, dy = DIRECTIONS[d]
    return {(x + j * dx, y + j * dy) for j in range(7)}


def intersections():
    for d, residue in product(range(4), range(8)):
        parts = defaultdict(set)
        for x, y in window(residue, 0, d):
            shift, i = locate(x, y)
            parts[shift].add(i)
        yield 8 * d + residue, [mask(p) for p in parts.values()]


def coverage():
    targets = tuple(map(mask, TARGETS))
    covered = [0] * 4
    gaps = {}
    for line, parts in intersections():
        if any(t & p == t for t in targets for p in parts):
            covered[line // 8] += 1
        else:
            gaps[line] = sorted(parts)
    return covered, gaps


def projection_counts(points, directions):
    """Enumerate every physical window through one block, from the opposite end."""
    lines = {
        (x - j * DIRECTIONS[d][0], y - j * DIRECTIONS[d][1], d)
        for x, y in points
        for j in range(7)
        for d in directions
    }
    return {line: mask(i for i, p in enumerate(points) if p in window(*line)) for line in lines}


def weighted_bound():
    # Count repeated hits on a residue separately. They correspond to
    # different physical lines through this particular copy of the tile.
    coeff = Counter(
        p
        for (x, y, d), p in projection_counts(POINTS, range(4)).items()
        if 8 * d + (x - 2 * y) % 8 in WEIGHTED and p.bit_count() >= 2
    )
    forward = Counter(
        p
        for line, parts in intersections()
        if line in WEIGHTED
        for p in parts
        if p.bit_count() >= 2
    )
    if coeff != forward:
        raise ValueError("physical multiplicity disagreement")
    checked = states = 0
    for size in range(1, len(coeff) + 1):
        for family in combinations(sorted(coeff), size):
            total = sum(coeff[t] for t in family)
            if total < 9 or any(total - coeff[t] >= 9 for t in family):
                continue
            game = LocalGame(8, family)
            if game.safe():
                raise ValueError(f"weight-nine counterexample {family}")
            states += replay_local(8, list(game.targets), game.certificate(False), False)
            checked += 1
    return dict(sorted(coeff.items())), checked, states


def oriented_tiles():
    # All square symmetries, deduplicated up to translation. Normalize both
    # shape and targets by sending their lower bounding corner to (0,0).
    seen = set()
    for sx, sy, swap in product((1, -1), (1, -1), (False, True)):
        points = [(sx * y, sy * x) if swap else (sx * x, sy * y) for x, y in POINTS]
        left, bottom = map(min, zip(*points, strict=True))
        points = [(x - left, y - bottom) for x, y in points]
        key = (frozenset(points), frozenset(frozenset(points[i] for i in e) for e in TARGETS))
        if key not in seen:
            seen.add(key)
            yield points


def diagonal_hits(points):
    targets = tuple(map(mask, TARGETS))
    return {
        line
        for line, p in projection_counts(points, (2, 3)).items()
        if any(t & p == t for t in targets)
    }


def patch_bound():
    """All full, nonoverlapping copies meeting the anchored 8 by 8 square."""
    board = set(product(range(-3, 5), repeat=2))
    fixed = set(POINTS)
    central = diagonal_hits(POINTS)
    options = defaultdict(set)
    shapes = []
    hits = []
    for shape in oriented_tiles():
        # A copy touching the board maps a point of the shape to a board cell.
        shifts = {(x - a, y - b) for x, y in board for a, b in shape}
        for dx, dy in sorted(shifts):
            points = [(x + dx, y + dy) for x, y in shape]
            cells = set(points)
            if fixed & cells:
                continue
            for cell in cells & board:
                options[cell].add(len(shapes))
            shapes.append(cells)
            hits.append(central & diagonal_hits(points))
    stats = Counter()

    def visit(uncovered, free, multiplicity):
        if not uncovered:
            loss = sum(Fraction(k - 1, k) for k in multiplicity.values())
            stats[loss] += 1
            return
        cell = min(uncovered, key=lambda p: (len(options[p] & free), p))
        for i in options[cell] & free:
            visit(
                uncovered - shapes[i],
                {j for j in free if not shapes[j] & shapes[i]},
                multiplicity + Counter(hits[i]),
            )

    visit(board - fixed, set(range(len(shapes))), Counter(central))
    return len(central), stats


def gap_levels():
    targets = tuple(map(mask, TARGETS))
    return {i: [strength(targets, (), p) for p in parts] for i, parts in coverage()[1].items()}


if __name__ == "__main__":
    print("full histories, replay states", check_strategy())
    print("coverage, missing windows", coverage())
    print("weighted projections, minimal attacks, replay states", weighted_bound())
    print("diagonal hits, forced loss histogram", patch_bound())
    print("single-window transfer test", gap_levels())
