"""CEGIS for one block's physical line capacity, with replayed attacks as the only cuts."""

import hashlib
import json
import random
from collections import defaultdict
from time import monotonic

import z3

from connectplay.block_grouped import decode_tiling, verify_defense, verify_local_certificate
from connectplay.block_search import LocalGame, SearchLimit, TemplateLimit
from connectplay.game import DIRECTIONS
from connectplay.policy_capacity import physical_line_catalog


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def _catalog_from_box(cells, k):
    """Independent finite coordinate enumeration; no periodic representative folding."""
    labels = {tuple(point): index for index, point in enumerate(cells)}
    xs, ys = zip(*cells, strict=True)
    result = []
    for x in range(min(xs) - k + 1, max(xs) + k):
        for y in range(min(ys) - k + 1, max(ys) + k):
            for direction, (dx, dy) in enumerate(DIRECTIONS):
                mask = 0
                for offset in range(k):
                    cell = labels.get((x + offset * dx, y + offset * dy))
                    if cell is not None:
                        mask |= 1 << cell
                if mask.bit_count() >= 2:
                    result.append({"start": [x, y], "direction": [dx, dy],
                                   "direction_index": direction, "intersection_mask": mask})
    return result


def make_capacity_problem(cells, k, threshold, *, source=None):
    cells = [list(point) for point in cells]
    if (not 2 <= len(cells) <= 32 or len(cells) % 2 or type(k) is not int or k < 2
            or type(threshold) is not int or threshold < 1
            or any(len(point) != 2 or any(type(v) is not int for v in point) for point in cells)
            or len({tuple(point) for point in cells}) != len(cells)):
        raise ValueError("invalid physical capacity problem")
    lines = [line for line in physical_line_catalog(cells, k)
             if line["intersection_mask"].bit_count() >= 2]
    result = {"schema": "connectplay-physical-local-capacity-problem-v1", "size": len(cells),
              "cells": cells, "k": k, "threshold": threshold, "lines": lines,
              "source": {} if source is None else source,
              "scope": "one actual physical block; all real k-line intersections of size >=2"}
    result["problem_sha256"] = digest(result)
    verify_capacity_problem(result)
    return result


def verify_capacity_problem(problem):
    if (problem.get("schema") != "connectplay-physical-local-capacity-problem-v1"
            or problem["problem_sha256"] != digest({key: value for key, value in problem.items()
                                                    if key != "problem_sha256"})):
        raise ValueError("capacity problem identity differs")
    cells, k = problem["cells"], problem["k"]
    if (type(k) is not int or k < 2 or len(cells) != problem["size"]
            or not 2 <= len(cells) <= 32 or len(cells) % 2
            or type(problem["threshold"]) is not int or problem["threshold"] < 1
            or any(len(point) != 2 or any(type(v) is not int for v in point) for point in cells)
            or len({tuple(point) for point in cells}) != len(cells)):
        raise ValueError("invalid capacity geometry or threshold")
    if _catalog_from_box(cells, k) != problem["lines"]:
        raise ValueError("capacity intersections differ under independent coordinate enumeration")
    source = problem["source"]
    if "tiling" in source:
        tiling = decode_tiling(source["tiling"])
        tile = tuple(source["tile"])
        if ([list(tiling.unlocate(tile, cell)) for cell in range(tiling.size)] != cells
                or any(tiling.locate(tuple(point)) != (tile, tile[2], cell)
                       for cell, point in enumerate(cells))):
            raise ValueError("source tiling and physical block labels differ")
    return sorted({line["intersection_mask"] for line in problem["lines"]})


def capacity_report(problem, targets):
    covered, counts = [], [0] * len(DIRECTIONS)
    for index, line in enumerate(problem["lines"]):
        if any(target & line["intersection_mask"] == target for target in targets):
            covered.append(index)
            counts[line["direction_index"]] += 1
    return {"total": len(covered), "by_direction": counts, "covered_line_indices": covered}


def capacity_model(problem):
    masks = verify_capacity_problem(problem)
    variables = {mask: z3.Bool(f"select_{mask}") for mask in masks}
    multiplicity = defaultdict(int)
    for line in problem["lines"]:
        multiplicity[line["intersection_mask"]] += 1
    score = z3.Sum([count * z3.If(z3.Or([variable for target, variable in variables.items()
                                        if target & intersection == target]), 1, 0)
                    for intersection, count in sorted(multiplicity.items())])
    solver = z3.Solver()
    solver.add(score >= problem["threshold"])
    return solver, variables


def attack_clause(variables, targets):
    """If selected q is inside a, protection of q prevents attack target a."""
    return z3.Or([z3.Not(z3.Or([variable for mask, variable in variables.items()
                               if mask & target == mask])) for target in targets])


def _check_attack(size, witness):
    count = verify_local_certificate(size, witness["targets"], witness["attack"], False)
    if count != witness["checked_states"]:
        raise ValueError("capacity attack replay count differs")
    return count


def verify_capacity_result(result, *, max_solver_seconds=10):
    problem = result["problem"]
    solver, variables = capacity_model(problem)
    if (result.get("schema") != "connectplay-local-capacity-search-v1"
            or result["problem_sha256"] != problem["problem_sha256"]):
        raise ValueError("capacity result changed its physical question")
    if result["status"] not in {"safe", "threshold_infeasible", "round_limit", "time_limit",
                                "local_limit", "smt_unknown", "exploration_exhausted"}:
        raise ValueError("unrecognized capacity result status")
    checked_attacks = sum(_check_attack(problem["size"], witness)
                          for witness in result["attack_pool"])
    solver.add([attack_clause(variables, witness["targets"])
                for witness in result["attack_pool"]])
    cert, report = result["best_certificate"], result["best_capacity"]
    checked_defense = 0
    if cert is None:
        if report is not None:
            raise ValueError("capacity without a certificate")
    else:
        checked_defense = verify_defense(problem["size"], cert)
        if report != capacity_report(problem, cert["targets"]):
            raise ValueError("claimed capacity differs from actual physical lines")
    reached = report is not None and report["total"] >= problem["threshold"]
    if result["threshold_reached"] is not reached:
        raise ValueError("a below-threshold initial policy was called a solution")
    if result["status"] == "safe" and not reached:
        raise ValueError("capacity success lacks a threshold-reaching checked policy")
    for item in result["unresolved"]:
        if (any(target not in variables for target in item["requested"])
                or item["candidate_sha256"] != digest(item["requested"])
                or capacity_report(problem, item["requested"])["total"] < problem["threshold"]):
            raise ValueError("unresolved capacity selection is not bound to this question")
    bound = result["capacity_upper_bound"]
    if result["status"] == "threshold_infeasible":
        solver.set(timeout=max(1, int(1000 * max_solver_seconds)))
        if reached or bound != problem["threshold"] - 1 or solver.check() != z3.unsat:
            raise ValueError("capacity exclusion lacks replayed-attack UNSAT")
    elif bound is not None:
        raise ValueError("unproved capacity upper bound")
    return {"verified": True, "attack_states": checked_attacks,
            "defense_states": checked_defense, "threshold_reached": reached}


def search_capacity(problem, *, game_factory=LocalGame, initial=None, reuse_attacks=(),
                    max_states=500_000, max_rounds=1000, max_seconds=60,
                    local_seconds=10, minimize_states=100_000, seed=0,
                    skip_unresolved=False, resume=None, initial_phase=False,
                    on_event=None, on_checkpoint=None):
    if (max_states < 0 or max_rounds < 0 or max_seconds <= 0 or local_seconds <= 0
            or minimize_states < 0 or type(seed) is not int or not 0 <= seed < 2**31):
        raise ValueError("invalid capacity search limits")
    setup_started = monotonic()
    solver, variables = capacity_model(problem)
    proof_solver, proof_variables = capacity_model(problem)
    solver.set(random_seed=seed)
    rng = random.Random(seed)
    best, best_report = initial, None
    if best is not None:
        verify_defense(problem["size"], best)
        best_report = capacity_report(problem, best["targets"])
    attacks, unresolved = {}, []
    calls = rounds = oracle_states = minimize_calls = minimize_limits = 0
    oracle_seconds = proof_seconds = replay_seconds = 0.0
    skipped = 0
    status, upper = "round_limit", None
    limits = {"max_states": max_states, "max_rounds": max_rounds, "max_seconds": max_seconds,
              "local_seconds": local_seconds, "minimize_states": minimize_states,
              "seed": seed, "skip_unresolved": skip_unresolved,
              "initial_phase": initial_phase}

    def emit(event, **data):
        if on_event is not None:
            on_event({"event": event, "round": rounds, **data})

    def register(witness, checked=False):
        key = tuple(sorted(set(witness["targets"])))
        if not checked:
            _check_attack(problem["size"], witness)
        if key not in attacks:
            attacks[key] = witness
            solver.add(attack_clause(variables, key))
            proof_solver.add(attack_clause(proof_variables, key))
            emit("attack", targets=list(key), checked_states=witness["checked_states"],
                 witness_sha256=digest(witness), witness=witness)

    if resume is not None:
        verify_capacity_result(resume)
        if resume["problem"] != problem:
            raise ValueError("capacity resume problem or physical source differs")
        if resume["best_capacity"] is not None and (best_report is None
                or resume["best_capacity"]["total"] > best_report["total"]):
            best, best_report = resume["best_certificate"], resume["best_capacity"]
        reuse_attacks = [*reuse_attacks, *resume["attack_pool"]]
        unresolved = list(resume["unresolved"])
    for witness in reuse_attacks:
        register(witness)
    if initial_phase and best is not None:
        preferred = [mask for mask in variables
                     if any(target & mask == target for target in best["targets"])]
        for mask, variable in variables.items():
            solver.set_initial_value(variable, z3.BoolVal(mask in preferred))
        emit("initial_phase", preferred_targets=preferred,
             source_certificate_sha256=digest(best), hard_constraints_added=0)
    started = monotonic()
    deadline = started + max_seconds

    def snapshot():
        return {"schema": "connectplay-local-capacity-search-v1", "problem": problem,
                "problem_sha256": problem["problem_sha256"], "status": status,
                "best_certificate": best, "best_capacity": best_report,
                "threshold_reached": best_report is not None
                    and best_report["total"] >= problem["threshold"],
                "capacity_upper_bound": upper, "attack_pool": list(attacks.values()),
                "unresolved": unresolved, "rounds": rounds, "local_calls": calls,
                "local_states": oracle_states, "minimize_calls": minimize_calls,
                "minimize_limits": minimize_limits, "heuristic_skips": skipped, "limits": limits,
                "setup_seconds": round(started - setup_started, 3),
                "search_seconds": round(monotonic() - started, 3),
                "oracle_solve_seconds": round(oracle_seconds, 3),
                "certificate_generation_seconds": round(proof_seconds, 3),
                "generated_replay_seconds": round(replay_seconds, 3),
                "proof_basis": "physical capacity definition and independently replayed attacks"}

    def checkpoint():
        if on_checkpoint is not None:
            on_checkpoint(snapshot())

    def solve(targets, states, local_deadline):
        nonlocal calls, oracle_states, oracle_seconds
        game = game_factory(problem["size"], targets, states, deadline=local_deadline)
        calls += 1
        mark = monotonic()
        try:
            safe = game.safe()
        finally:
            oracle_states += game.visited
            oracle_seconds += monotonic() - mark
        return game, safe

    def witness(game, safe):
        nonlocal proof_seconds, replay_seconds
        mark = monotonic()
        try:
            proof = game.certificate(safe)
        finally:
            proof_seconds += monotonic() - mark
        targets = list(game.targets)
        mark = monotonic()
        try:
            count = verify_local_certificate(problem["size"], targets, proof, safe)
        finally:
            replay_seconds += monotonic() - mark
        return {"targets": targets, "defense" if safe else "attack": proof,
                "checked_states": count}

    checkpoint()
    while rounds < max_rounds:
        if best_report is not None and best_report["total"] >= problem["threshold"]:
            status = "safe"
            break
        if monotonic() >= deadline:
            status = "time_limit"
            break
        solver.set(timeout=max(1, int(1000 * (deadline - monotonic()))))
        verdict = solver.check()
        if verdict == z3.unsat:
            proof_solver.set(timeout=max(1, int(1000 * (deadline - monotonic()))))
            proof = proof_solver.check()
            if proof == z3.unsat:
                status, upper = "threshold_infeasible", problem["threshold"] - 1
            else:
                status = "exploration_exhausted" if proof == z3.sat else "smt_unknown"
            break
        if verdict != z3.sat:
            status = "smt_unknown"
            break
        rounds += 1
        model = solver.model()
        chosen = [mask for mask, variable in variables.items()
                  if z3.is_true(model.eval(variable, model_completion=True))]
        rng.shuffle(chosen)
        chosen.sort(key=int.bit_count)
        for target in chosen.copy():
            rest = [mask for mask in chosen if mask != target]
            if capacity_report(problem, rest)["total"] >= problem["threshold"]:
                chosen = rest
        requested = list(LocalGame(problem["size"], chosen).targets)
        if capacity_report(problem, requested)["total"] < problem["threshold"]:
            raise ValueError("candidate normalization lost required capacity")
        emit("candidate", requested=requested, candidate_sha256=digest(requested),
             capacity=capacity_report(problem, requested)["total"])
        local_deadline = min(deadline, monotonic() + local_seconds)
        stage, safe, proved_attack = "solve", None, False
        try:
            game, safe = solve(requested, max_states, local_deadline)
            emit("candidate_verdict", candidate_sha256=digest(requested),
                 oracle_verdict=safe, visited=game.visited, proof_status="not_yet_replayed")
            stage = "certificate"
            cert = witness(game, safe)
            emit("candidate_proved", candidate_sha256=digest(requested),
                 defender=safe, certificate_sha256=digest(cert),
                 checked_states=cert["checked_states"])
            if safe:
                best, best_report = cert, capacity_report(problem, cert["targets"])
                status = "safe"
                emit("incumbent", capacity=best_report, certificate_sha256=digest(cert))
            else:
                register(cert, checked=True)
                proved_attack = True
                stage = "minimize"
                core = list(game.targets)
                order = core.copy()
                rng.shuffle(order)
                for target in order:
                    smaller = [mask for mask in core if mask != target]
                    minimize_calls += 1
                    try:
                        small, small_safe = solve(smaller, min(max_states, minimize_states),
                                                  local_deadline)
                        if not small_safe:
                            negative = witness(small, False)
                            register(negative, checked=True)
                            core = negative["targets"]
                    except SearchLimit:
                        minimize_limits += 1
                        if monotonic() >= local_deadline:
                            break
        except SearchLimit as error:
            if not proved_attack:
                pending = {"requested": requested, "candidate_sha256": digest(requested),
                           "stage": stage, "oracle_verdict": safe, "reason": str(error),
                           "round": rounds, "proof_status": "unresolved"}
                unresolved.append(pending)
                emit("unresolved", **pending)
                if skip_unresolved:
                    solver.add(attack_clause(variables, requested))
                    skipped += 1
                else:
                    status = "time_limit" if isinstance(error, TemplateLimit) else "local_limit"
                    checkpoint()
                    break
        checkpoint()
    if best_report is not None and best_report["total"] >= problem["threshold"]:
        status = "safe"
    checkpoint()
    return snapshot()
