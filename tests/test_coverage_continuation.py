"""Heuristic continuation preserves independently checkable coverage bounds."""

import json
from copy import deepcopy
from time import monotonic

import pytest

pytest.importorskip("z3")

from connectplay import block_coverage
from connectplay.block_coverage import search_coverage, verify_partial
from connectplay.block_search import BandTiling, LocalGame, SearchLimit, TemplateLimit, replay_local
from connectplay.zetters import TARGETS


def small_tiling():
    return BandTiling(2, (0, 0), shared=True)


def checked_attack():
    game = LocalGame(4, [3, 6])
    rows = game.certificate(False)
    return {"targets": [3, 6], "attack": rows,
            "checked_states": replay_local(4, [3, 6], rows, False)}


def test_skipping_all_unknowns_does_not_prove_optimality():
    result = search_coverage(small_tiling(), 3, max_states=0, max_seconds=10,
                             on_local_limit="skip", seed=2)
    verify_partial(result)
    assert result["status"] == "exploration_exhausted"
    assert result["rounds"] > 1
    assert result["coverage"]["covered"] == 0
    assert result["upper_bound"] == result["coverage"]["total"]
    assert result["heuristic_skips"] > 0
    assert result["unresolved"] and not result["attacks"]
    forged = deepcopy(result)
    forged.update(status="optimal", upper_bound=0)
    with pytest.raises(ValueError, match="upper bound"):
        verify_partial(forged)


def test_resume_revisits_unknowns_and_replays_attack_pool():
    first = search_coverage(small_tiling(), 3, max_states=0, max_rounds=3,
                            on_local_limit="skip", seed=3, reuse_attacks=[checked_attack()])
    resumed = search_coverage(small_tiling(), 3, resume=json.loads(json.dumps(first)),
                              revisit_unresolved=True, on_local_limit="skip", seed=4)
    verify_partial(resumed)
    assert resumed["status"] == "optimal"
    assert resumed["coverage"]["covered"] > 0
    assert resumed["attack_pool"]
    reused = search_coverage(small_tiling(), 3, resume=resumed, max_rounds=0)
    verify_partial(reused)
    assert reused["coverage"] == resumed["coverage"]
    assert reused["attack_pool"] == resumed["attack_pool"]
    assert reused["upper_bound"] == resumed["upper_bound"]
    with pytest.raises(ValueError, match="geometry or k"):
        search_coverage(small_tiling(), 4, resume=resumed)
    forged = deepcopy(resumed)
    forged["attack_pool"][0]["checked_states"] += 1
    with pytest.raises(ValueError, match="replay"):
        search_coverage(small_tiling(), 3, resume=forged)


def test_unresolved_certificate_failure_preserves_complete_candidate():
    class UncertifiedGame(LocalGame):
        def safe(self, black=0, white=0):
            return False

        def certificate(self, defender):
            raise SearchLimit("certificate budget")

    events = []
    result = search_coverage(small_tiling(), 3, game_factory=UncertifiedGame,
                             on_event=events.append)
    verify_partial(result)
    assert result["status"] == "local_limit"
    record, = result["unresolved"]
    assert record["stage"] == "certificate"
    assert record["oracle_verdict"] is False
    assert record["selection"]
    assert any(event["event"] == "unresolved" for event in events)
    forged = deepcopy(result)
    forged["unresolved"][0]["candidate_sha256"] = "forged"
    with pytest.raises(ValueError, match="hash"):
        verify_partial(forged)


def test_attack_is_journaled_before_minimization_exhausts():
    class BoundedMinimization(LocalGame):
        def safe(self, black=0, white=0):
            if self.max_states == 0:
                raise TemplateLimit("minimization deadline")
            return super().safe(black, white)

    events = []
    game = LocalGame(12, TARGETS)
    rows = game.certificate(True)
    initial = [{"kind": kind, "targets": list(TARGETS), "defense": rows,
                "checked_states": replay_local(12, list(TARGETS), rows, True)} for kind in (0, 1)]
    result = search_coverage(BandTiling(4, (0, 1, 2)), initial=initial,
                             game_factory=BoundedMinimization, minimize_states=0,
                             on_event=events.append, max_rounds=1)
    verify_partial(result)
    assert result["attack_pool"]
    assert any(event["event"] == "attack" for event in events)
    assert not result["unresolved"]


def test_seeded_candidate_orders_and_unresolved_resume_are_durable():
    results = [search_coverage(small_tiling(), 3, seed=seed, max_states=0, max_rounds=1,
                               on_local_limit="skip") for seed in range(6)]
    selections = {tuple(map(tuple, result["unresolved"][0]["selection"])) for result in results}
    assert len(selections) > 1
    first = results[0]
    continued = search_coverage(small_tiling(), 3, resume=first, max_states=0,
                                max_rounds=1, on_local_limit="skip")
    assert continued["unresolved"][:1] == first["unresolved"]
    assert continued["heuristic_skips"] == 2
    verify_partial(continued)


def test_locally_checked_attacks_transport_across_geometry_kinds():
    first = search_coverage(small_tiling(), 3, reuse_attacks=[checked_attack()])
    larger = BandTiling(2, (0, 0), column_period=2, shared=False)
    result = search_coverage(larger, 3, reuse_attacks=first["attack_pool"], max_rounds=0)
    verify_partial(result)
    assert len(result["attack_pool"]) == len(first["attack_pool"])
    assert {attack["kind"] for attack in result["attacks"]} == {0, 1, 2, 3}


def test_improvement_mode_weakens_candidates_and_still_reaches_proved_optimum():
    limited = search_coverage(small_tiling(), 3, seed=0, max_states=0, max_rounds=1,
                              candidate_mode="improve")
    verify_partial(limited)
    assert len(limited["unresolved"][0]["selection"]) == 1
    exact = search_coverage(small_tiling(), 3, seed=0, candidate_mode="improve")
    verify_partial(exact)
    assert exact["status"] == "optimal"
    assert exact["coverage"]["covered"] == exact["upper_bound"] == 8


def test_optional_search_clock_excludes_verified_input_setup(monkeypatch):
    clock = {"time": monotonic()}
    monkeypatch.setattr(block_coverage, "monotonic", lambda: clock["time"])

    def slow_setup(event):
        if event["event"] == "attack":
            clock["time"] += 100

    old = search_coverage(small_tiling(), 3, reuse_attacks=[checked_attack()],
                          on_event=slow_setup, max_seconds=10, max_rounds=1)
    assert old["status"] == "time_limit" and old["rounds"] == 0
    result = search_coverage(small_tiling(), 3, reuse_attacks=[checked_attack()],
                             on_event=slow_setup, max_seconds=10, max_rounds=1, exclude_setup=True)
    verify_partial(result)
    assert result["rounds"] == 1
    assert result["setup_seconds"] == 100
    assert result["search_seconds"] == 0
