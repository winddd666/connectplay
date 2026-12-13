"""Complete physical capacity with explicit periodic integer line weights.

The CEGIS/replay routines below derive from frozen local_capacity.py29b747e...;
only the objective report/key and the separately bound problem schema differ.
"""

import random
from collections import defaultdict
from time import monotonic

import z3

from connectplay.block_grouped import decode_tiling, verify_defense, verify_local_certificate
from connectplay.block_search import LocalGame, SearchLimit, TemplateLimit
from connectplay.local_capacity import (
    _check_attack,
    attack_clause,
    capacity_report,
    digest,
    make_capacity_problem,
    verify_capacity_problem,
)

PROBLEM_SCHEMA = "connectplay-physical-weighted-capacity-problem-v1"
RESULT_SCHEMA = "connectplay-local-weighted-capacity-search-v1"
INDEX_CONVENTION = "4*((y%height)*width+x%width)+direction_index"


def periodic_index(line, period):
    width, height = period
    x, y = line["start"]
    return 4 * ((y % height) * width + x % width) + line["direction_index"]


def make_weighted_problem(cells, k, threshold, period, weights, *, source=None,
                          weight_source=None):
    period, weights = list(period), list(weights)
    if (len(period) != 2 or any(type(v) is not int or v <= 0 for v in period)
            or len(weights) != 4 * period[0] * period[1]
            or any(type(v) is not int or v not in (0, 1) for v in weights)
            or not any(weights)):
        raise ValueError("invalid complete periodic 0/1 weight function")
    base = make_capacity_problem(cells, k, threshold, source=source)
    problem = {**base, "schema": PROBLEM_SCHEMA,
               "periodic_weights": {"period": list(period), "values": list(weights),
                                    "index_convention": INDEX_CONVENTION},
               "weight_source": {} if weight_source is None else weight_source,
               "scope": "weighted objective for one actual physical block; all real complete "
                        "intersections, no minimum unweighted capacity constraint"}
    problem["line_weights"] = [weights[periodic_index(line, period)] for line in base["lines"]]
    problem["problem_sha256"] = digest({key: value for key, value in problem.items()
                                         if key != "problem_sha256"})
    verify_weighted_problem(problem)
    return problem


def verify_weighted_problem(problem):
    if (problem.get("schema") != PROBLEM_SCHEMA
            or problem["problem_sha256"] != digest({key: value for key, value in problem.items()
                                                    if key != "problem_sha256"})):
        raise ValueError("weighted capacity problem identity differs")
    plain = {key: value for key, value in problem.items()
             if key not in {"problem_sha256", "periodic_weights", "line_weights", "weight_source"}}
    plain["schema"] = "connectplay-physical-local-capacity-problem-v1"
    plain["problem_sha256"] = digest(plain)
    masks = verify_capacity_problem(plain)
    objective = problem["periodic_weights"]
    period, values = objective["period"], objective["values"]
    if (len(period) != 2 or any(type(v) is not int or v <= 0 for v in period)
            or len(values) != 4 * period[0] * period[1]
            or any(type(v) is not int or v not in (0, 1) for v in values)
            or not any(values) or objective["index_convention"] != INDEX_CONVENTION):
        raise ValueError("invalid complete periodic 0/1 weight function")
    expected = [values[4 * ((line["start"][1] % period[1]) * period[0]
                           + line["start"][0] % period[0]) + line["direction_index"]]
                for line in plain["lines"]]
    if (problem["line_weights"] != expected
            or any(type(weight) is not int for weight in problem["line_weights"])):
        raise ValueError("physical line weights differ under independent coordinate folding")
    if "tiling" in problem["source"] and tuple(period) != decode_tiling(
            problem["source"]["tiling"]).period:
        raise ValueError("periodic weights and source geometry use different periods")
    source = problem["weight_source"]
    if source:
        certificate = source["periodic_bound_record"]
        if (digest(certificate) != source["canonical_record_sha256"]
                or certificate["period"] != period
                or certificate["tiling"] != problem["source"].get("tiling")
                or certificate["result"]["status"] != "bound_verified"
                or certificate["result"]["certificate"]["line_count"] != len(values)
                or certificate["result"]["certificate"]["weights"] != [[v, 1] for v in values]
                or len(source["source_file_sha256"]) != 64
                or any(c not in "0123456789abcdef" for c in source["source_file_sha256"])):
            raise ValueError("periodic weight source certificate or physical geometry differs")
    return masks


def weighted_report(problem, targets):
    report = capacity_report(problem, targets)
    covered = report["covered_line_indices"]
    directions = [0, 0, 0, 0]
    for index in covered:
        directions[problem["lines"][index]["direction_index"]] += problem["line_weights"][index]
    return {**report, "weighted_total": sum(directions), "weighted_by_direction": directions,
            "weighted_covered_line_indices": [index for index in covered
                                               if problem["line_weights"][index]]}


def weighted_model(problem):
    masks = verify_weighted_problem(problem)
    variables = {mask: z3.Bool(f"select_{mask}") for mask in masks}
    multiplicity = defaultdict(int)
    for line, weight in zip(problem["lines"], problem["line_weights"], strict=True):
        multiplicity[line["intersection_mask"]] += weight
    score = z3.Sum([count * z3.If(z3.Or([variable for target, variable in variables.items()
                                        if target & intersection == target]), 1, 0)
                    for intersection, count in sorted(multiplicity.items())])
    solver = z3.Solver()
    solver.add(score >= problem["threshold"])
    return solver, variables


def verify_weighted_result(result, *, max_solver_seconds=10):
    problem = result["problem"]
    solver, variables = weighted_model(problem)
    if result.get("capacity_upper_bound") is not None:
        raise ValueError("a weighted certificate cannot claim an unweighted capacity upper bound")
    if (result.get("schema") != "connectplay-local-weighted-capacity-search-v1"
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
        if report != weighted_report(problem, cert["targets"]):
            raise ValueError("claimed capacity differs from actual physical lines")
    reached = report is not None and report["weighted_total"] >= problem["threshold"]
    if result["threshold_reached"] is not reached:
        raise ValueError("a below-threshold initial policy was called a solution")
    if result["status"] == "safe" and not reached:
        raise ValueError("capacity success lacks a threshold-reaching checked policy")
    for item in result["unresolved"]:
        if (any(target not in variables for target in item["requested"])
                or item["candidate_sha256"] != digest(item["requested"])
                or weighted_report(problem, item["requested"])["weighted_total"]
                < problem["threshold"]):
            raise ValueError("unresolved capacity selection is not bound to this question")
    bound = result["weighted_capacity_upper_bound"]
    if result["status"] == "threshold_infeasible":
        solver.set(timeout=max(1, int(1000 * max_solver_seconds)))
        if reached or bound != problem["threshold"] - 1 or solver.check() != z3.unsat:
            raise ValueError("capacity exclusion lacks replayed-attack UNSAT")
    elif bound is not None:
        raise ValueError("unproved capacity upper bound")
    return {"verified": True, "attack_states": checked_attacks,
            "defense_states": checked_defense, "threshold_reached": reached}


def search_weighted_capacity(problem, *, game_factory=LocalGame, initial=None, reuse_attacks=(),
                    max_states=500_000, max_rounds=1000, max_seconds=60,
                    local_seconds=10, minimize_states=100_000, seed=0,
                    skip_unresolved=False, resume=None, initial_phase=False,
                    on_event=None, on_checkpoint=None):
    if (max_states < 0 or max_rounds < 0 or max_seconds <= 0 or local_seconds <= 0
            or minimize_states < 0 or type(seed) is not int or not 0 <= seed < 2**31):
        raise ValueError("invalid capacity search limits")
    setup_started = monotonic()
    solver, variables = weighted_model(problem)
    proof_solver, proof_variables = weighted_model(problem)
    solver.set(random_seed=seed)
    rng = random.Random(seed)
    best, best_report = initial, None
    if best is not None:
        verify_defense(problem["size"], best)
        best_report = weighted_report(problem, best["targets"])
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
        verify_weighted_result(resume)
        if resume["problem"] != problem:
            raise ValueError("capacity resume problem or physical source differs")
        if resume["best_capacity"] is not None and (best_report is None
                or resume["best_capacity"]["weighted_total"] > best_report["weighted_total"]):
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
        return {"schema": "connectplay-local-weighted-capacity-search-v1", "problem": problem,
                "problem_sha256": problem["problem_sha256"], "status": status,
                "best_certificate": best, "best_capacity": best_report,
                "threshold_reached": best_report is not None
                    and best_report["weighted_total"] >= problem["threshold"],
                "weighted_capacity_upper_bound": upper, "attack_pool": list(attacks.values()),
                "unresolved": unresolved, "rounds": rounds, "local_calls": calls,
                "local_states": oracle_states, "minimize_calls": minimize_calls,
                "minimize_limits": minimize_limits, "heuristic_skips": skipped, "limits": limits,
                "setup_seconds": round(started - setup_started, 3),
                "search_seconds": round(monotonic() - started, 3),
                "oracle_solve_seconds": round(oracle_seconds, 3),
                "certificate_generation_seconds": round(proof_seconds, 3),
                "generated_replay_seconds": round(replay_seconds, 3),
                "proof_basis": "physical periodic weighted capacity definition "
                               "and independently replayed attacks"}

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
        if best_report is not None and best_report["weighted_total"] >= problem["threshold"]:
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
            if weighted_report(problem, rest)["weighted_total"] >= problem["threshold"]:
                chosen = rest
        requested = list(LocalGame(problem["size"], chosen).targets)
        if weighted_report(problem, requested)["weighted_total"] < problem["threshold"]:
            raise ValueError("candidate normalization lost required capacity")
        emit("candidate", requested=requested, candidate_sha256=digest(requested),
             capacity=weighted_report(problem, requested)["weighted_total"])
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
                best, best_report = cert, weighted_report(problem, cert["targets"])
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
    if best_report is not None and best_report["weighted_total"] >= problem["threshold"]:
        status = "safe"
    checkpoint()
    return snapshot()
