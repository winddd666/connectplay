import pytest

from connectplay.lattice_marginal import marginal_system
from connectplay.lattice_pair_marginal import (
    cyclic_edges,
    enumerate_capacity_signatures,
    pair_conflicts,
    raw_intersection_templates,
)

CELLS = (
    (0, 1), (0, 2), (0, 3), (1, 0), (1, 1), (1, 2),
    (1, 3), (2, 1), (2, 2), (2, 3), (2, 4), (3, 2),
)


def test_templates_retain_tile_coordinates_and_pair_conflicts():
    templates = raw_intersection_templates(CELLS, (6, 3, 2))
    assert len(templates) == 48
    masks = sorted({mask for row in templates for _, mask in row})
    assert pair_conflicts(templates, masks, (1, 0))
    assert pair_conflicts(templates, masks, (0, 1))


def test_cyclic_edge_pruning_keeps_exactly_stationary_support():
    signatures = (0, 1)
    assert cyclic_edges(signatures, ((0, 0),)) == ((0, 0), (0, 1), (1, 0))


def test_capacity_signature_enumeration_is_exact_on_tiny_abstract_system():
    system = {
        "variables": (1, 2),
        "lines": ((1,),) * 24 + ((2,),) * 24,
        "attacks": (),
    }
    assert enumerate_capacity_signatures(system) == (3,)


def test_real_system_rejects_singleton_geometry_before_signature_search():
    cells = (
        (0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2),
        (1, 3), (2, 1), (2, 2), (2, 3), (3, 2), (3, 3),
    )
    with pytest.raises(ValueError, match="singleton"):
        marginal_system(cells, (6, 4, 2), [])
