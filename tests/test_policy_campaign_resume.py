"""A partial-period prefix cannot cause missing, duplicated, or relabelled cases."""

from copy import deepcopy
from dataclasses import asdict

import pytest

pytest.importorskip("z3")

from connectplay.block_grouped import GroupedTiling
from connectplay.block_search import BandTiling
from connectplay.policy_campaign_resume import bind_original_case, pending_partitions
from connectplay.policy_recombine import repeat_geometry


def matrix():
    return {"cases": [{"case_index": 4 * geometry + p, "geometry_index": geometry,
                       "name": f"geometry-{geometry}", "period": period}
                      for geometry in range(48)
                      for p, period in enumerate(([1, 1], [2, 1], [1, 2], [2, 2]))]}


def test_prefix30_preserves_exactly_two_tail_cases_and_160_full_cases():
    parts = pending_partitions(matrix(), list(range(30)))
    assert len(parts) == 2
    assert parts[0]["original_case_ids"] == [30, 31]
    assert parts[0]["geometry_indices"] == [7]
    assert parts[0]["periods"] == [[1, 2], [2, 2]]
    assert parts[1]["original_case_ids"] == list(range(32, 192))
    assert parts[1]["geometry_indices"] == list(range(8, 48))
    with pytest.raises(ValueError, match="duplicate"):
        pending_partitions(matrix(), [0, 0])


def test_case_binding_checks_physical_parent_and_period_not_only_labels():
    original = GroupedTiling(BandTiling(2, (0,), signs=(1,), phases=(0,)),
                            2, 1, (((0, 0), (1, 0)),))
    parent = {"tiling": asdict(original), "k": 3}
    parts = pending_partitions(matrix(), list(range(30)))
    expanded, _ = repeat_geometry(original, 1, 2)
    row = {"geometry_index": 0, "name": "geometry-7", "period": [1, 2],
           "tiling": asdict(expanded), "k": 3}
    mapping = bind_original_case(row, 0, parts[0], matrix(), parent)
    assert mapping["original_case_id"] == 30 and mapping["original_geometry_index"] == 7
    forged = deepcopy(row)
    forged["tiling"] = asdict(original)
    with pytest.raises(ValueError, match="physical geometry"):
        bind_original_case(forged, 0, parts[0], matrix(), parent)
    forged = {**row, "period": [2, 1]}
    with pytest.raises(ValueError, match="identity"):
        bind_original_case(forged, 0, parts[0], matrix(), parent)
