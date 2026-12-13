from tools.audit_lattice_uniform_cover import (
    cnf_unsat,
    hnf_witnesses,
    independent_lines,
)


def test_independent_uniform_geometry_rebuilds_positive_2302():
    cells = (
        (0, 1), (0, 2), (0, 3), (1, 0), (1, 1), (1, 2),
        (1, 3), (2, 1), (2, 2), (2, 3), (2, 4), (3, 2),
    )
    raw, lines, pool = independent_lines(cells, (6, 3, 2))
    assert hnf_witnesses(cells) == ((6, 3, 2),)
    assert (len(raw), len(lines), len(pool)) == (48, 37, 41)
    assert not any(not line for line in lines)


def test_independent_uniform_geometry_finds_0832_singleton_line():
    cells = (
        (0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2),
        (1, 3), (2, 1), (2, 2), (2, 3), (3, 2), (3, 3),
    )
    raw, lines, _ = independent_lines(cells, (6, 4, 2))
    assert hnf_witnesses(cells) == ((6, 4, 2),)
    assert sum(not line for line in raw) == 2
    assert cnf_unsat(lines, [])[0]
