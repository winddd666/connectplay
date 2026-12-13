"""Physical controls for the two model comparisons in G7_STRATEGY_REVIEW."""

from itertools import product

from connectplay.strip_defense import strip_targets, verify_strip_coverage
from connectplay.strip_edge_coupled import edge_coupled_pair_targets
from tools.review_g7_same_half import bits, classify, split_test


def test_three_bridges_allow_history_sharing_without_moving_between_halves():
    points = [(0, 0), (1, 0), (0, 1), (-1, 3), (-3, 0), (0, 3), (-1, 2), (-1, 0), (0, 2), (-2, 3)]
    assert {(x - 2 * y) % 10 for x, y in points} == set(range(10))
    lines = [(-3, 0, 1, 0), (0, -2, 0, 1), (-3, 4, 1, -1), (-3, 0, 1, 1)]
    targets = []
    for x, y, dx, dy in lines:
        window = {(x + i * dx, y + i * dy) for i in range(7)}
        targets.append(sum(1 << i for i, p in enumerate(points) if p in window))
    assert targets == [0b0010010011, 0b0100100101, 0b1001000110, 0b0001110000]
    # Translate actual targets, not wrapped points on a ten-cell torus.
    covered = 0
    for x, (dx, dy) in product(range(10), [(1, 0), (0, 1), (1, 1), (1, -1)]):
        line = {(x + i * dx, i * dy) for i in range(7)}
        parts = {}
        for u, v in line:
            i = next(j for j, (a, b) in enumerate(points) if (u - a - 2 * (v - b)) % 10 == 0)
            a, b = points[i]
            shift = (u - a, v - b)
            parts[shift] = parts.get(shift, 0) | (1 << i)
        covered += any(t & mask == t for t in targets for mask in parts.values())
    assert covered == 15
    boards = (15, 1008)
    # All eight preassignments fail. Each side can cover at most one bridge.
    for assignment in product(boards, repeat=3):
        fixed = [e & mask for e, mask in zip(targets[:3], assignment, strict=True)] + targets[3:]
        assert split_test(fixed, boards) == "attack"
    assert classify(tuple(targets), boards, 2) == "unknown"
    # After observing the first black stone, one same-half reply suffices
    # to make a static split possible for the remainder of the game.
    for b in bits(1023):
        side = boards[0] if b & boards[0] else boards[1]
        if side == boards[0]:
            w = next(bits(7 & ~b))
        else:
            w = next(bits(112 & ~next(e for e in targets[:3] if b & e)))
        assert w & side and not w & b
        child = [e & ~b for e in targets if not e & w]
        assert split_test(child, tuple(m & ~(b | w) for m in boards)) == "static"


def full_strip(width):
    """Leave the middle of a single wide strip intact, with upper outer corners."""
    family = set()
    for y in range(4):
        for start in range(-3, width - 3):
            family.add(
                sum(1 << (x + width * y) for x in range(max(start, 0), min(start + 7, width)))
            )
    for slope in (-1, 0, 1):
        for x in range(-3, width + 3):
            part = [(x + slope * y, y) for y in range(4) if 0 <= x + slope * y < width]
            if len(part) >= 3 or (len(part) == 2 and part[0][1] == 0):
                family.add(sum(1 << (i + width * j) for i, j in part))
    return {e for e in family if not any(f != e and f & e == f for f in family)}


def test_width22_weakens_ecp11_but_still_covers():
    for width in range(4, 17):
        assert full_strip(width) == set(strip_targets(width))
    old = set(edge_coupled_pair_targets(11))
    new = full_strip(22)
    assert (len(old), len(new), len(old - new), len(new - old)) == (106, 130, 12, 36)
    for family in (old, new):
        report = verify_strip_coverage(22, family)
        assert report["complete"] and report["covered"] == 352
    assert all(any(x & y == x for x in old) for y in new)
    assert any(not any(x & y == y for y in new) for x in old)
