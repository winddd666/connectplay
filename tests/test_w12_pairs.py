from itertools import permutations

from tools.audit_w12_pairs import TRUE, analyze, canonical, mate


def test_cyclic3_pair_switch():
    rows = analyze()
    assert sum(v != p for _, _, v, p, _ in rows) == 13
    results = {}
    for a, b, _, _, result in rows:
        key = canonical([a, b], [mate(a), mate(b)])
        assert results.setdefault(key, result) == result

    checked = lost = 0
    for a, b in permutations([x for x in range(36) if mate(x) is not None], 2):
        if b == mate(a):
            continue
        same_line = (a // 12 + a % 12 - b // 12 - b % 12) % 3 == 0
        endpoint = a % 12 in (4, 7) or b % 12 in (4, 7)
        key = canonical([a, b], [mate(a), mate(b)])
        assert (results[key] == "BLACK") == (same_line and endpoint)
        checked += 1
        lost += results[key] == "BLACK"
    assert (checked, lost) == (120, 30)


def test_symmetry_on_true_edges():
    for shift in range(3):
        for flip in (False, True):
            perm = [
                12 * ((shift + (-y if flip else y)) % 3) + (11 - r if flip else r)
                for y in range(3)
                for r in range(12)
            ]
            assert {sum(1 << perm[x] for x in range(36) if e >> x & 1) for e in TRUE} == set(TRUE)
            for x in range(36):
                if mate(x) is not None:
                    assert perm[mate(x)] == mate(perm[x])
