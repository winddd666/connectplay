"""Exact integer pricing of a source-bound rational periodic coverage dual.

The CEGIS and result replay below are copied from weighted_capacity.py
0b879be468a15e865a0c9125b9c53b4ec4cecf2af737754ee5a1103755a5bbc5.
The original binary module is unchanged. Only the problem/weighted report,
schema names and explicit scaled-result metadata differ.
"""

import hashlib
import json
import random
from collections import defaultdict
from fractions import Fraction
from math import lcm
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

PROBLEM_SCHEMA = "connectplay-physical-rational-weighted-capacity-problem-v1"
RESULT_SCHEMA = "connectplay-local-rational-weighted-capacity-search-v1"
INDEX_CONVENTION = "4*((y%height)*width+x%width)+direction_index"
THRESHOLD_RULE = "lcm(weight_denominators)*source_kind_maximum+1"


def pair(value):
    value = Fraction(value)
    return [value.numerator, value.denominator]


def reduced_fraction(value):
    if (not isinstance(value, list) or len(value) != 2
            or any(type(v) is not int for v in value) or value[1] <= 0):
        raise ValueError("source rational must be an exact numerator/positive-denominator pair")
    result = Fraction(*value)
    if pair(result) != value:
        raise ValueError("source rational pairs must be reduced")
    return result


def bound_parameters(raw, kind_index, expected_bound_sha256=None):
    """Read a bound's exact original bytes; never accept floating-point weights."""
    if not isinstance(raw, bytes):
        raise ValueError("the exact original periodic-bound bytes are required")
    file_sha = hashlib.sha256(raw).hexdigest()
    if expected_bound_sha256 is not None and file_sha != expected_bound_sha256:
        raise ValueError("original periodic-bound byte SHA differs")
    try:
        record = json.loads(raw)
        certificate = record["result"]["certificate"]
        period = record["period"]
        if (record["result"]["status"] not in (
                "bound_verified", "bound_verified_above_threshold")
                or not isinstance(period, list) or len(period) != 2
                or any(type(v) is not int or v <= 0 for v in period)
                or type(certificate["line_count"]) is not int
                or certificate["line_count"] != 4 * period[0] * period[1]):
            raise ValueError("source has no explicit rational bound on this complete period")
        weights = [reduced_fraction(value) for value in certificate["weights"]]
        maxima = [reduced_fraction(value) for value in certificate["kind_maxima"]]
        if (len(weights) != certificate["line_count"] or not any(weights)
                or any(not 0 <= weight <= 1 for weight in weights)
                or not maxima or any(value < 0 for value in maxima)
                or type(kind_index) is not int or not 0 <= kind_index < len(maxima)):
            raise ValueError("invalid source weights, physical kind or source maximum")
        upper = certificate["line_count"] - sum(weights) + sum(maxima)
        if (reduced_fraction(certificate["upper_bound"]) != upper
                or reduced_fraction(certificate["density_upper_bound"])
                != upper / certificate["line_count"]):
            raise ValueError("source bound arithmetic differs from its complete rational weights")
        scale = lcm(*(weight.denominator for weight in weights))
        scaled = [scale * value for value in maxima]
        if any(value.denominator != 1 for value in scaled):
            raise ValueError("source kind maximum is not integral under the exact weight LCM")
    except (KeyError, TypeError, json.JSONDecodeError) as error:
        raise ValueError("malformed original periodic bound") from error
    return {"record": record, "source_file_sha256": file_sha, "period": period,
            "rational_weights": list(map(pair, weights)), "scale": scale,
            "integer_weights": [int(scale * value) for value in weights],
            "kind_index": kind_index, "source_kind_maximum": pair(maxima[kind_index]),
            "scaled_kind_maximum": int(scaled[kind_index]),
            "threshold": int(scaled[kind_index]) + 1}


def make_rational_weighted_problem(cells, k, periodic_bound_bytes, kind_index, *,
                                   source=None, expected_bound_sha256=None):
    data = bound_parameters(periodic_bound_bytes, kind_index, expected_bound_sha256)
    base = make_capacity_problem(cells, k, data["threshold"], source=source)
    width, height = data["period"]
    indices = [4 * ((line["start"][1] % height) * width + line["start"][0] % width)
               + line["direction_index"] for line in base["lines"]]
    problem = {**base, "schema": PROBLEM_SCHEMA,
               "periodic_weights": {"period": data["period"],
                                    "values": data["integer_weights"],
                                    "rational_values": data["rational_weights"],
                                    "scale": data["scale"], "index_convention": INDEX_CONVENTION},
               "line_periodic_indices": indices,
               "line_weights": [data["integer_weights"][index] for index in indices],
               "weight_source": {"source_record_json": periodic_bound_bytes.decode("utf-8"),
                                 "source_file_sha256": data["source_file_sha256"],
                                 "canonical_record_sha256": digest(data["record"]),
                                 "kind_index": kind_index, "scale": data["scale"],
                                 "source_kind_maximum": data["source_kind_maximum"],
                                 "scaled_kind_maximum": data["scaled_kind_maximum"],
                                 "threshold_rule": THRESHOLD_RULE},
               "scope": "single-block integer-scaled pricing of these exact rational weights; "
                        "all distinct real lines, no minimum raw capacity; no global defense claim"}
    problem["problem_sha256"] = digest({key: value for key, value in problem.items()
                                         if key != "problem_sha256"})
    verify_rational_weighted_problem(problem, expected_bound_sha256=expected_bound_sha256)
    return problem


def verify_rational_weighted_problem(problem, *, expected_bound_sha256=None):
    if (problem.get("schema") != PROBLEM_SCHEMA
            or problem["problem_sha256"] != digest({key: value for key, value in problem.items()
                                                    if key != "problem_sha256"})):
        raise ValueError("rational weighted problem identity differs")
    source = problem["weight_source"]
    raw = source["source_record_json"].encode("utf-8")
    data = bound_parameters(raw, source["kind_index"], expected_bound_sha256)
    if (source["source_file_sha256"] != data["source_file_sha256"]
            or source["canonical_record_sha256"] != digest(data["record"])
            or source["threshold_rule"] != THRESHOLD_RULE
            or type(source["scale"]) is not int or source["scale"] != data["scale"]
            or source["source_kind_maximum"] != data["source_kind_maximum"]
            or type(source["scaled_kind_maximum"]) is not int
            or source["scaled_kind_maximum"] != data["scaled_kind_maximum"]
            or type(problem["threshold"]) is not int
            or problem["threshold"] != data["threshold"]):
        raise ValueError("exact original bound, scale or strict pricing threshold differs")
    objective = problem["periodic_weights"]
    if (objective["period"] != data["period"]
            or objective["values"] != data["integer_weights"]
            or any(type(v) is not int for v in objective["values"])
            or objective["rational_values"] != data["rational_weights"]
            or type(objective["scale"]) is not int or objective["scale"] != data["scale"]
            or objective["index_convention"] != INDEX_CONVENTION):
        raise ValueError("scaled periodic weights differ from the original rational function")
    plain = {key: value for key, value in problem.items() if key not in {
        "problem_sha256", "periodic_weights", "line_weights", "line_periodic_indices",
        "weight_source"}}
    plain["schema"] = "connectplay-physical-local-capacity-problem-v1"
    plain["problem_sha256"] = digest(plain)
    masks = verify_capacity_problem(plain)
    width, height = data["period"]
    indices, weights = [], []
    for line in plain["lines"]:
        x, y = line["start"]
        index = ((y % height) * width + x % width) * 4 + line["direction_index"]
        indices.append(index)
        weights.append(data["integer_weights"][index])
    if (problem["line_periodic_indices"] != indices or problem["line_weights"] != weights
            or any(type(v) is not int for v in problem["line_weights"])
            or any(type(v) is not int for v in problem["line_periodic_indices"])):
        raise ValueError("distinct real-line weights or independent periodic folding differs")
    record, physical = data["record"], problem["source"]
    if record.get("tiling") is not None:
        if (physical.get("tiling") != record["tiling"]
                or physical.get("geometry_index") != record["geometry_index"]
                or physical.get("kind") != data["kind_index"]
                or physical.get("tile", [None, None, None])[2] != data["kind_index"]
                or problem["k"] != 7):
            raise ValueError("pricing physical source does not match the bound geometry and kind")
        tiling = decode_tiling(record["tiling"])
        if (tuple(data["period"]) != tiling.period or tiling.size != problem["size"]
                or tiling.kind_count != len(record["result"]["certificate"]["kind_maxima"])):
            raise ValueError("pricing period or physical kind count differs from the bound")
    elif problem["size"] >= 24 or "tiling" in physical:
        raise ValueError("actual large-block pricing requires an explicitly bound source tiling")
    return masks


def rational_weighted_report(problem, targets):
    report = capacity_report(problem, targets)
    covered = report["covered_line_indices"]
    directions = [0, 0, 0, 0]
    for index in covered:
        directions[problem["lines"][index]["direction_index"]] += problem["line_weights"][index]
    scale = problem["periodic_weights"]["scale"]
    return {**report, "weighted_total": sum(directions), "weighted_by_direction": directions,
            "weighted_covered_line_indices": [i for i in covered if problem["line_weights"][i]],
            "weight_scale": scale,
            "rational_weighted_total": pair(Fraction(sum(directions), scale)),
            "rational_weighted_by_direction": [pair(Fraction(value, scale))
                                                for value in directions]}


def rational_weighted_model(problem):
    masks = verify_rational_weighted_problem(problem)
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


def verify_rational_weighted_result(result, *, max_solver_seconds=10):
    problem = result["problem"]
    solver, variables = rational_weighted_model(problem)
    scale = problem["periodic_weights"]["scale"]
    if (type(result.get("weight_scale")) is not int or result["weight_scale"] != scale
            or result.get("priced_kind_index") != problem["weight_source"]["kind_index"]
            or result.get("weight_source_file_sha256")
            != problem["weight_source"]["source_file_sha256"]):
        raise ValueError("result changed the exact scale or priced source kind")
    if result.get("capacity_upper_bound") is not None:
        raise ValueError("a weighted certificate cannot claim an unweighted capacity upper bound")
    if (result.get("schema") != "connectplay-local-rational-weighted-capacity-search-v1"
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
        if (report != rational_weighted_report(problem, cert["targets"])
                or type(report["weighted_total"]) is not int
                or any(type(value) is not int for value in report["weighted_by_direction"])):
            raise ValueError("claimed capacity differs from actual physical lines")
    reached = report is not None and report["weighted_total"] >= problem["threshold"]
    if result["threshold_reached"] is not reached:
        raise ValueError("a below-threshold initial policy was called a solution")
    if result["status"] == "safe" and not reached:
        raise ValueError("capacity success lacks a threshold-reaching checked policy")
    for item in result["unresolved"]:
        if (any(target not in variables for target in item["requested"])
                or item["candidate_sha256"] != digest(item["requested"])
                or rational_weighted_report(problem, item["requested"])["weighted_total"]
                < problem["threshold"]):
            raise ValueError("unresolved capacity selection is not bound to this question")
    bound = result["weighted_capacity_upper_bound"]
    if bound is not None and type(bound) is not int:
        raise ValueError("the scaled weighted upper bound must be an exact integer")
    if result.get("rational_weighted_capacity_upper_bound") != (
            None if bound is None else pair(Fraction(bound, scale))):
        raise ValueError("unscaled rational upper bound differs from its integer proof")
    if result["status"] == "threshold_infeasible":
        solver.set(timeout=max(1, int(1000 * max_solver_seconds)))
        if reached or bound != problem["threshold"] - 1 or solver.check() != z3.unsat:
            raise ValueError("capacity exclusion lacks replayed-attack UNSAT")
    elif bound is not None:
        raise ValueError("unproved capacity upper bound")
    return {"verified": True, "attack_states": checked_attacks,
            "defense_states": checked_defense, "threshold_reached": reached,
            "weight_scale": scale,
            "weighted_capacity_upper_bound": bound,
            "rational_weighted_capacity_upper_bound": result[
                "rational_weighted_capacity_upper_bound"]}


def search_rational_weighted_capacity(problem, *, game_factory=LocalGame, initial=None,
                    reuse_attacks=(),
                    max_states=500_000, max_rounds=1000, max_seconds=60,
                    local_seconds=10, minimize_states=100_000, seed=0,
                    skip_unresolved=False, resume=None, initial_phase=False,
                    on_event=None, on_checkpoint=None):
    if (max_states < 0 or max_rounds < 0 or max_seconds <= 0 or local_seconds <= 0
            or minimize_states < 0 or type(seed) is not int or not 0 <= seed < 2**31):
        raise ValueError("invalid capacity search limits")
    setup_started = monotonic()
    solver, variables = rational_weighted_model(problem)
    proof_solver, proof_variables = rational_weighted_model(problem)
    solver.set(random_seed=seed)
    rng = random.Random(seed)
    best, best_report = initial, None
    if best is not None:
        verify_defense(problem["size"], best)
        best_report = rational_weighted_report(problem, best["targets"])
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
        verify_rational_weighted_result(resume)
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
        return {"schema": RESULT_SCHEMA, "problem": problem,
                "problem_sha256": problem["problem_sha256"], "status": status,
                "best_certificate": best, "best_capacity": best_report,
                "threshold_reached": best_report is not None
                    and best_report["weighted_total"] >= problem["threshold"],
                "weighted_capacity_upper_bound": upper, "attack_pool": list(attacks.values()),
                "weight_scale": problem["periodic_weights"]["scale"],
                "rational_weighted_capacity_upper_bound": None if upper is None else pair(
                    Fraction(upper, problem["periodic_weights"]["scale"])),
                "priced_kind_index": problem["weight_source"]["kind_index"],
                "weight_source_file_sha256": problem["weight_source"]["source_file_sha256"],
                "unresolved": unresolved, "rounds": rounds, "local_calls": calls,
                "local_states": oracle_states, "minimize_calls": minimize_calls,
                "minimize_limits": minimize_limits, "heuristic_skips": skipped, "limits": limits,
                "setup_seconds": round(started - setup_started, 3),
                "search_seconds": round(monotonic() - started, 3),
                "oracle_solve_seconds": round(oracle_seconds, 3),
                "certificate_generation_seconds": round(proof_seconds, 3),
                "generated_replay_seconds": round(replay_seconds, 3),
                "proof_basis": "exact integer scaling of the source-bound rational weights "
                               "on all distinct physical lines and independently replayed attacks"}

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
            if rational_weighted_report(problem, rest)["weighted_total"] >= problem["threshold"]:
                chosen = rest
        requested = list(LocalGame(problem["size"], chosen).targets)
        if rational_weighted_report(problem, requested)["weighted_total"] < problem["threshold"]:
            raise ValueError("candidate normalization lost required capacity")
        emit("candidate", requested=requested, candidate_sha256=digest(requested),
             capacity=rational_weighted_report(problem, requested)["weighted_total"])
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
                best, best_report = cert, rational_weighted_report(problem, cert["targets"])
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
