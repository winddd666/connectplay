"""Proof binding, physical loss coverage, and attack-gated finite modifications."""

from copy import deepcopy
from dataclasses import asdict
from datetime import UTC, datetime

import pytest

pytest.importorskip("z3")

from connectplay.block_coverage import line_report
from connectplay.block_grouped import verify_local_certificate
from connectplay.block_search import BandTiling, LocalGame, SearchLimit
from connectplay.target_strengthening import (
    canonical_targets,
    covered_mask,
    eligible_modifications,
    enumerate_candidates,
    implies,
    physical_signature,
    signature,
    verify_answer,
)
from tools.run_target_strengthening import solve_candidate


def certificate(size, targets, defender=True):
    game = LocalGame(size, targets)
    proof = game.certificate(defender)
    checked = verify_local_certificate(size, targets, proof, defender)
    return {"targets": list(game.targets), "defense" if defender else "attack": proof,
            "checked_states": checked}


def tiny_matrix():
    tiling = BandTiling(2, (0, 0), shared=True)
    baseline_cert = {"kind": 0, **certificate(4, [3, 12])}
    baseline = {"schema": "connectplay-partial-defense-v1", "k": 3,
                "tiling": asdict(tiling), "certificates": [baseline_cert],
                "coverage": line_report(tiling, 3, [baseline_cert])}
    geometry = {"baseline": baseline, "lines": line_report(tiling, 3, [])["gaps"]}
    old = covered_mask(geometry["lines"], {0: [3, 12]})
    present = signature(geometry, 0, [7, 12])
    seed = {"double_gap_index": 0, "targets": canonical_targets(4, [7, 12]),
            "fixed_gap_targets": [12], "removable_long_targets": [7],
            "relevant_intersections": [{"mask": mask} for mask in [3, 5, 10]],
            "occurrences": [{"case": "tiny", "kind": 0,
                             "seed_signature": hex(present), "baseline_signature": hex(old),
                             "seed_gain_signature": hex(present & ~old)}]}
    return {"size": 4, "k": 3, "geometries": {"tiny": geometry}}, seed


def test_finite_envelope_keeps_gap_and_records_both_original_modifications():
    matrix, seed = tiny_matrix()
    rows = enumerate_candidates(matrix, seed)
    assert len({tuple(row["requested"]) for row in rows}) == len(rows)
    modifications = [m for row in rows for m in row["modifications"]]
    assert len(modifications) == 2 * (3 + 3)
    for row in rows:
        assert implies(row["requested"], [12])
        assert all(len(m["added"]) <= 2 and m["removed"] in (None, 7)
                   for m in row["modifications"])
    # Adding 3 already subsumes old 7: retain both add-only and explicit-swap provenance.
    pairing = next(row for row in rows if row["requested"] == [3, 12])
    assert {m["removed"] for m in pairing["modifications"]} == {None, 7}


def test_only_replayed_single_attack_target_unlocks_long_removal():
    row = {"modifications": [{"removed": 7, "added": [5, 10], "phase": 2}]}
    assert not eligible_modifications(row, {})
    assert not eligible_modifications(row, {5: [{"targets": [5, 12]}]})
    assert eligible_modifications(row, {10: [{"targets": [7, 10]}]})


def test_safe_answer_has_complete_coordinate_signature_and_responsible_intersections():
    matrix, seed = tiny_matrix()
    candidate = {"id": "tiny", "requested": [3, 12]}
    answer = {"candidate_id": "tiny", "requested": [3, 12], "status": "safe",
              "certificate": certificate(4, [3, 12]),
              "physical_coverage": physical_signature(matrix, seed, [3, 12])}
    verify_answer(matrix, seed, candidate, answer)
    coverage = answer["physical_coverage"][0]
    assert coverage["gained_from_seed"] and not coverage["lost_from_seed"]
    assert all(row["responsible_parts"] for row in coverage["responsibility"])
    forged = deepcopy(answer)
    forged["physical_coverage"][0]["covered_line_ids"].pop()
    with pytest.raises(ValueError, match="signature"):
        verify_answer(matrix, seed, candidate, forged)
    forged = deepcopy(answer)
    forged["certificate"]["targets"] = [15]
    with pytest.raises(ValueError, match="obligations"):
        verify_answer(matrix, seed, candidate, forged)


def test_monotonic_attack_reuse_binds_actual_obligations_not_only_cell_sets():
    matrix, seed = tiny_matrix()
    candidate = {"id": "bad", "requested": [5, 12]}
    witness = certificate(4, [5, 12], False)
    answer = {"candidate_id": "bad", "requested": [5, 12], "status": "unsafe",
              "witness": witness}
    verify_answer(matrix, seed, candidate, answer)
    assert implies([1, 12], [5, 12])
    assert not implies([3, 12], [5, 12])
    forged = deepcopy(answer)
    forged["witness"] = certificate(4, [3, 6], False)
    with pytest.raises(ValueError, match="not implied"):
        verify_answer(matrix, seed, candidate, forged)


def test_limited_oracle_remains_unknown_without_an_attack(monkeypatch):
    class Limited:
        visited = 0

        def __init__(self, *args, **kwargs):
            pass

        def safe(self):
            raise SearchLimit("test state limit")

    monkeypatch.setattr("tools.run_target_strengthening.ResidualLocalGame", Limited)
    answer = solve_candidate(4, [3, 12], binary="unused", search_seconds=1,
                             proof_seconds=1, max_states=0, minimize_seconds=0,
                             minimize_states=0,
                             stop_epoch=datetime.now(UTC).timestamp() + 60)
    assert answer["status"] == "unknown" and answer["oracle_verdict"] is None
    assert "witness" not in answer and "certificate" not in answer
