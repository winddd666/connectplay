from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from shutil import which
from subprocess import run

import pytest

from connectplay.slanted_strip import COMPACT, DIRECTIONS, frontier, models, targets
from tools.audit_slanted_strip import BUNDLE, audit, search, verify


def test_frontier_and_seven_geometry():
    assert [Counter(frontier(d).values()) for d in DIRECTIONS] == [
        {0: 5, 1: 6},
        {0: 5, 1: 6},
        {0: 1},
        {0: 3, 1: 2},
    ]
    cases = models()
    assert cases[COMPACT] == 0
    assert Counter(cases.values()) == {0: 75, 1: 230}

    # Independently split real sevens in rules-v1 orientations. A projection
    # contains a target iff some member of that direction lies in its residues.
    windows = []
    for dx, dy in [(1, 0), (1, 1), (0, 1), (1, -1)]:
        direction = []
        for x in range(8):
            parts = defaultdict(set)
            for i in range(7):
                strip, r = divmod(x + i * dx - 2 * i * dy, 8)
                parts[strip].add(r)
            direction.append(list(parts.values()))
        windows.append(direction)
    for model, cost in cases.items():
        assert (
            sum(
                not any(p <= part for p in family for part in parts)
                for family, direction in zip(model, windows, strict=True)
                for parts in direction
            )
            == cost
        )


def test_compact_open_cut():
    edges = targets(COMPACT, 7)
    assert Counter(e.bit_count() for e in edges) == {3: 10, 4: 30}
    assert all((e & f).bit_count() <= 1 for e, f in combinations(edges, 2))
    assert len(targets(COMPACT, 7, cyclic=True)) == 56
    assert len(targets(COMPACT, 6)) == 32
    assert sum(1 << i for i in [14, 19, 24]) in edges


def test_all_proofs():
    plans = audit(BUNDLE.read_text())
    assert plans.keys() == models().keys()
    core = plans[COMPACT]
    assert (core.free.bit_count(), core.edges.bit_count(), core.depth) == (34, 27, 16)


def test_reject_invalid_proofs():
    # Take the shared cell 0 and finish on whichever of 1 and 2 White leaves.
    assert verify([3, 5], [[1, -1], [2, -2], [0, 0, 1]]).depth == 2
    with pytest.raises(ValueError, match="hits all"):
        verify([3, 5], [[1, -1], [2, -2], [0, 0, 0]])
    with pytest.raises(ValueError, match="empty position"):
        verify([3], [[1, -1]])
    with pytest.raises(ValueError, match="cell reused"):
        verify([3, 5], [[1, -1], [2, -2], [1, 0, 1]])
    with pytest.raises(ValueError, match="incomplete"):
        audit(BUNDLE.read_text().split("\n\n")[0])


@pytest.mark.skipif(not which("g++"), reason="optional C++20 solver")
def test_native_reductions(tmp_path):
    source = Path(__file__).resolve().parents[1] / "tools/slanted_strip.cpp"
    binary = tmp_path / "strip"
    run(["g++", "-std=c++20", "-O2", str(source), "-o", str(binary)], check=True)
    # Three private pairs force Black onto every cell of the last edge.
    edges = [9, 18, 36, 7]
    status, rows = search(binary, edges)
    assert status == "BLACK"
    assert verify(edges, rows).depth <= 4
    assert search(binary, targets(COMPACT, 5))[0] == "WHITE"
    assert search(binary, targets(COMPACT, 5), limit=3)[0] == "UNKNOWN"
