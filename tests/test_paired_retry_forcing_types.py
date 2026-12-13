from connectplay.short_forcing import canonical_incidence, targets_from_atoms
from tools.mine_paired_retry_forcing_types import has_embedding, minimize_tree_task


def test_embedding_requires_the_full_incidence_pattern():
    abstract = (0b0011, 0b0101, 0b1001)
    mapped = (0b00110000, 0b01010000, 0b10010000)
    pool = (*mapped, 0b01100000)

    assert has_embedding(pool, abstract)
    assert not has_embedding((0b00110000, 0b01010000, 0b11000000), abstract)


def test_tree_minimizer_proves_bounded_inclusion_minimality():
    signature = canonical_incidence((0b0011, 0b0101, 0b0110))

    result = minimize_tree_task((3, signature))

    assert result["status"] == "proved"
    assert result["target_count"] == 2
    assert result["maker_moves"] == 2
    assert result["single_target_deletions_without_eight_move_tree"] == 2
    assert tuple(result["abstract_targets"]) == targets_from_atoms(
        tuple(result["atom_counts"])
    )
