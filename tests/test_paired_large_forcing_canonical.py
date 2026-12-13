from __future__ import annotations

from random import Random

from connectplay.short_forcing import canonical_incidence, targets_from_atoms
from tools.mine_paired_large_forcing_survivors import refined_incidence_key


def random_family(rng: Random, count: int) -> tuple[int, ...]:
    while True:
        family = tuple(
            dict.fromkeys(rng.randrange(1, 1 << min(10, count + 3)) for _ in range(count))
        )
        if len(family) == count:
            return family


def test_refined_key_is_permutation_invariant_and_round_trips() -> None:
    rng = Random(20260906)
    for count in range(2, 8):
        for _ in range(12):
            family = random_family(rng, count)
            old_key = canonical_incidence(family)
            new_key = refined_incidence_key(family)
            assert refined_incidence_key(targets_from_atoms(new_key)) == new_key
            for _ in range(4):
                order = list(range(count))
                rng.shuffle(order)
                permuted = tuple(family[index] for index in order)
                assert canonical_incidence(permuted) == old_key
                assert refined_incidence_key(permuted) == new_key


def test_refined_key_handles_nine_and_ten_targets_without_factorial_search() -> None:
    rng = Random(20260907)
    for count in (9, 10):
        family = random_family(rng, count)
        expected = refined_incidence_key(family)
        assert refined_incidence_key(targets_from_atoms(expected)) == expected
        for _ in range(100):
            order = list(range(count))
            rng.shuffle(order)
            assert refined_incidence_key(
                tuple(family[index] for index in order)
            ) == expected
