import pytest

from connectplay.lattice_shape_scope import index_lattices, injective_lattices, residue
from connectplay.twelve_shape_scope import canonical_free_shape


def test_index_twelve_hnf_residues():
    lattices = index_lattices()
    assert len(lattices) == 28
    for a, b, c in lattices:
        representatives = [(x, y) for y in range(c) for x in range(a)]
        assert len({residue(point, (a, b, c)) for point in representatives}) == 12
        for point in representatives:
            assert residue((point[0] + a, point[1]), (a, b, c)) == residue(
                point, (a, b, c)
            )
            assert residue((point[0] + b, point[1] + c), (a, b, c)) == residue(
                point, (a, b, c)
            )


def test_rectangle_and_staircase_are_lattice_tiles():
    rectangle = canonical_free_shape((x, y) for y in range(3) for x in range(4))
    staircase = canonical_free_shape((x + y, y) for y in range(3) for x in range(4))
    assert injective_lattices(rectangle)
    assert injective_lattices(staircase)


def test_invalid_lattice_scope_inputs_are_rejected():
    with pytest.raises(ValueError):
        index_lattices(True)
    with pytest.raises(ValueError):
        injective_lattices([(0.0, 0)])
