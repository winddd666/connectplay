"""Joint-block partitions, inherited safety, and independently checked joint witnesses."""

import json
from copy import deepcopy
from dataclasses import asdict

import pytest

pytest.importorskip("z3")

from connectplay.block_coverage import line_report, search_coverage, verify_partial
from connectplay.block_grouped import (
    GroupedTiling,
    audit_geometry,
    compose_base_defenses,
    decode_tiling,
    verify_defense,
)
from connectplay.block_search import BandTiling, LocalGame, replay_local
from connectplay.joint_defense import baseline_report, repair_trials, run_trial, verify_joint
from connectplay.zetters import TARGETS


def initial():
    game = LocalGame(12, TARGETS)
    rows = game.certificate(True)
    cert = {"targets": list(TARGETS), "defense": rows,
            "checked_states": replay_local(12, list(TARGETS), rows, True)}
    return [{"kind": kind, **cert} for kind in (0, 1)]


@pytest.mark.parametrize("groups,columns", [
    ((((0, 0), (1, 0)), ((1, 1), (2, 1))), 2),
    ((((0, 0), (1, 1)), ((1, 0), (2, 1))), 2),
    ((((0, 0), (0, 1)), ((3, 0), (3, 1)), ((1, 0), (2, 0)), ((1, 1), (2, 1))), 4),
])
def test_disjoint_joint_geometry_across_negative_coordinates_and_periods(groups, columns):
    tiling = GroupedTiling(BandTiling(4, (0, 1, 2)), columns, 2, groups)
    assert decode_tiling(asdict(tiling)) == tiling
    assert audit_geometry(tiling)["enumerated_joint_cells"] == 9 * len(groups) * 24
    certs = compose_base_defenses(tiling, initial())
    for k, expected in ((7, 11 / 12), (8, 1)):
        report = line_report(tiling, k, certs)
        assert report["covered"] / report["total"] == expected
        result = search_coverage(tiling, k, initial=certs, max_rounds=0)
        verify_partial(result)


def test_reject_bad_partitions_and_forged_component_coverage():
    base = BandTiling(4, (0, 1, 2))
    with pytest.raises(ValueError, match="exactly once"):
        GroupedTiling(base, 2, 2, (((0, 0), (1, 0)), ((0, 1), (2, 0))))
    tiling = GroupedTiling(base, 2, 2, (((0, 0), (0, 1)), ((1, 0), (1, 1))))
    cert = compose_base_defenses(tiling, initial())[0]
    bad = deepcopy(cert)
    bad["components"][1]["cells"][0] = 0
    with pytest.raises(ValueError, match="partition"):
        verify_defense(24, bad)
    bad = deepcopy(cert)
    bad["targets"].append(1 | (1 << 12))
    with pytest.raises(ValueError, match="protect requested"):
        verify_defense(24, bad)


def test_composition_agrees_with_unpruned_small_combined_game():
    game = LocalGame(2, [3])
    rows = game.certificate(True)
    child = {"targets": [3], "defense": rows, "checked_states": replay_local(2, [3], rows, True)}
    cert = {"targets": [3, 12], "components": [
        {"cells": [0, 1], "certificate": child}, {"cells": [2, 3], "certificate": child}],
        "checked_states": 2 * child["checked_states"]}
    verify_defense(4, cert)
    assert LocalGame(4, cert["targets"]).safe()


def test_cooperative_oracle_really_allows_cross_component_replies():
    result = run_trial(8, [15, 240, 17], game_factory=LocalGame,
                       max_states=100_000, seconds=10)
    assert result["status"] == "safe"
    assert replay_local(8, [15, 240, 17], result["choices"], True) == result["checked_states"]
    # A Black move at cell 0 forces White to cell 4 in the other four-cell block.
    assert [1, 0, 4] in result["choices"]
    attack = run_trial(8, [3, 6], game_factory=LocalGame, max_states=100_000, seconds=10)
    assert attack["status"] == "unsafe"
    replay_local(8, attack["targets"], attack["choices"], False)


def test_joint_archive_round_trip_and_tampered_geometry():
    tiling = GroupedTiling(BandTiling(4, (0, 1, 2)), 2, 2,
                           (((0, 0), (0, 1)), ((1, 0), (1, 1))))
    certs = compose_base_defenses(tiling, initial())
    baseline = baseline_report(tiling, 8, certs)
    result = {"schema": "connectplay-joint-repair-v1", "tiling": asdict(tiling), "k": 8,
              "geometry": audit_geometry(tiling), "baseline": baseline,
              "planned": repair_trials(tiling, 8, certs), "trials": [], "complete": True}
    loaded = json.loads(json.dumps(result))
    verify_joint(loaded)
    wrong_rules = json.loads(json.dumps(result))
    wrong_rules["recombined"] = json.loads(json.dumps(baseline_report(tiling, 7, certs)))
    with pytest.raises(ValueError, match="rules mismatch"):
        verify_joint(wrong_rules)
    loaded["geometry"]["period"][0] += 1
    with pytest.raises(ValueError, match="geometry audit"):
        verify_joint(loaded)
