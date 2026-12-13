from itertools import combinations

from connectplay.block_search import LocalGame
from tools.audit_physical_anchor_attacks import support_masks


def test_attack_transfer_uses_protected_subsets_not_supersets():
    assert support_masks([3, 7, 15], 7) == (3, 7)
    assert support_masks([7, 15], 3) == ()


def test_attack_transfer_implication_matches_exact_four_cell_games():
    masks = [mask for mask in range(1, 16) if mask.bit_count() >= 2]
    families = [targets for size in range(1, 4) for targets in combinations(masks, size)]
    safe = {family: LocalGame(4, family).safe() for family in families}
    transfers = 0
    for attack in families:
        if safe[attack]:
            continue
        for selected in families:
            if all(support_masks(selected, target) for target in attack):
                transfers += 1
                assert not safe[selected]
    assert transfers > 100
