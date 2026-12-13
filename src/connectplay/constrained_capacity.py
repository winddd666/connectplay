"""CEGIS for several simultaneous physical line-capacity requirements."""

import random
from time import monotonic

import z3

from connectplay.block_grouped import verify_defense, verify_local_certificate
from connectplay.block_search import LocalGame, SearchLimit, TemplateLimit
from connectplay.local_capacity import (
    attack_clause,
    capacity_report,
    digest,
    make_capacity_problem,
    verify_capacity_problem,
)

PROBLEM_SCHEMA = "connectplay-constrained-physical-capacity-problem-v1"
RESULT_SCHEMA = "connectplay-constrained-physical-capacity-result-v1"


def _canonical_constraints(constraints):
    rows = []
    names = set()
    for row in constraints:
        if not isinstance(row, dict) or set(row) != {"name", "directions", "minimum"}:
            raise ValueError("each capacity constraint needs exactly name, directions and minimum")
        name, directions, minimum = row["name"], row["directions"], row["minimum"]
        if (not isinstance(name, str) or not name or name in names
                or not isinstance(directions, list) or not directions
                or any(type(direction) is not int or direction not in range(4)
                       for direction in directions)
                or directions != sorted(set(directions))
                or type(minimum) is not int or minimum < 1):
            raise ValueError("invalid simultaneous capacity constraint")
        names.add(name)
        rows.append({"name": name, "directions": directions, "minimum": minimum})
    if not rows:
        raise ValueError("at least one capacity constraint is required")
    return rows


def make_constrained_problem(cells, k, constraints, *, source=None):
    rows = _canonical_constraints(constraints)
    base = make_capacity_problem(cells, k, 1, source=source)
    problem = {
        **base,
        "schema": PROBLEM_SCHEMA,
        "constraints": rows,
        "scope": "one physical block; all simultaneous requirements must hold on the same "
                 "safe target family",
    }
    problem["problem_sha256"] = digest(
        {key: value for key, value in problem.items() if key != "problem_sha256"}
    )
    verify_constrained_problem(problem)
    return problem


def verify_constrained_problem(problem):
    if (problem.get("schema") != PROBLEM_SCHEMA
            or problem.get("problem_sha256") != digest(
                {key: value for key, value in problem.items() if key != "problem_sha256"}
            )):
        raise ValueError("constrained capacity problem identity differs")
    constraints = _canonical_constraints(problem.get("constraints"))
    if constraints != problem["constraints"]:
        raise ValueError("capacity constraints are not canonical")
    plain = {key: value for key, value in problem.items()
             if key not in {"problem_sha256", "constraints"}}
    plain["schema"] = "connectplay-physical-local-capacity-problem-v1"
    plain["scope"] = "one actual physical block; all real k-line intersections of size >=2"
    plain["problem_sha256"] = digest(plain)
    return verify_capacity_problem(plain)


def constrained_report(problem, targets):
    verify_constrained_problem(problem)
    base = capacity_report(problem, targets)
    scores = {
        row["name"]: sum(base["by_direction"][direction] for direction in row["directions"])
        for row in problem["constraints"]
    }
    return {
        **base,
        "constraint_scores": scores,
        "constraints_satisfied": all(
            scores[row["name"]] >= row["minimum"] for row in problem["constraints"]
        ),
    }


def constrained_model(problem):
    masks = verify_constrained_problem(problem)
    variables = {mask: z3.Bool(f"select_{mask}") for mask in masks}
    covered = []
    for line in problem["lines"]:
        covered.append(z3.Or([
            variable for target, variable in variables.items()
            if target & line["intersection_mask"] == target
        ]))
    solver = z3.Solver()
    for row in problem["constraints"]:
        solver.add(z3.Sum([
            z3.If(flag, 1, 0)
            for flag, line in zip(covered, problem["lines"], strict=True)
            if line["direction_index"] in row["directions"]
        ]) >= row["minimum"])
    return solver, variables


def _check_attack(size, witness):
    checked = verify_local_certificate(size, witness["targets"], witness["attack"], False)
    if checked != witness["checked_states"]:
        raise ValueError("stored attack replay count differs")
    return checked


def verify_constrained_result(result, *, solver_seconds=30):
    problem = result["problem"]
    solver, variables = constrained_model(problem)
    if (result.get("schema") != RESULT_SCHEMA
            or result.get("problem_sha256") != problem["problem_sha256"]
            or result.get("status") not in {
                "safe", "constraints_infeasible", "time_limit", "local_limit", "smt_unknown",
                "round_limit",
            }):
        raise ValueError("invalid constrained capacity result identity or status")
    attack_states = 0
    for witness in result["attack_pool"]:
        attack_states += _check_attack(problem["size"], witness)
        solver.add(attack_clause(variables, witness["targets"]))
    certificate = result["best_certificate"]
    defense_states = 0
    if certificate is None:
        if result["best_report"] is not None:
            raise ValueError("capacity report lacks a defense certificate")
    else:
        defense_states = verify_defense(problem["size"], certificate)
        if result["best_report"] != constrained_report(problem, certificate["targets"]):
            raise ValueError("safe certificate capacity report differs")
    if (result["status"] == "safe"
            and (certificate is None
                 or result["best_report"]["constraints_satisfied"] is not True)):
        raise ValueError("safe status does not satisfy every capacity constraint")
    if result["status"] == "constraints_infeasible":
        if certificate is not None and result["best_report"]["constraints_satisfied"]:
            raise ValueError("infeasible result also contains a satisfying defense")
        solver.set(timeout=max(1, int(1000 * solver_seconds)))
        if solver.check() != z3.unsat:
            raise ValueError("infeasibility lacks replayed-attack UNSAT")
    for pending in result["unresolved"]:
        if (pending["candidate_sha256"] != digest(pending["targets"])
                or not constrained_report(problem, pending["targets"])["constraints_satisfied"]):
            raise ValueError("unresolved candidate is not bound to the stated constraints")
    return {
        "verified": True,
        "status": result["status"],
        "attack_states": attack_states,
        "defense_states": defense_states,
        "constraints_infeasible": result["status"] == "constraints_infeasible",
    }


def search_constrained_capacity(problem, *, game_factory=LocalGame, initial=None,
                                reuse_attacks=(),
                                max_states=5_000_000, minimize_states=100_000,
                                max_rounds=100_000, max_seconds=300,
                                local_seconds=30, seed=0, on_event=None):
    if (max_states < 0 or minimize_states < 0 or max_rounds < 0 or max_seconds <= 0
            or local_seconds <= 0 or type(seed) is not int or not 0 <= seed < 2**31):
        raise ValueError("invalid constrained search limits")
    setup_started = monotonic()
    solver, variables = constrained_model(problem)
    proof_solver, proof_variables = constrained_model(problem)
    solver.set(random_seed=seed)
    rng = random.Random(seed)
    best = initial
    best_report = None if best is None else constrained_report(problem, best["targets"])
    if best is not None:
        verify_defense(problem["size"], best)
    reuse_attacks = list(reuse_attacks)
    attacks = {}
    unresolved = []
    rounds = calls = states = minimize_calls = minimize_limits = 0
    oracle_seconds = proof_seconds = replay_seconds = 0.0
    status = "round_limit"

    def emit(kind, **data):
        if on_event is not None:
            on_event({"event": kind, "round": rounds, **data})

    def witness(game, safe):
        nonlocal proof_seconds, replay_seconds
        mark = monotonic()
        proof = game.certificate(safe)
        proof_seconds += monotonic() - mark
        targets = list(game.targets)
        mark = monotonic()
        checked = verify_local_certificate(problem["size"], targets, proof, safe)
        replay_seconds += monotonic() - mark
        return {"targets": targets, "defense" if safe else "attack": proof,
                "checked_states": checked}

    def solve(targets, budget, candidate_deadline):
        nonlocal calls, states, oracle_seconds
        game = game_factory(problem["size"], targets, budget, deadline=candidate_deadline)
        calls += 1
        mark = monotonic()
        try:
            safe = game.safe()
        finally:
            states += game.visited
            oracle_seconds += monotonic() - mark
        return game, safe

    def register(witness_record):
        key = tuple(sorted(set(witness_record["targets"])))
        if key not in attacks:
            _check_attack(problem["size"], witness_record)
            attacks[key] = witness_record
            solver.add(attack_clause(variables, key))
            proof_solver.add(attack_clause(proof_variables, key))
            emit("attack", targets=list(key), checked_states=witness_record["checked_states"])

    for witness_record in reuse_attacks:
        register(witness_record)
    started = monotonic()
    deadline = started + max_seconds

    while rounds < max_rounds:
        if best_report is not None and best_report["constraints_satisfied"]:
            status = "safe"
            break
        if monotonic() >= deadline:
            status = "time_limit"
            break
        solver.set(timeout=max(1, int(1000 * (deadline - monotonic()))))
        verdict = solver.check()
        if verdict == z3.unsat:
            proof_solver.set(timeout=max(1, int(1000 * (deadline - monotonic()))))
            status = "constraints_infeasible" if proof_solver.check() == z3.unsat else "smt_unknown"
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
            remaining = [mask for mask in chosen if mask != target]
            if constrained_report(problem, remaining)["constraints_satisfied"]:
                chosen = remaining
        requested = list(LocalGame(problem["size"], chosen).targets)
        if not constrained_report(problem, requested)["constraints_satisfied"]:
            raise ValueError("candidate normalization lost a capacity requirement")
        emit("candidate", targets=requested, candidate_sha256=digest(requested),
             report=constrained_report(problem, requested))
        candidate_deadline = min(deadline, monotonic() + local_seconds)
        try:
            game, safe = solve(requested, max_states, candidate_deadline)
            record = witness(game, safe)
            emit("candidate_proved", defender=safe, targets=record["targets"],
                 checked_states=record["checked_states"])
            if safe:
                best = record
                best_report = constrained_report(problem, record["targets"])
                status = "safe"
                break
            register(record)
            core = list(game.targets)
            order = core.copy()
            rng.shuffle(order)
            for target in order:
                smaller = [mask for mask in core if mask != target]
                minimize_calls += 1
                try:
                    small, small_safe = solve(smaller, min(max_states, minimize_states),
                                              candidate_deadline)
                    if not small_safe:
                        reduced = witness(small, False)
                        register(reduced)
                        core = reduced["targets"]
                except SearchLimit:
                    minimize_limits += 1
                    if monotonic() >= candidate_deadline:
                        break
        except SearchLimit as error:
            pending = {"targets": requested, "candidate_sha256": digest(requested),
                       "reason": str(error), "round": rounds}
            unresolved.append(pending)
            status = "time_limit" if isinstance(error, TemplateLimit) else "local_limit"
            emit("unresolved", **pending)
            break
    result = {
        "schema": RESULT_SCHEMA,
        "problem": problem,
        "problem_sha256": problem["problem_sha256"],
        "status": status,
        "best_certificate": best,
        "best_report": best_report,
        "attack_pool": list(attacks.values()),
        "reused_attack_records": len(reuse_attacks),
        "unresolved": unresolved,
        "rounds": rounds,
        "local_calls": calls,
        "local_states": states,
        "minimize_calls": minimize_calls,
        "minimize_limits": minimize_limits,
        "setup_seconds": round(started - setup_started, 3),
        "search_seconds": round(monotonic() - started, 3),
        "oracle_seconds": round(oracle_seconds, 3),
        "certificate_seconds": round(proof_seconds, 3),
        "replay_seconds": round(replay_seconds, 3),
        "limits": {"max_states": max_states, "minimize_states": minimize_states,
                   "max_rounds": max_rounds, "max_seconds": max_seconds,
                   "local_seconds": local_seconds, "seed": seed},
        "proof_basis": "complete physical line enumeration plus independently replayed "
                       "Maker attack clauses",
    }
    return result
