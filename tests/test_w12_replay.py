from tools.replay_w12 import (
    EDGES,
    LONG,
    TRUE,
    check_example,
    counterplans,
    expand,
    load,
)


def test_actual_windows():
    # Reconstruct the longest strip intersections from all 48 sevens,
    # independently of the order and direction used by the proof generator.
    intersections = set()
    for dx, dy in [(1, 0), (0, 1), (1, 1), (1, -1)]:
        for x in range(12):
            for y in range(3):
                pieces = {}
                for j in range(7):
                    t = y + j * dy
                    m, r = divmod(x + j * dx - 2 * t, 12)
                    pieces[m] = pieces.get(m, 0) | 1 << (12 * (t % 3) + r)
                intersections.add(max(pieces.values(), key=int.bit_count))
    minimal = {e for e in intersections if not any(q != e and q & e == q for q in intersections)}
    assert len(minimal) == len(TRUE) == 57
    assert minimal == set(TRUE)
    assert len(set(EDGES)) == 39
    assert all(e & EDGES[j] == EDGES[j] for j, replacements in LONG.items() for e in replacements)


def test_attack_and_counterplans():
    rows, free = load()
    check_example(rows, free)
    stats, root = expand(rows, free)
    assert stats["paths"] == 55388
    assert stats["lost H-center"] == 3958
    assert stats["lost D+-center"] == 4331
    assert stats["already TRUE"] == 16
    assert stats["quiet", True] == 458
    assert stats["fork", True] + stats["fork", False] == 1990
    for keep in (None, 1, 4):
        edges = TRUE + [EDGES[j] for j in LONG if j % 13 == keep]
        plans = counterplans(root, edges)
        assert set(plans) == set(range(36)) - {31}
        assert all(plan[0] == y for y, plan in plans.items())
