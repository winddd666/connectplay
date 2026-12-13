"""Coverage journals and component envelopes bind proofs to their exact task."""

import json
from copy import deepcopy
from dataclasses import asdict

import pytest

pytest.importorskip("z3")

from connectplay.block_coverage import (
    expand_component_targets,
    line_report,
    search_coverage,
    verify_partial,
)
from connectplay.block_grouped import GroupedTiling, verify_defense, verify_local_certificate
from connectplay.block_search import BandTiling, LocalGame, replay_local
from tools.search_joint_coverage import extract_attacks, read_record, repeat_grouped


def component_envelope():
    game = LocalGame(2, [3])
    rows = game.certificate(True)
    child = {"targets": [3], "defense": rows, "checked_states": replay_local(2, [3], rows, True)}
    proof = {"targets": [3, 12], "components": [
        {"cells": [0, 1], "certificate": child}, {"cells": [2, 3], "certificate": child}],
        "checked_states": 2 * child["checked_states"]}
    return {"format": "component-local-defense-v1", "size": 4, "targets": [3, 12],
            "defender": True, "proof": proof}


def test_component_envelope_checks_normalized_target_identity_and_strength():
    cert = component_envelope()
    assert verify_local_certificate(4, [12, 3, 15], cert, True) > 0
    with pytest.raises(ValueError, match="target mismatch"):
        verify_local_certificate(4, [1, 12], cert, True)
    forged = deepcopy(cert)
    forged["targets"] = forged["proof"]["targets"] = [1, 12]
    with pytest.raises(ValueError, match="protect requested"):
        verify_local_certificate(4, [1, 12], forged, True)


def test_component_expansion_exposes_stronger_targets_and_checks_original_envelope():
    envelope = component_envelope()
    envelope["targets"] = envelope["proof"]["targets"] = [15]
    cert = {"kind": 0, "targets": [15], "defense": envelope,
            "checked_states": envelope["proof"]["checked_states"]}
    expanded = expand_component_targets(4, cert)
    verify_defense(4, expanded)
    assert set(expanded["targets"]) == {3, 12}
    assert cert["targets"] == [15]
    assert cert["defense"]["targets"] == [15]
    forged = deepcopy(cert)
    forged["defense"]["targets"] = [3]
    with pytest.raises(ValueError, match="target mismatch"):
        expand_component_targets(4, forged)


@pytest.mark.parametrize("tamper", ["side", "size", "overlap", "count"])
def test_component_envelope_rejects_forged_proof_fields(tamper):
    cert = component_envelope()
    if tamper == "side":
        cert["defender"] = False
    elif tamper == "size":
        cert["size"] = 6
    elif tamper == "overlap":
        cert["proof"]["components"][1]["cells"] = [0, 3]
    else:
        cert["proof"]["checked_states"] += 1
    with pytest.raises(ValueError):
        verify_local_certificate(4, [3, 12], cert, True)
    with pytest.raises(ValueError):
        verify_local_certificate(4, [3, 12], component_envelope(), False)


def test_journal_recovery_preserves_unknowns_and_ignores_only_truncated_tail(tmp_path):
    tiling = BandTiling(2, (0, 0), shared=True)
    events = [{"event": "configuration", "tiling": asdict(tiling), "k": 3, "name": "test",
               "baseline_certificates": [], "baseline_coverage": line_report(tiling, 3, []),
               "parent_sha256": "parent"}]
    result = search_coverage(tiling, 3, max_states=0, max_rounds=3,
                             on_local_limit="skip", on_event=events.append)
    raw = "".join(json.dumps(event) + "\n" for event in events)
    path = tmp_path / "events.jsonl"
    path.write_text(raw + '{"event":')
    recovered, digest = read_record(path)
    verify_partial(recovered)
    assert len(digest) == 64
    assert recovered["unresolved"] == result["unresolved"]
    assert recovered["recovery"]["truncated_last_line"]
    resumed = search_coverage(tiling, 3, resume=recovered, max_states=0,
                              max_rounds=1, on_local_limit="skip")
    verify_partial(resumed)
    assert len(resumed["unresolved"]) == 4
    path.write_text(raw + '{"event":\n')
    with pytest.raises(json.JSONDecodeError):
        read_record(path)


def test_superperiod_keeps_physical_partition_and_independent_policy_kinds():
    tiling = GroupedTiling(BandTiling(2, (0,)), 2, 2,
                          (((0, 0), (1, 0)), ((0, 1), (1, 1))))
    envelope = component_envelope()
    initial = [{"kind": kind, **envelope["proof"]} for kind in range(tiling.kind_count)]
    original = line_report(tiling, 3, initial)
    expanded, certs = repeat_grouped(tiling, initial, 2, 3)
    report = {"schema": "connectplay-partial-defense-v1", "k": 3,
              "tiling": asdict(expanded), "certificates": certs,
              "coverage": line_report(expanded, 3, certs)}
    verify_partial(report)
    assert expanded.kind_count == 6 * tiling.kind_count
    assert report["coverage"]["covered"] == 6 * original["covered"]
    assert report["coverage"]["total"] == 6 * original["total"]


def test_deferred_source_replay_cannot_add_a_forged_attack():
    game = LocalGame(4, [3, 6])
    rows = game.certificate(False)
    record = {"schema": "connectplay-local-attack-pool-v1", "size": 4,
              "witnesses": [{"targets": [3, 6], "attack": rows, "checked_states": -1}]}
    witnesses = extract_attacks(record, 4, verify=False)
    with pytest.raises(ValueError, match="replay count"):
        search_coverage(BandTiling(2, (0, 0), shared=True), 3,
                        reuse_attacks=witnesses, max_rounds=0)
