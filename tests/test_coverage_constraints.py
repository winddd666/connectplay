"""Fixed-policy compensation is checked against exact four-cell local games."""

import hashlib
import json
from copy import deepcopy
from dataclasses import asdict
from itertools import product

import pytest

pytest.importorskip("z3")

from connectplay.block_coverage import (
    compose_library,
    coverage_constraints,
    line_report,
    make_coverage_constraints,
    physical_lines,
    preflight_coverage_constraints,
    search_coverage,
    verify_partial,
)
from connectplay.block_search import BandTiling, LocalGame, intersections, replay_local
from tools.prepare_anchored_coverage import positive_control, read_bound
from tools.search_joint_coverage import read_record


def tiling():
    return BandTiling(2, (0, 0), signs=(1,), phases=(0,), column_period=2)


def certificate(targets, kind=0):
    game = LocalGame(4, targets)
    rows = game.certificate(True)
    return {"kind": kind, "targets": list(game.targets), "defense": rows,
            "checked_states": replay_local(4, list(game.targets), rows, True)}


def test_fixed_policy_and_required_line_match_exhaustive_local_families():
    board = tiling()
    fixed = certificate([])
    constraints = make_coverage_constraints(board, 3, fixed=[fixed], required_lines=[17])
    lines = intersections(board, 3)
    pool = sorted({mask for line in lines for kind, mask in line if kind == 1})
    optimum = -1
    for flags in product((False, True), repeat=len(pool)):
        targets = [target for target, enabled in zip(pool, flags, strict=True) if enabled]
        if LocalGame(4, targets).safe():
            candidate = [fixed, certificate(targets, 1)]
            actual = physical_lines(board, 3, candidate)
            if actual[17]["covered"]:
                optimum = max(optimum, sum(line["covered"] for line in actual))
    calls = []

    def oracle(size, targets, *args, **kwargs):
        calls.append(tuple(targets))
        assert targets  # The fixed empty policy must never enter the oracle.
        return LocalGame(size, targets, *args, **kwargs)

    result = search_coverage(board, 3, constraints=constraints, game_factory=oracle,
                             candidate_mode="improve")
    verify_partial(result)
    assert result["status"] == "optimal"
    assert result["coverage"]["covered"] == result["upper_bound"] == optimum == 4
    assert calls
    assert next(cert for cert in result["certificates"] if cert["kind"] == 0) == fixed
    assert result["upper_bound_basis"] == "explicit_constraints_and_replayed_attacks"
    global_result = search_coverage(board, 3)
    assert global_result["coverage"]["covered"] == 8
    forged = deepcopy(result)
    forged.update(schema="connectplay-partial-defense-v1",
                  upper_bound_basis="replayed_attacks_only",
                  bound_scope="declared_geometry_and_k")
    forged.pop("constraints")
    with pytest.raises(ValueError, match="upper bound"):
        verify_partial(forged)


def test_every_fixed_capability_is_an_equality_and_no_fixed_oracle_runs():
    board = tiling()
    fixed = [certificate([3, 12], 0), certificate([5, 10], 1)]
    constraints = make_coverage_constraints(board, 3, fixed=fixed, required_lines=[0, 17])
    solver, variables, _, _ = coverage_constraints(board, 3, constraints)
    import z3

    for (kind, mask), variable in variables.items():
        expected = any(target & mask == target for target in fixed[kind]["targets"])
        assert solver.check(variable != expected) == z3.unsat

    def forbidden(*args, **kwargs):
        raise AssertionError("fixed strategy was passed to an oracle")

    result = search_coverage(board, 3, constraints=constraints, game_factory=forbidden,
                             candidate_mode="improve")
    verify_partial(result)
    assert result["status"] == "optimal" and result["local_calls"] == 0
    assert result["certificates"] == fixed


def test_no_feasible_incumbent_and_heuristic_exhaustion_are_not_exclusion():
    board = tiling()
    fixed = certificate([3, 12])
    constraints = make_coverage_constraints(board, 3, fixed=[fixed], required_lines=[17])
    with pytest.raises(ValueError, match="required physical line"):
        search_coverage(board, 3, constraints=constraints, initial=[fixed])
    result = search_coverage(board, 3, constraints=constraints, max_states=0,
                             on_local_limit="skip", candidate_mode="improve")
    verify_partial(result)
    assert result["status"] == "exploration_exhausted"
    assert result["certificates"] is None and result["coverage"] is None
    assert result["unresolved"]
    forged = deepcopy(result)
    forged["status"] = "infeasible"
    with pytest.raises(ValueError, match="infeasibility"):
        verify_partial(forged)
    forged = deepcopy(result)
    selection = forged["unresolved"][0]["selection"]
    selection.remove([0, 3])
    forged["unresolved"][0]["candidate_sha256"] = hashlib.sha256(json.dumps(
        selection, separators=(",", ":")).encode()).hexdigest()
    with pytest.raises(ValueError, match="declared constraints"):
        verify_partial(forged)


def test_infeasibility_requires_checked_constraints_and_rejects_forgery():
    board = tiling()
    constraints = make_coverage_constraints(board, 3, fixed=[certificate([])], required_lines=[0])
    result = search_coverage(board, 3, constraints=constraints)
    verify_partial(result)
    assert result["status"] == "infeasible" and result["coverage"] is None
    for field, value in (("geometry_sha256", "wrong"), ("physical_lines_sha256", "wrong"),
                         ("required_lines", [8])):
        forged = deepcopy(result)
        forged["constraints"][field] = value
        with pytest.raises(ValueError, match="constraint"):
            verify_partial(forged)
    forged = deepcopy(constraints)
    forged["required_lines"] = [32]
    with pytest.raises(ValueError, match="physical line indices"):
        coverage_constraints(board, 3, forged)
    forged = deepcopy(constraints)
    forged["fixed"][0]["certificate"]["checked_states"] += 1
    with pytest.raises(ValueError, match="policy identity"):
        coverage_constraints(board, 3, forged)


def test_resume_requires_identical_constraints_and_fixed_certificate():
    board = tiling()
    fixed = certificate([3, 12])
    constraints = make_coverage_constraints(board, 3, fixed=[fixed], required_lines=[17])
    first = search_coverage(board, 3, constraints=constraints, max_states=0, max_rounds=1)
    resumed = search_coverage(board, 3, constraints=constraints, resume=first,
                              revisit_unresolved=True)
    verify_partial(resumed)
    assert resumed["coverage"] is not None
    other = make_coverage_constraints(board, 3, fixed=[fixed], required_lines=[8])
    with pytest.raises(ValueError, match="constraints mismatch"):
        search_coverage(board, 3, constraints=other, resume=resumed)
    with pytest.raises(ValueError, match="changed or omitted a fixed"):
        search_coverage(board, 3, constraints=constraints, initial=[certificate([5, 10], 1)])
    forged = deepcopy(resumed)
    forged["certificates"][0] = certificate([])
    forged["coverage"] = line_report(board, 3, forged["certificates"])
    with pytest.raises(ValueError, match="fixed policy"):
        verify_partial(forged)


def test_constrained_library_control_has_an_independently_checked_optimum():
    board = tiling()
    fixed = certificate([])
    constraints = make_coverage_constraints(board, 3, fixed=[fixed], required_lines=[17])
    library = [certificate([5]), certificate([5, 10])]
    result = compose_library(board, 3, library, constraints=constraints)
    verify_partial(result)
    assert result["status"] == "library_optimal" and result["coverage"]["covered"] == 4
    forged = deepcopy(result)
    forged["certificates"] = [fixed, certificate([5], 1)]
    forged["coverage"] = line_report(board, 3, forged["certificates"])
    with pytest.raises(ValueError, match="library optimum"):
        verify_partial(forged)
    excluded = compose_library(board, 3, [certificate([3, 12])], constraints=constraints)
    verify_partial(excluded)
    assert excluded["status"] == "library_infeasible" and excluded["coverage"] is None


def test_preflight_reports_only_relaxation_sat_or_checked_finite_exclusion():
    board = tiling()
    fixed = certificate([])
    possible = make_coverage_constraints(board, 3, fixed=[fixed], required_lines=[17])
    result = preflight_coverage_constraints(board, 3, possible)
    verify_partial(result)
    assert result["status"] == "constraint_relaxation_sat"
    assert result["certificates"] is None and result["local_calls"] == 0
    impossible = make_coverage_constraints(board, 3, fixed=[fixed], required_lines=[0])
    result = preflight_coverage_constraints(board, 3, impossible)
    verify_partial(result)
    assert result["status"] == "infeasible" and result["local_calls"] == 0


def test_journal_recovers_null_incumbent_and_preserves_constraint_binding(tmp_path):
    board = tiling()
    constraints = make_coverage_constraints(board, 3, fixed=[certificate([])], required_lines=[17])
    events = []
    result = search_coverage(board, 3, constraints=constraints, max_states=0, max_rounds=1,
                             on_event=events.append)
    header = {"event": "configuration", "tiling": asdict(board), "k": 3, "name": "fixed",
              "baseline_certificates": None, "baseline_coverage": None, "parent_sha256": "parent",
              "constraints": constraints, "constraints_sha256": result["constraints_sha256"]}
    path = tmp_path / "events.jsonl"
    path.write_text("".join(json.dumps(event) + "\n" for event in [header, *events]))
    recovered, _ = read_record(path)
    verify_partial(recovered)
    assert recovered["certificates"] is None and recovered["coverage"] is None
    resumed = search_coverage(board, 3, constraints=constraints, resume=recovered,
                              revisit_unresolved=True)
    verify_partial(resumed)
    assert resumed["status"] == "optimal"


def test_preparation_has_nonempty_physical_gain_and_a_checked_strict_preflight(tmp_path):
    row = positive_control(tmp_path / "positive")
    assert row["gained"] == row["lost"] == 1
    obligations, _ = read_bound(tmp_path / "positive" / row["files"]["obligations"]["path"])
    assert set(obligations["gained_lines"]) == (set(obligations["anchored_covered_lines"])
                                               - set(obligations["baseline_covered_lines"]))
    strict, _ = read_bound(tmp_path / "positive" / row["files"]["strict_preflight"]["path"])
    verify_partial(strict)
    assert strict["status"] == "infeasible"
    result, _ = read_bound(tmp_path / "positive" / "exact-result.json.gz")
    verify_partial(result)
    assert result["coverage"]["covered"] == row["expected_covered"]
