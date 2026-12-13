"""Certified partial defenses, with bounded search for better periodic coverage."""

import hashlib
import json
import random
from dataclasses import asdict
from itertools import combinations, product
from time import monotonic

import z3

from connectplay.block_grouped import decode_tiling, verify_defense, verify_local_certificate
from connectplay.block_search import (
    BandTiling,
    LocalGame,
    SearchLimit,
    TemplateLimit,
    intersections,
)
from connectplay.game import DIRECTIONS


def physical_lines(tiling, k, certificates=()):
    """Enumerate physical representatives in the same order as intersections()."""
    selected = {c["kind"]: c["targets"] for c in certificates}
    lines = []
    px, py = tiling.period
    for x, y, (dx, dy) in product(range(px), range(py), DIRECTIONS):
        parts = {}
        for step in range(k):
            point = x + step * dx, y + step * dy
            tile, kind, cell = tiling.locate(point)
            part = parts.setdefault((tile, kind), {"mask": 0, "points": []})
            part["mask"] |= 1 << cell
            part["points"].append(list(point))
        covered = any(t & p["mask"] == t for (_, kind), p in parts.items()
                      for t in selected.get(kind, ()))
        lines.append({"start": [x, y], "direction": [dx, dy], "covered": covered,
                      "parts": [{"tile": list(tile), "kind": kind, **p}
                                for (tile, kind), p in sorted(parts.items())]})
    return lines


def line_report(tiling, k, certificates):
    """Count physical line representatives, retaining cross-period coordinates."""
    lines = physical_lines(tiling, k, certificates)
    return {"total": len(lines), "covered": sum(r["covered"] for r in lines),
            "gaps": [r for r in lines if not r["covered"]]}


def _payload_sha256(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode(
    )).hexdigest()


def _policy_payload(cert):
    return {key: value for key, value in cert.items() if key != "kind"}


def _kind_count(tiling):
    return (tiling.kind_count if hasattr(tiling, "kind_count") else
            1 if tiling.shared else len(tiling.signs) * tiling.column_period)


def make_coverage_constraints(tiling, k, *, fixed=(), required_lines=()):
    """Bind exact checked policies and physical line indices to one geometry."""
    fixed_rows = [{"kind": cert["kind"], "certificate": _policy_payload(cert),
                   "certificate_sha256": _payload_sha256(_policy_payload(cert))}
                  for cert in fixed]
    record = {"schema": "connectplay-coverage-constraints-v1",
              "geometry_sha256": _payload_sha256({"tiling": asdict(tiling), "k": k}),
              "physical_lines_sha256": _payload_sha256(physical_lines(tiling, k)),
              "fixed": sorted(fixed_rows, key=lambda row: row["kind"]),
              "required_lines": sorted(set(required_lines))}
    verify_coverage_constraints(tiling, k, record)
    return record


def verify_coverage_constraints(tiling, k, record):
    """Reject foreign periods, changed policies and ambiguous line indexing."""
    if not isinstance(record, dict) or set(record) != {
            "schema", "geometry_sha256", "physical_lines_sha256", "fixed", "required_lines"}:
        raise ValueError("invalid coverage constraint fields")
    if (record["schema"] != "connectplay-coverage-constraints-v1"
            or record["geometry_sha256"] != _payload_sha256({"tiling": asdict(tiling), "k": k})
            or record["physical_lines_sha256"] != _payload_sha256(physical_lines(tiling, k))):
        raise ValueError("coverage constraint geometry or physical line binding mismatch")
    required = record["required_lines"]
    if (not isinstance(required, list)
            or any(type(index) is not int or not 0 <= index < 4 * tiling.period[0]
                   * tiling.period[1] for index in required)
            or required != sorted(set(required))):
        raise ValueError("invalid required physical line indices")
    seen, fixed = set(), {}
    if not isinstance(record["fixed"], list):
        raise ValueError("invalid fixed policies")
    for row in record["fixed"]:
        if (not isinstance(row, dict) or set(row) != {
                "kind", "certificate", "certificate_sha256"}
                or type(row["kind"]) is not int or row["kind"] not in range(_kind_count(tiling))
                or row["kind"] in seen or not isinstance(row["certificate"], dict)
                or "kind" in row["certificate"]
                or row["certificate_sha256"] != _payload_sha256(row["certificate"])):
            raise ValueError("invalid fixed policy identity")
        verify_defense(tiling.size, row["certificate"])
        seen.add(row["kind"])
        fixed[row["kind"]] = {**row["certificate"], "kind": row["kind"]}
    if list(fixed) != sorted(fixed):
        raise ValueError("fixed policies are not canonically ordered")
    return fixed


def _check_constraint_incumbent(tiling, k, certificates, constraints, fixed):
    selected = {cert["kind"]: cert for cert in certificates}
    for kind, cert in fixed.items():
        if (kind not in selected or _payload_sha256(_policy_payload(selected[kind]))
                != _payload_sha256(_policy_payload(cert))):
            raise ValueError("incumbent changed or omitted a fixed policy")
    actual = physical_lines(tiling, k, certificates)
    if any(not actual[index]["covered"] for index in constraints["required_lines"]):
        raise ValueError("incumbent misses a required physical line")


def coverage_constraints(tiling, k, constraints=None):
    lines = intersections(tiling, k)
    pool = sorted({p for line in lines for p in line})
    variables = {p: z3.Bool(f"cover_{p[0]}_{p[1]}") for p in pool}
    solver = z3.Solver()
    # Exact intersection variables suffice: protecting a subset also protects
    # its superset, so any safe coverage can be represented by intersections.
    expressions = [z3.Or([variables[p] for p in line]) for line in lines]
    score = z3.Sum([z3.If(e, 1, 0) for e in expressions])
    if constraints is not None:
        fixed = verify_coverage_constraints(tiling, k, constraints)
        for (kind, mask), variable in variables.items():
            if kind in fixed:
                # A fixed policy has exactly its certified subset capability.
                # It is never strengthened, weakened or sent to a new oracle.
                solver.add(variable == any(t & mask == t for t in fixed[kind]["targets"]))
        solver.add([expressions[index] for index in constraints["required_lines"]])
    pairs = [p for p in pool if p[1].bit_count() == 2]
    for a, b in combinations(pairs, 2):
        if a[0] == b[0] and a[1] & b[1]:
            solver.add(z3.Or(z3.Not(variables[a]), z3.Not(variables[b])))
    for triple in (p for p in pool if p[1].bit_count() == 3):
        crossing = [p for p in pairs if p[0] == triple[0]
                    and (p[1] & triple[1]).bit_count() == 1]
        for a, b in combinations(crossing, 2):
            if not a[1] & b[1]:
                solver.add(z3.Or([z3.Not(variables[p]) for p in (triple, a, b)]))
    return solver, variables, lines, score


def preflight_coverage_constraints(tiling, k, constraints, *, max_seconds=10):
    """Check the declared coverage relaxation without invoking a local oracle.

    UNSAT excludes this explicit finite problem. SAT only means that the known
    necessary clauses allow an assignment; it is not a local defense witness.
    """
    started = monotonic()
    solver, _, lines, _ = coverage_constraints(tiling, k, constraints)
    setup = monotonic()
    solver.set(timeout=max(1, int(max_seconds * 1000)))
    verdict = solver.check()
    checked = monotonic()
    result = {"schema": "connectplay-constrained-coverage-v1", "tiling": asdict(tiling), "k": k,
              "constraints": constraints, "constraints_sha256": _payload_sha256(constraints),
              "certificates": None, "coverage": None, "upper_bound": len(lines), "attacks": [],
              "status": ("infeasible" if verdict == z3.unsat else
                         "constraint_relaxation_sat" if verdict == z3.sat else "smt_unknown"),
              "upper_bound_basis": "explicit_constraints_and_replayed_attacks",
              "bound_scope": "declared_geometry_k_and_explicit_constraints", "local_calls": 0}
    verify_partial(result)
    finished = monotonic()
    result.update(setup_seconds=round(setup - started, 3),
                  constraint_check_seconds=round(checked - setup, 3),
                  independent_verification_seconds=round(finished - checked, 3),
                  seconds=round(finished - started, 3))
    return result


def expand_component_targets(size, cert):
    """Expose all protected child targets of an already checked component policy."""
    proof = cert
    envelope = cert.get("defense")
    if isinstance(envelope, dict) and envelope.get("format") == "component-local-defense-v1":
        proof = envelope["proof"]
    if "components" not in proof:
        return cert
    # First check the original envelope's identity, then independently check the
    # stronger ordinary component certificate. The caller retains both witnesses.
    verify_defense(size, cert)
    protected = [sum(1 << component["cells"][index]
                     for index in range(len(component["cells"])) if target >> index & 1)
                 for component in proof["components"]
                 for target in component["certificate"]["targets"]]
    expanded = {"targets": list(LocalGame(size, protected).targets),
                "components": proof["components"], "checked_states": proof["checked_states"],
                "expanded_from_targets": cert["targets"]}
    if "kind" in cert:
        expanded["kind"] = cert["kind"]
    verify_defense(size, expanded)
    return expanded


def search_coverage(tiling: BandTiling, k=7, *, game_factory=LocalGame,
                    max_states=500_000, max_rounds=1000, max_seconds=60,
                    initial=None, minimize_states=None, seed=None,
                    on_local_limit="stop", local_seconds=None, resume=None,
                    reuse_attacks=(), reuse_defenses=(), revisit_unresolved=False,
                    share_attacks=False, candidate_mode="preserve_model",
                    expand_components=False, exclude_setup=False,
                    constraints=None,
                    on_checkpoint=None, on_event=None):
    """Find certified lower bounds while keeping heuristic exclusions out of proofs.

    A skipped local game only constrains the exploration solver. The proof solver
    contains replayed attacks, so exhausting heuristically selected candidates can
    never establish optimality. Local attack witnesses may be transported between
    geometries of the same cell count; resume state must match geometry and k.
    Callbacks receive JSON-serializable snapshots/events for durable journaling.
    """
    if k < 2 or max_states < 0 or max_rounds < 0 or max_seconds <= 0:
        raise ValueError("invalid coverage search limits")
    if minimize_states is not None and minimize_states < 0:
        raise ValueError("invalid minimization budget")
    if on_local_limit not in ("stop", "skip") or (local_seconds is not None and local_seconds <= 0):
        raise ValueError("invalid local-limit policy")
    if seed is not None and (type(seed) is not int or not 0 <= seed < 2**31):
        raise ValueError("seed must be an integer in [0, 2**31)")
    if candidate_mode not in ("preserve_model", "improve"):
        raise ValueError("invalid coverage candidate mode")
    started = monotonic()
    search_started = None
    deadline = started + max_seconds
    fixed = {} if constraints is None else verify_coverage_constraints(tiling, k, constraints)
    solver, variables, lines, score = coverage_constraints(tiling, k, constraints)
    proof_solver = z3.Solver()
    proof_solver.add(solver.assertions())
    if seed is not None:
        solver.set(random_seed=seed)
    rng = random.Random(seed)
    certificates = ([] if constraints is None else None) if initial is None else initial
    initial_report = {"schema": ("connectplay-partial-defense-v1" if constraints is None else
                                 "connectplay-constrained-coverage-v1"), "tiling": asdict(tiling),
                      "k": k, "certificates": certificates,
                      "coverage": (None if certificates is None else
                                   line_report(tiling, k, certificates))}
    if constraints is not None:
        initial_report["constraints"] = constraints
        initial_report["constraints_sha256"] = _payload_sha256(constraints)
    verify_partial(initial_report)
    if resume is not None:
        verify_partial(resume)
        if resume["k"] != k or decode_tiling(resume["tiling"]) != tiling:
            raise ValueError("resume geometry or k mismatch")
        if _payload_sha256(resume.get("constraints")) != _payload_sha256(constraints):
            raise ValueError("resume coverage constraints mismatch")
        if (resume["coverage"] is not None and (initial_report["coverage"] is None
                or resume["coverage"]["covered"] > initial_report["coverage"]["covered"])):
            initial_report = {**initial_report, "certificates": resume["certificates"],
                              "coverage": resume["coverage"]}
            certificates = resume["certificates"]
    best = -1 if initial_report["coverage"] is None else initial_report["coverage"]["covered"]
    upper = len(lines) if resume is None else resume.get("upper_bound", len(lines))
    attacks = []
    attack_pool, defense_pool = {}, {}
    expanded_cache = {}
    applied, skipped = set(), set()
    unresolved = [] if resume is None else list(resume.get("unresolved", []))
    calls = rounds = states = 0
    minimize_calls = minimize_limits = 0
    oracle_seconds = certificate_seconds = generated_replay_seconds = 0.0
    limits = {"max_states": max_states, "max_rounds": max_rounds,
              "max_seconds": max_seconds, "minimize_states": minimize_states,
              "local_seconds": local_seconds, "seed": seed, "on_local_limit": on_local_limit,
              "revisit_unresolved": revisit_unresolved, "share_attacks": share_attacks,
              "candidate_mode": candidate_mode, "expand_components": expand_components}
    limits["exclude_setup"] = exclude_setup
    status = "round_limit"

    def emit(event, **data):
        if on_event is not None:
            on_event({"event": event, "round": rounds, **data})

    def snapshot():
        now = monotonic()
        return {**initial_report, "certificates": certificates,
                "coverage": (None if certificates is None else
                             line_report(tiling, k, certificates)), "upper_bound": upper,
                "status": status, "attacks": attacks, "rounds": rounds, "local_calls": calls,
                "local_states": states, "seconds": round(now - started, 3),
                "setup_seconds": round((now if search_started is None else search_started)
                                       - started, 3),
                "search_seconds": 0 if search_started is None else round(now - search_started, 3),
                "oracle_solve_seconds": round(oracle_seconds, 3),
                "certificate_generation_seconds": round(certificate_seconds, 3),
                "generated_certificate_replay_seconds": round(generated_replay_seconds, 3),
                "minimize_calls": minimize_calls, "minimize_limits": minimize_limits,
                "limits": limits, "attack_pool": list(attack_pool.values()),
                "defense_pool": list(defense_pool.values()), "unresolved": unresolved,
                "heuristic_skips": len(skipped),
                "upper_bound_basis": ("replayed_attacks_only" if constraints is None else
                                      "explicit_constraints_and_replayed_attacks"),
                "bound_scope": ("declared_geometry_and_k" if constraints is None else
                                "declared_geometry_k_and_explicit_constraints")}

    def checkpoint():
        if on_checkpoint is not None:
            on_checkpoint(snapshot())

    def generate_witness(game, safe):
        nonlocal certificate_seconds, generated_replay_seconds
        mark = monotonic()
        try:
            rows = game.certificate(safe)
        finally:
            certificate_seconds += monotonic() - mark
        normalized = list(game.targets)
        mark = monotonic()
        try:
            count = verify_local_certificate(tiling.size, normalized, rows, safe)
        finally:
            generated_replay_seconds += monotonic() - mark
        return rows, normalized, count

    def register_attack(witness, discovered_kind=None, *, checked=False):
        targets = tuple(sorted(witness["targets"]))
        is_new = targets not in attack_pool
        if is_new:
            count = (witness["checked_states"] if checked else
                     verify_local_certificate(tiling.size, list(targets), witness["attack"], False))
            if count != witness["checked_states"]:
                raise ValueError("reused attack replay count mismatch")
            attack_pool[targets] = {"targets": list(targets), "attack": witness["attack"],
                                    "checked_states": count}
        core = attack_pool[targets]
        # A local game depends on mask labels, not the physical placement of its
        # cells. Replay once, then instantiate every compatible block kind.
        for kind in sorted({kind for kind, _ in variables}):
            if not share_attacks and discovered_kind is not None and kind != discovered_kind:
                continue
            key = kind, targets
            if key in applied or not all((kind, t) in variables for t in targets):
                continue
            applied.add(key)
            attack = {"kind": kind, **core}
            attacks.append(attack)
            clause = z3.Or([z3.Not(variables[kind, t]) for t in targets])
            solver.add(clause)
            proof_solver.add(clause)
        if is_new:
            emit("attack", witness=core)

    def register_defense(cert, *, checked=False):
        key = tuple(sorted(cert["targets"]))
        if key not in defense_pool:
            if not checked:
                verify_defense(tiling.size, cert)
            defense_pool[key] = cert
            emit("defense", certificate=cert)

    def expanded_defense(cert):
        if not expand_components:
            return cert
        key = tuple(sorted(cert["targets"]))
        if key not in expanded_cache:
            expanded_cache[key] = expand_component_targets(tiling.size, cert)
            register_defense(expanded_cache[key], checked=True)
        return expanded_cache[key]

    def defer(record):
        key = record["kind"], tuple(record["targets"])
        if key not in skipped:
            if not key[1] or any((key[0], target) not in variables for target in key[1]):
                raise ValueError("deferred target not in this coverage problem")
            # This is only a search heuristic, never a claim of unsafety.
            solver.add(z3.Or([z3.Not(variables[key[0], t]) for t in key[1]]))
            skipped.add(key)

    for cert in certificates or []:
        register_defense(cert, checked=True)
    for cert in fixed.values():
        register_defense(cert, checked=True)
    if resume is not None:
        for cert in resume.get("defense_pool", []):
            register_defense(cert, checked=True)
        for witness in [*resume.get("attack_pool", []), *resume.get("attacks", [])]:
            register_attack(witness)
    for witness in reuse_attacks:
        register_attack(witness)
    for cert in reuse_defenses:
        register_defense(cert)
    if on_local_limit == "skip" and not revisit_unresolved:
        for record in unresolved:
            defer(record)
    search_started = monotonic()
    if exclude_setup:
        deadline = search_started + max_seconds
    checkpoint()
    try:
        for _ in range(max_rounds):
            if best == upper:
                status = "optimal"
                break
            if monotonic() >= deadline:
                raise TemplateLimit("coverage deadline")
            rounds += 1
            # Prioritize a better certified incumbent over narrowing an upper bound.
            threshold = best + 1
            solver.set(timeout=max(1, int((deadline - monotonic()) * 1000)))
            verdict = solver.check(score >= threshold)
            if verdict == z3.unsat:
                proof_solver.set(timeout=max(1, int((deadline - monotonic()) * 1000)))
                proven = proof_solver.check(score >= threshold)
                if proven == z3.unsat:
                    if certificates is None:
                        status = "infeasible"
                    else:
                        upper = threshold - 1
                        status = "optimal"
                else:
                    status = "exploration_exhausted" if proven == z3.sat else "smt_unknown"
                break
            if verdict != z3.sat:
                status = "smt_unknown"
                break
            model = solver.model()
            chosen = {p for p, v in variables.items() if z3.is_true(model.eval(v))}
            # Weakening a candidate need only preserve a strict improvement.
            # The legacy mode preserves all coverage the SAT model happened to
            # choose; this may ask the oracle for an unnecessarily hard policy.
            covered = [line for line in lines if any(p in chosen for p in line)]
            required_coverage = len(covered) if candidate_mode == "preserve_model" else threshold
            order = sorted(chosen, key=lambda p: (p[1].bit_count(), p))
            if seed is not None:
                rng.shuffle(order)
                order.sort(key=lambda p: p[1].bit_count())
            for p in order:
                if p[0] in fixed:
                    continue
                rest = chosen - {p}
                sufficient = (all(any(q in rest for q in line) for line in covered)
                              if candidate_mode == "preserve_model" else
                              sum(any(q in rest for q in line) for line in covered)
                              >= required_coverage)
                if (sufficient and (constraints is None or all(
                        any(q in rest for q in lines[index])
                        for index in constraints["required_lines"]))):
                    chosen = rest
            proposed = list(fixed.values())
            kinds = sorted({kind for kind, _ in chosen} - set(fixed))
            if seed is not None:
                rng.shuffle(kinds)
            for kind in kinds:
                targets = tuple(t for typ, t in sorted(chosen) if typ == kind)
                known = next((cert for cert in defense_pool.values()
                              if all(any(s & t == s for s in cert["targets"]) for t in targets)),
                             None)
                if known is not None:
                    # Keep the original, checked targets, which may cover more
                    # lines than the SAT obligations that requested this policy.
                    proposed.append({**expanded_defense(known), "kind": kind})
                    continue
                local_deadline = (deadline if local_seconds is None else
                                  min(deadline, monotonic() + local_seconds))
                game = game_factory(tiling.size, targets, max_states, deadline=local_deadline)
                stage, safe, proved_attack = "solve", None, False
                try:
                    calls += 1
                    solve_started = monotonic()
                    try:
                        safe = game.safe()
                    finally:
                        states += game.visited
                        oracle_seconds += monotonic() - solve_started
                    stage = "certificate"
                    rows, normalized, count = generate_witness(game, safe)
                    if safe:
                        cert = {"kind": kind, "targets": normalized, "defense": rows,
                                "checked_states": count}
                        register_defense(cert, checked=True)
                        proposed.append({**expanded_defense(cert), "kind": kind})
                        continue
                    # Persist a valid attack before optional minimization. A
                    # later budget expiry must not discard established facts.
                    register_attack({"targets": normalized, "attack": rows,
                                     "checked_states": count}, kind, checked=True)
                    proved_attack = True
                    stage = "minimize"
                    core = list(game.targets)
                    removal_order = core.copy()
                    if seed is not None:
                        rng.shuffle(removal_order)
                    for target in removal_order:
                        smaller = [t for t in core if t != target]
                        budget = max_states if minimize_states is None else min(
                            max_states, minimize_states)
                        small = game_factory(tiling.size, smaller, budget, deadline=local_deadline)
                        calls += 1
                        minimize_calls += 1
                        solve_started = monotonic()
                        try:
                            small_safe = small.safe()
                        except TemplateLimit:
                            raise
                        except SearchLimit:
                            minimize_limits += 1
                            continue
                        finally:
                            states += small.visited
                            oracle_seconds += monotonic() - solve_started
                        if not small_safe:
                            rows, normalized, count = generate_witness(small, False)
                            register_attack({"targets": normalized, "attack": rows,
                                             "checked_states": count}, kind, checked=True)
                            core = list(small.targets)
                except SearchLimit as error:
                    if not proved_attack:
                        record = {"kind": kind, "targets": list(game.targets),
                                  "requested": list(targets),
                                  "selection": [list(p) for p in sorted(chosen)],
                                  "round": rounds, "stage": stage, "oracle_verdict": safe,
                                  "reason": str(error), "limits": dict(limits),
                                  "skip_scope": "local_target_supersets",
                                  "proof_status": "unresolved"}
                        record["candidate_sha256"] = hashlib.sha256(json.dumps(
                            record["selection"], separators=(",", ":")).encode()).hexdigest()
                        unresolved.append(record)
                        emit("unresolved", record=record)
                        if on_local_limit == "skip":
                            defer(record)
                    checkpoint()
                    if monotonic() >= deadline:
                        raise TemplateLimit("coverage deadline") from error
                    if not proved_attack and on_local_limit == "stop":
                        status = "local_limit"
                        break
                    break
                break
            else:
                report = line_report(tiling, k, proposed)
                if report["covered"] < threshold:
                    raise AssertionError("certified coverage differs from SAT selection")
                if constraints is not None:
                    _check_constraint_incumbent(tiling, k, proposed, constraints, fixed)
                best, certificates = report["covered"], proposed
                emit("incumbent", certificates=certificates, coverage=report)
            checkpoint()
            if status == "local_limit":
                break
        if best == upper:
            status = "optimal"
    except SearchLimit as error:
        status = "time_limit" if isinstance(error, TemplateLimit) else "local_limit"
    checkpoint()
    return snapshot()


def verify_partial(result):
    """Replay each strategy and enumerate geometric lines; never trusts a score."""
    constrained = result.get("schema") == "connectplay-constrained-coverage-v1"
    if result.get("schema") not in ("connectplay-partial-defense-v1",
                                    "connectplay-constrained-coverage-v1"):
        raise ValueError("invalid partial defense schema")
    tiling = decode_tiling(result["tiling"])
    if result["k"] < 2:
        raise ValueError("invalid k")
    constraints = result.get("constraints")
    if constrained != (constraints is not None):
        raise ValueError("coverage constraint schema mismatch")
    if constrained and result.get("constraints_sha256") != _payload_sha256(constraints):
        raise ValueError("coverage constraint digest mismatch")
    fixed = {} if constraints is None else verify_coverage_constraints(
        tiling, result["k"], constraints)
    kinds = _kind_count(tiling)
    absent = result["certificates"] is None
    if absent and (not constrained or result["coverage"] is not None):
        raise ValueError("missing incumbent must have null certificates and coverage")
    seen = set()
    replayed = set()

    def check_defense(cert):
        # Identical policies commonly occur in many periodic kinds and again in
        # the reusable pool. Equality of the complete payload permits one replay.
        payload = {key: value for key, value in cert.items() if key != "kind"}
        identity = (True, json.dumps(payload, sort_keys=True, separators=(",", ":")))
        if identity not in replayed:
            verify_defense(tiling.size, cert)
            replayed.add(identity)

    def check_attack(attack):
        payload = {key: attack[key] for key in ("targets", "attack", "checked_states")}
        identity = (False, json.dumps(payload, sort_keys=True, separators=(",", ":")))
        if identity not in replayed:
            count = verify_local_certificate(
                tiling.size, attack["targets"], attack["attack"], False)
            if count != attack["checked_states"]:
                raise ValueError("attack replay count mismatch")
            replayed.add(identity)

    for cert in result["certificates"] or []:
        kind = cert["kind"]
        if kind in seen or kind not in range(kinds):
            raise ValueError("invalid or duplicate block kind")
        seen.add(kind)
        check_defense(cert)
    for cert in result.get("defense_pool", []):
        check_defense(cert)
    for attack in result.get("attack_pool", []):
        check_attack(attack)
    actual = line_report(tiling, result["k"], result["certificates"] or [])
    if not absent and actual != result["coverage"]:
        raise ValueError("partial coverage or gap coordinates mismatch")
    if constrained and not absent:
        _check_constraint_incumbent(tiling, result["k"], result["certificates"], constraints, fixed)
    if absent and result.get("status") in ("optimal", "library_optimal"):
        raise ValueError("optimality requires a feasible incumbent")
    expected_basis = ("explicit_constraints_and_replayed_attacks" if constrained else
                      "replayed_attacks_only")
    if "upper_bound_basis" in result and result["upper_bound_basis"] != expected_basis:
        raise ValueError("coverage upper bound scope mismatch")
    expected_scope = ("declared_geometry_k_and_explicit_constraints" if constrained else
                      "declared_geometry_and_k")
    if "bound_scope" in result and result["bound_scope"] != expected_scope:
        raise ValueError("coverage bound scope mismatch")
    if result.get("status") == "optimal" and "upper_bound" not in result:
        raise ValueError("optimality needs an upper bound")
    if "upper_bound" in result:
        solver, variables, _, score = coverage_constraints(tiling, result["k"], constraints)
        solver.set(timeout=30_000)
        for attack in result["attacks"]:
            check_attack(attack)
            if any((attack["kind"], target) not in variables for target in attack["targets"]):
                raise ValueError("attack targets are absent from this geometry")
            solver.add(z3.Or([z3.Not(variables[attack["kind"], t])
                              for t in attack["targets"]]))
        upper = result["upper_bound"]
        if not actual["covered"] <= upper <= actual["total"]:
            raise ValueError("invalid coverage bounds")
        if solver.check(score > upper) != z3.unsat:
            raise ValueError("unverified upper bound")
        if result["status"] == "optimal" and upper != actual["covered"]:
            raise ValueError("false optimality claim")
    if result.get("status") == "infeasible":
        if not constrained or not absent or "upper_bound" not in result:
            raise ValueError("invalid constrained infeasibility claim")
        if solver.check() != z3.unsat:
            raise ValueError("unverified constrained infeasibility")
    if constrained and ("library" in result
                        or str(result.get("status", "")).startswith("library_")):
        _verify_constrained_library(result, tiling, constraints, fixed, check_defense)
    if result.get("unresolved"):
        _, variables, lines, _ = coverage_constraints(tiling, result["k"], constraints)
        for record in result["unresolved"]:
            selection = record["selection"]
            selected = {tuple(p) for p in selection}
            if (selection != [list(p) for p in sorted(selected)]
                    or any(p not in variables for p in selected)
                    or record["requested"] != sorted(t for kind, t in selected
                                                      if kind == record["kind"])):
                raise ValueError("unresolved candidate selection mismatch")
            normalized = list(LocalGame(tiling.size, record["requested"]).targets)
            if (record["targets"] != normalized or not normalized
                    or record.get("proof_status") != "unresolved"
                    or record.get("skip_scope") != "local_target_supersets"):
                raise ValueError("invalid unresolved local question")
            serialized = json.dumps(selection, separators=(",", ":")).encode()
            digest = hashlib.sha256(serialized).hexdigest()
            if record.get("candidate_sha256") != digest:
                raise ValueError("unresolved candidate hash mismatch")
            if constrained and (record["kind"] in fixed or any(
                    ((kind, mask) in selected) != any(t & mask == t for t in cert["targets"])
                    for kind, cert in fixed.items() for typ, mask in variables if typ == kind)
                    or any(not any(p in selected for p in lines[index])
                           for index in constraints["required_lines"])):
                raise ValueError("unresolved selection violates declared constraints")


def diagnose_gaps(result, *, game_factory=LocalGame, max_states=500_000, max_seconds=30):
    """Try each single-block repair while retaining that block's current targets."""
    verify_partial(result)
    tiling = decode_tiling(result["tiling"])
    selected = {c["kind"]: c["targets"] for c in result["certificates"]}
    options = sorted({(p["kind"], p["mask"]) for gap in result["coverage"]["gaps"]
                      for p in gap["parts"]})
    deadline = monotonic() + max_seconds
    repairs = []
    for kind, mask in options:
        targets = sorted(set([*selected.get(kind, []), mask]))
        row = {"kind": kind, "added_target": mask, "targets": targets}
        try:
            game = game_factory(tiling.size, targets, max_states, deadline=deadline)
            safe = game.safe()
            rows = game.certificate(safe)
            count = verify_local_certificate(tiling.size, targets, rows, safe)
            row.update(status="repairable" if safe else "conflict", choices=rows,
                       checked_states=count)
        except SearchLimit:
            row["status"] = "unknown"
        repairs.append(row)
    return repairs


def verify_repairs(result):
    tiling = decode_tiling(result["tiling"])
    selected = {c["kind"]: c["targets"] for c in result["certificates"]}
    expected = {(p["kind"], p["mask"]) for gap in result["coverage"]["gaps"]
                for p in gap["parts"]}
    seen = set()
    for repair in result["repairs"]:
        key = repair["kind"], repair["added_target"]
        if key not in expected or key in seen:
            raise ValueError("invalid repair obligation")
        seen.add(key)
        if repair["targets"] != sorted(set([*selected.get(key[0], []), key[1]])):
            raise ValueError("repair silently changed existing targets")
        if repair["status"] not in ("conflict", "repairable", "unknown"):
            raise ValueError("invalid repair status")
        if repair["status"] != "unknown":
            count = verify_local_certificate(tiling.size, repair["targets"], repair["choices"],
                                             repair["status"] == "repairable")
            if count != repair["checked_states"]:
                raise ValueError("repair certificate count mismatch")
    if seen != expected:
        raise ValueError("missing repair obligation")


def _library_problem(tiling, k, entries, constraints, fixed):
    choices = {kind: z3.Int(f"strategy_{kind}") for kind in range(_kind_count(tiling))
               if kind not in fixed}
    solver = z3.Solver()
    for choice in choices.values():
        solver.add(choice >= 0, choice < len(entries))
    expressions = []
    for line in intersections(tiling, k):
        fixed_cover = any(kind in fixed and any(t & mask == t for t in fixed[kind]["targets"])
                          for kind, mask in line)
        alternatives = {(kind, index) for kind, mask in line if kind not in fixed
                        for index, cert in enumerate(entries)
                        if any(t & mask == t for t in cert["targets"])}
        expressions.append(z3.Or([z3.BoolVal(fixed_cover), *[
            choices[kind] == index for kind, index in sorted(alternatives)]]))
    if constraints is not None:
        solver.add([expressions[index] for index in constraints["required_lines"]])
    score = z3.Sum([z3.If(e, 1, 0) for e in expressions])
    return solver, choices, score


def _verify_constrained_library(result, tiling, constraints, fixed, check_defense):
    entries = result.get("library")
    if (not isinstance(entries, list) or not entries or result.get("library_size") != len(entries)
            or result.get("library_sha256") != _payload_sha256(entries)
            or result.get("library_bound_scope")
            != "fixed_policies_geometry_required_lines_and_library"):
        raise ValueError("invalid constrained library binding")
    identities = set()
    for cert in entries:
        check_defense(cert)
        identities.add(_payload_sha256(_policy_payload(cert)))
    for cert in result["certificates"] or []:
        if (cert["kind"] not in fixed
                and _payload_sha256(_policy_payload(cert)) not in identities):
            raise ValueError("incumbent strategy is outside the declared library")
    solver, _, score = _library_problem(tiling, result["k"], entries, constraints, fixed)
    solver.set(timeout=30_000)
    if result["status"] == "library_optimal":
        if solver.check(score > result["coverage"]["covered"]) != z3.unsat:
            raise ValueError("unverified constrained library optimum")
    elif result["status"] == "library_infeasible" and (
            result["certificates"] is not None or solver.check() != z3.unsat):
        raise ValueError("unverified constrained library infeasibility")


def compose_library(tiling, k, library, *, max_seconds=30, constraints=None, initial=None):
    """Optimize assignment of a finite library of already certified local strategies.

    Library optimality is deliberately separate from optimality over all local games.
    Every library strategy may be transported between kinds of the same cell count.
    """
    started = monotonic()
    unique = {}
    for cert in library:
        verify_defense(tiling.size, cert)
        unique.setdefault(tuple(sorted(cert["targets"])), cert)
    entries = [unique[key] for key in sorted(unique)]
    if not entries:
        raise ValueError("empty strategy library")
    kinds = _kind_count(tiling)
    fixed = {} if constraints is None else verify_coverage_constraints(tiling, k, constraints)
    solver, choices, score = _library_problem(tiling, k, entries, constraints, fixed)
    certificates, best = None, -1
    if initial is not None:
        probe = {"schema": ("connectplay-partial-defense-v1" if constraints is None else
                            "connectplay-constrained-coverage-v1"), "tiling": asdict(tiling),
                 "k": k, "certificates": initial, "coverage": line_report(tiling, k, initial)}
        if constraints is not None:
            probe["constraints"] = constraints
            probe["constraints_sha256"] = _payload_sha256(constraints)
        verify_partial(probe)
        identities = {_payload_sha256(_policy_payload(cert)) for cert in entries}
        if any(cert["kind"] not in fixed
               and _payload_sha256(_policy_payload(cert)) not in identities
               for cert in initial):
            raise ValueError("initial strategy is outside the declared library")
        certificates, best = initial, probe["coverage"]["covered"]
    # Only an assignment satisfying every declaration is a feasible incumbent.
    for cert in entries:
        candidate = [fixed.get(kind, {**cert, "kind": kind})
                     for kind in range(kinds)]
        if constraints is not None:
            lines = physical_lines(tiling, k, candidate)
            if any(not lines[index]["covered"] for index in constraints["required_lines"]):
                continue
        count = line_report(tiling, k, candidate)["covered"]
        if count > best:
            certificates, best = candidate, count
    search_started = monotonic()
    deadline = search_started + max_seconds
    status = "library_unknown"
    while monotonic() < deadline:
        solver.set(timeout=max(1, int((deadline - monotonic()) * 1000)))
        verdict = solver.check(score > best)
        if verdict == z3.unsat:
            status = "library_infeasible" if certificates is None else "library_optimal"
            break
        if verdict != z3.sat:
            break
        model = solver.model()
        certificates = [fixed[kind] if kind in fixed else {
            **entries[model.eval(choices[kind]).as_long()], "kind": kind} for kind in range(kinds)]
        best = line_report(tiling, k, certificates)["covered"]
    result = {"schema": ("connectplay-partial-defense-v1" if constraints is None else
                         "connectplay-constrained-coverage-v1"), "tiling": asdict(tiling), "k": k,
              "certificates": certificates, "coverage": (None if certificates is None else
                                                         line_report(tiling, k, certificates)),
              "status": status, "library_size": len(entries),
              "setup_seconds": round(search_started - started, 3),
              "search_seconds": round(monotonic() - search_started, 3)}
    if constraints is not None:
        result.update(constraints=constraints, constraints_sha256=_payload_sha256(constraints),
                      library=entries,
                      library_sha256=_payload_sha256(entries),
                      library_bound_scope="fixed_policies_geometry_required_lines_and_library")
    return result
