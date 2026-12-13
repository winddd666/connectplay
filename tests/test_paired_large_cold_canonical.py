"""Independent canonical representation must survive target/cell relabelling."""

import random

from tools.audit_paired_large_forcing_checkpointed import canonical, cold_has_embedding
from tools.mine_paired_large_forcing_survivors import refined_incidence_key


def test_cold_canonical_matches_frozen_miner_under_relabellings():
    rng = random.Random(901337)
    for count in range(2, 11):
        for _ in range(20):
            targets = tuple(rng.sample(range(1, 1 << 12), count))
            expected = refined_incidence_key(targets)
            assert canonical(targets) == expected
            order = list(range(12))
            rng.shuffle(order)
            shuffled = [
                sum(1 << order[i] for i in range(12) if mask & (1 << i)) for mask in targets
            ]
            rng.shuffle(shuffled)
            assert canonical(tuple(shuffled)) == expected
            assert cold_has_embedding(tuple(shuffled), targets)


def test_higher_incidence_distinguishes_equal_pair_intersections():
    # Three edges forming a triangle versus three edges sharing one center.
    triangle = (0b011, 0b110, 0b101)
    star = (0b0011, 0b0101, 0b1001)
    assert canonical(triangle) != canonical(star)
    assert not cold_has_embedding(star, triangle)
