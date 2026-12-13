import copy

import pytest

from connectplay.short_forcing import (
    atom_counts,
    canonical_incidence,
    enumerate_embeddings,
    find_forcing_tree,
    targets_from_atoms,
    verify_forcing_tree,
)

THREE_CHAIN = (1, 1, 0, 1, 1, 1, 0)
FOUR_PATH = (1, 1, 0, 1, 0, 1, 0, 1, 1, 0, 0, 1, 0, 0, 0)


@pytest.mark.parametrize("signature", [THREE_CHAIN, FOUR_PATH])
def test_canonical_type_has_a_complete_short_forcing_tree(signature):
    targets = targets_from_atoms(signature)
    assert canonical_incidence(targets) == signature
    tree = find_forcing_tree(24, targets, len(targets))
    assert tree is not None
    assert verify_forcing_tree(24, targets, len(targets), tree) > 0


def test_forcing_tree_rejects_an_omitted_breaker_response():
    targets = targets_from_atoms(THREE_CHAIN)
    tree = find_forcing_tree(24, targets, 3)
    broken = copy.deepcopy(tree)
    broken["branches"].pop()
    with pytest.raises(ValueError, match="omits or duplicates"):
        verify_forcing_tree(24, targets, 3, broken)


def test_embedding_enumerator_records_a_cell_relabelling():
    abstract = targets_from_atoms(THREE_CHAIN)
    permutation = {0: 8, 1: 2, 2: 10, 3: 4, 4: 7}
    actual = tuple(sum(1 << permutation[index] for index in range(5)
                       if mask & 1 << index) for mask in abstract)
    embeddings = enumerate_embeddings(tuple(actual), abstract)
    assert len(embeddings) == 1
    record = embeddings[0]
    assert tuple(record["targets"]) == tuple(sorted(actual))
    mapped = tuple(sum(1 << record["vertex_map"][index]
                       for index in range(5) if mask & 1 << index)
                   for mask in abstract)
    assert mapped == tuple(record["edge_masks"])
    assert atom_counts(mapped) == atom_counts(abstract)


def test_embedding_enumerator_excludes_a_near_miss():
    abstract = targets_from_atoms(THREE_CHAIN)
    near_miss = tuple((*abstract[:-1], abstract[-1] | 1 << 7))
    assert enumerate_embeddings(near_miss, abstract) == ()
