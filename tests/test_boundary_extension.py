import copy
import json
from itertools import product

import pytest

from connectplay.block_grouped import GroupedTiling, verify_defense, verify_local_certificate
from connectplay.block_search import BandTiling, LocalGame, SearchLimit
from connectplay.boundary_extension import (
    audit_band,
    covered_ids,
    embedded_certificate,
    make_embedding,
    map_target,
    optimize_boundary_pairs,
    pairing_certificate,
    partial_record,
    perfect_matchings,
    physical_lines,
    restrict_protected_policy,
    search_joint_boundary,
    verify_embedding,
    verify_search,
)


def source_geometry():
    return GroupedTiling(BandTiling(4, (0, 1, 2)), 2, 2,
                         (((0, 0), (0, 1)), ((1, 0), (1, 1))))


@pytest.mark.parametrize("area,period,count", [(28, (8, 7), 3), (30, (10, 6), 15),
                                               (32, (8, 8), 105)])
def test_actual_embedding_and_negative_coordinate_periods(area, period, count):
    source = source_geometry()
    tiling, embedding = make_embedding(source, area)
    assert tiling.period == period
    assert len(embedding["core_cells"]) == 24
    assert len(embedding["boundary_cells"]) == area - 24
    assert len(list(perfect_matchings(embedding["boundary_cells"]))) == count
    assert verify_embedding(json.loads(json.dumps(embedding))) == tiling
    assert audit_band(tiling)["integer_grid_partition"]
    for index in range(24):
        assert tiling.unlocate((0, 0), embedding["core_cells"][index]) == source.unlocate(
            (0, 0, 0), index)
    for row in range(3, 6):
        assert embedding["core_cells"][4 * row:4 * row + 4] == list(
            range(tiling.width * row + 3, tiling.width * row - 1, -1))
    core = pairing_certificate([(i, i + 1) for i in range(0, 24, 2)])
    pairs = next(perfect_matchings(embedding["boundary_cells"]))
    certificate = embedded_certificate(core, embedding["core_cells"], pairs, 0)
    verify_defense(area, certificate)
    assert all(map_target(target, embedding["core_cells"]) in certificate["targets"]
               for target in core["targets"])


def test_embedding_tamper_rejects_row_reversal_boundary_and_period():
    _, good = make_embedding(source_geometry(), 30)
    bad = copy.deepcopy(good)
    bad["core_cells"][12:16] = sorted(bad["core_cells"][12:16])
    with pytest.raises(ValueError, match="altered"):
        verify_embedding(bad)
    bad = copy.deepcopy(good)
    bad["boundary_cells"][0] = bad["core_cells"][0]
    with pytest.raises(ValueError, match="altered"):
        verify_embedding(bad)
    bad = copy.deepcopy(good)
    bad["tiling"]["column_period"] = 1
    with pytest.raises(ValueError, match="altered"):
        verify_embedding(bad)


def test_different_group_geometry_is_embedding_failure_not_unsafe():
    source = GroupedTiling(BandTiling(4, (0, 1, 2)), 2, 2,
                           (((0, 0), (1, 1)), ((1, 0), (2, 1))))
    with pytest.raises(ValueError, match="six-row shape"):
        make_embedding(source, 28)


def test_boundary_matching_control_really_exhausts_all_assignments():
    tiling, embedding = make_embedding(source_geometry(), 28)
    core = pairing_certificate([(i, i + 1) for i in range(0, 24, 2)])
    result, metadata = optimize_boundary_pairs(
        tiling, 7, core, embedding["core_cells"], embedding["boundary_cells"])
    choices = list(perfect_matchings(embedding["boundary_cells"]))
    lines = physical_lines(tiling, 7)
    expected = max(len(covered_ids(lines, [
        embedded_certificate(core, embedding["core_cells"], first, 0),
        embedded_certificate(core, embedding["core_cells"], second, 1)]))
        for first, second in product(choices, repeat=2))
    assert result["coverage"]["covered"] == metadata["covered"] == expected
    assert metadata["assignments_checked"] == 9


def small_initial():
    tiling = BandTiling(4, (0,), signs=(1,), phases=(0,))
    empty = LocalGame(4, [])
    certificate = {"kind": 0, "targets": [], "defense": empty.certificate(True),
                   "checked_states": 1}
    return tiling, partial_record(tiling, 3, [certificate])


def test_full_game_positive_control_improves_and_replays_after_json_roundtrip():
    tiling, initial = small_initial()
    result = search_joint_boundary(tiling, 3, initial, [], seconds=3, max_states=1000,
                                   max_rounds=30, local_seconds=1)
    assert result["best"]["coverage"]["covered"] > 0
    assert result["status"] == "constraint_unsat"
    assert verify_search(json.loads(json.dumps(result)))
    bad = copy.deepcopy(result)
    bad["final_covered_ids"] = []
    with pytest.raises(ValueError, match="coverage"):
        verify_search(bad)


def test_unknown_exhaustion_is_not_a_proved_exclusion():
    tiling, initial = small_initial()

    class AlwaysUnknown(LocalGame):
        def safe(self, black=0, white=0):
            raise SearchLimit("test budget exhausted")

    result = search_joint_boundary(tiling, 3, initial, [], game_factory=AlwaysUnknown,
                                   seconds=3, max_states=0, max_rounds=100)
    assert result["status"] == "exploration_exhausted"
    assert result["unknown"]
    assert result["attacks"] == []
    bad = copy.deepcopy(result)
    bad["status"] = "constraint_unsat"
    with pytest.raises(ValueError, match="unverified exclusion"):
        verify_search(bad)


def test_invalid_required_physical_gain_is_rejected():
    tiling, initial = small_initial()
    with pytest.raises(ValueError, match="certified control"):
        search_joint_boundary(tiling, 3, initial, [0], seconds=1)


def test_attack_witness_is_replayed_and_tampering_is_rejected():
    tiling, initial = small_initial()
    result = search_joint_boundary(tiling, 3, initial, [], seconds=1, max_rounds=0)
    game = LocalGame(4, [3, 6])
    assert not game.safe()
    proof = game.certificate(False)
    checked = verify_local_certificate(4, [3, 6], proof, False)
    result["attacks"] = [{"kind": 0, "targets": [3, 6], "attack": proof,
                          "checked_states": checked}]
    assert verify_search(result)
    result["attacks"][0]["attack"] = []
    with pytest.raises(ValueError, match="missing"):
        verify_search(result)


def test_control_reuse_requires_actual_target_containment():
    certificate = pairing_certificate([(0, 1), (2, 3)])
    restricted = restrict_protected_policy(4, [7], certificate)
    assert restricted is not None
    verify_defense(4, restricted)
    assert restrict_protected_policy(4, [5], certificate) is None


def test_full_search_can_reuse_proved_controls_without_calling_oracle():
    tiling, initial = small_initial()

    def forbidden_oracle(*args, **kwargs):
        raise AssertionError("known pairing policies suffice for this positive control")

    policies = [pairing_certificate(pairs) for pairs in perfect_matchings(range(4))]
    result = search_joint_boundary(tiling, 3, initial, [], game_factory=forbidden_oracle,
                                   reuse_defenses=policies, seconds=3, max_rounds=30)
    assert result["best"]["coverage"]["covered"] > 0
    assert result["stats"]["reused_defenses"] > 0
    assert result["stats"]["local_calls"] == 0
    assert result["safe_pool"] == []
    assert verify_search(result)
