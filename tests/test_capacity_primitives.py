from copy import deepcopy
from itertools import combinations

import pytest

from connectplay.block_grouped import verify_local_certificate
from connectplay.capacity_primitives import (
    attack_antichain,
    construct_attack,
    dominates,
    primitive_families,
)


def test_all_small_primitive_attacks_branch_over_irrelevant_defender_cells():
    masks = [mask for mask in range(1, 1 << 5) if mask.bit_count() in (2, 3)]
    families = primitive_families(masks)
    assert {item["kind"] for item in families.values()} == {
        "overlapping_pairs", "two_pairs_and_triple"}
    for targets, item in families.items():
        witness = construct_attack(6, targets, item["plan"])
        assert verify_local_certificate(6, targets, witness["attack"], False) > 1
        assert any(white & (1 << 5) for _, white, _ in witness["attack"])
    witness = construct_attack(24, [3, 5], [1])
    assert len(witness["attack"]) == 24
    tampered = deepcopy(witness["attack"])
    tampered[0][2] = 20
    with pytest.raises(ValueError):
        verify_local_certificate(24, witness["targets"], tampered, False)


def test_implication_direction_matches_every_small_selection():
    masks = [3, 5, 6, 7, 9]
    selections = [family for count in range(len(masks) + 1)
                  for family in combinations(masks, count)]
    attacks = [family for count in (1, 2) for family in combinations(masks, count)]

    def violates(selected, attack):
        return all(any(target & edge == target for target in selected) for edge in attack)

    for first in attacks:
        for second in attacks:
            if dominates(first, second):
                assert all(not violates(selected, second) or violates(selected, first)
                           for selected in selections)
    kept, index = attack_antichain(attacks)
    for selected in selections:
        assert any(violates(selected, family) for family in attacks) == any(
            violates(selected, family) for family in kept)
    assert all(representative in kept and dominates(representative, family)
               for family, representative in index.items())
