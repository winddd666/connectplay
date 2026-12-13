"""Geometric embeddings and finite boundary experiments for certified G7 cores.

The 24-cell core retains its original cell labels inside a component witness.
New targets and coverage are always computed from physical seven-cell lines.
"""

import gzip
import hashlib
import json
import random
from dataclasses import asdict
from itertools import product
from time import monotonic

import z3

from connectplay.block_coverage import coverage_constraints, line_report, verify_partial
from connectplay.block_grouped import (
    GroupedTiling,
    audit_geometry,
    verify_defense,
    verify_local_certificate,
)
from connectplay.block_search import BandTiling, LocalGame, SearchLimit
from connectplay.game import DIRECTIONS

CORE_PROFILE = (0, 1, 2, 0, -1, -2)
EXTENSIONS = {
    28: (4, (*CORE_PROFILE, 0)),
    30: (5, CORE_PROFILE),
    32: (4, (*CORE_PROFILE, -1, 0)),
}


def tiling_data(tiling):
    return json.loads(json.dumps(asdict(tiling)))


def read_record(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if raw.startswith(b"\x1f\x8b") else raw)


def write_new_record(path, record):
    """Create a durable artifact without replacing or deleting an earlier one."""
    raw = json.dumps(record, separators=(",", ":")).encode()
    if path.suffix == ".gz":
        raw = gzip.compress(raw, mtime=0)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
    return hashlib.sha256(raw).hexdigest()


def physical_lines(tiling, k):
    """Enumerate every rectangular-period representative, including full parts."""
    px, py = tiling.period
    result = []
    for x, y, (dx, dy) in product(range(px), range(py), DIRECTIONS):
        parts = {}
        for step in range(k):
            point = x + step * dx, y + step * dy
            tile, kind, cell = tiling.locate(point)
            part = parts.setdefault((tile, kind), {"mask": 0, "points": []})
            part["mask"] |= 1 << cell
            part["points"].append(list(point))
        result.append({
            "id": len(result), "start": [x, y], "direction": [dx, dy],
            "parts": [{"tile": list(tile), "kind": kind, **part}
                      for (tile, kind), part in sorted(parts.items())],
        })
    return result


def covered_ids(lines, certificates):
    selected = {cert["kind"]: cert["targets"] for cert in certificates}
    return {line["id"] for line in lines if any(
        target & part["mask"] == target
        for part in line["parts"] for target in selected.get(part["kind"], ()))}


def audit_band(tiling):
    """Check tile injectivity, coordinate inversion, period and connectivity."""
    if not isinstance(tiling, BandTiling):
        raise ValueError("boundary extension must use an explicit BandTiling")
    px, py = tiling.period
    points = {}
    for column in range(-2, 3):
        for band in range(-2, 3):
            for index in range(tiling.size):
                point = tiling.unlocate((column, band), index)
                tile, kind, actual = tiling.locate(point)
                expected_kind = (0 if tiling.shared else
                                 band % len(tiling.signs) * tiling.column_period
                                 + column % tiling.column_period)
                if (point in points or tile != (column, band) or actual != index
                        or kind != expected_kind):
                    raise ValueError("extension tiles overlap or labels disagree")
                points[point] = tile, kind, index
    for x in range(-px, 2 * px):
        for y in range(-py, 2 * py):
            tile, kind, index = tiling.locate((x, y))
            if tiling.unlocate(tile, index) != (x, y):
                raise ValueError("extension does not cover an integer point")
            for dx, dy, dc, db in ((px, 0, tiling.column_period, 0),
                                   (0, py, 0, len(tiling.signs))):
                shifted, skind, sindex = tiling.locate((x + dx, y + dy))
                if (shifted != (tile[0] + dc, tile[1] + db)
                        or (skind, sindex) != (kind, index)):
                    raise ValueError("extension has an invalid period")
    cells = {tiling.unlocate((0, 0), index) for index in range(tiling.size)}
    reached = {min(cells)}
    pending = list(reached)
    while pending:
        x, y = pending.pop()
        for neighbor in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if neighbor in cells - reached:
                reached.add(neighbor)
                pending.append(neighbor)
    if reached != cells:
        raise ValueError("extension shape is not edge connected")
    return {"checked_tile_cells": len(points), "period": list(tiling.period),
            "edge_connected": True, "integer_grid_partition": True}


def make_embedding(source, area):
    """Map the actual source coordinates; its second 12-cell half is reversed."""
    if not isinstance(source, GroupedTiling) or source.size != 24:
        raise ValueError("expected a 24-cell grouped source")
    if area not in EXTENSIONS:
        raise ValueError("unsupported finite extension area")
    source_audit = audit_geometry(source)
    width, profile = EXTENSIONS[area]
    tiling = BandTiling(width, profile, signs=(1,), phases=(0,), column_period=2)
    source_points = [source.unlocate((0, 0, 0), index) for index in range(24)]
    anchor = source_points[0]
    relative = [(x - anchor[0], y - anchor[1]) for x, y in source_points]
    expected = {(CORE_PROFILE[row] + column, row)
                for row in range(6) for column in range(4)}
    if set(relative) != expected:
        raise ValueError("source core does not have the declared six-row shape")
    mapping = []
    for point in relative:
        tile, kind, index = tiling.locate(point)
        if tile != (0, 0) or kind != 0:
            raise ValueError("a source cell escapes the proposed extension")
        mapping.append(index)
    # This check catches the easy-to-miss row reversal independently of locate.
    expected_mapping = [row * width + (column if row < 3 else 3 - column)
                        for row in range(6) for column in range(4)]
    if mapping != expected_mapping or len(set(mapping)) != 24:
        raise ValueError("source half-block orientation does not match its proof labels")
    for kind in range(tiling.column_period):
        offset = tiling.unlocate((kind, 0), mapping[0])
        for index, (x, y) in enumerate(relative):
            point = tiling.unlocate((kind, 0), mapping[index])
            if point != (x + offset[0], y + offset[1]):
                raise ValueError("the mapped core does not repeat in every strategy kind")
    boundary = sorted(set(range(area)) - set(mapping))
    record = {
        "schema": "connectplay-boundary-embedding-v1", "area": area,
        "source_tiling": tiling_data(source), "tiling": tiling_data(tiling),
        "source_anchor": list(anchor), "source_core_points": [list(p) for p in source_points],
        "relative_core_points": [list(p) for p in relative], "core_cells": mapping,
        "boundary_cells": boundary, "second_half_rows_reversed": True,
        "source_geometry": source_audit, "extension_geometry": audit_band(tiling),
    }
    return tiling, json.loads(json.dumps(record))


def verify_embedding(record):
    tiling, actual = make_embedding(GroupedTiling.from_dict(record["source_tiling"]),
                                    record["area"])
    if actual != record:
        raise ValueError("boundary embedding or orientation record was altered")
    return tiling


def map_target(target, mapping):
    if type(target) is not int or target <= 0 or target >> len(mapping):
        raise ValueError("invalid target for embedded core")
    return sum(1 << mapping[index] for index in range(len(mapping)) if target >> index & 1)


def perfect_matchings(cells):
    cells = tuple(sorted(cells))
    if len(cells) % 2 or len(set(cells)) != len(cells):
        raise ValueError("pairing requires distinct even cells")
    if not cells:
        yield ()
        return
    first = cells[0]
    for position in range(1, len(cells)):
        second = cells[position]
        rest = cells[1:position] + cells[position + 1:]
        for suffix in perfect_matchings(rest):
            yield ((first, second), *suffix)


def pairing_certificate(pairs, kind=0):
    return {"kind": kind, "targets": sorted(sum(1 << cell for cell in pair) for pair in pairs),
            "components": [{"cells": list(pair), "certificate": {
                "targets": [3], "defense": [[1, 0, 1], [2, 0, 0]], "checked_states": 3,
            }} for pair in pairs], "checked_states": 3 * len(pairs)}


def embedded_certificate(core, mapping, pairs, kind):
    child = core
    if "components" in core:
        child = {"targets": core["targets"], "checked_states": core["checked_states"],
                 "defense": {"format": "component-local-defense-v1", "size": len(mapping),
                             "targets": core["targets"], "defender": True, "proof": core}}
    boundary = pairing_certificate(pairs, kind)
    return {"kind": kind,
            "targets": sorted([map_target(target, mapping) for target in core["targets"]]
                              + boundary["targets"]),
            "components": [{"cells": mapping, "certificate": child}, *boundary["components"]],
            "checked_states": core["checked_states"] + boundary["checked_states"]}


def partial_record(tiling, k, certificates):
    result = {"schema": "connectplay-partial-defense-v1", "tiling": tiling_data(tiling), "k": k,
              "certificates": certificates, "coverage": line_report(tiling, k, certificates)}
    verify_partial(result)
    return result


def restrict_protected_policy(size, targets, certificate):
    """Reuse a checked strategy only when its targets protect every requested mask."""
    if not all(any(protected & target == protected for protected in certificate["targets"])
               for target in targets):
        return None
    if "components" in certificate:
        components = certificate["components"]
    else:
        components = [{"cells": list(range(size)), "certificate": certificate}]
    restricted = {"targets": targets, "components": components,
                  "checked_states": certificate["checked_states"]}
    verify_defense(size, restricted)
    return restricted


def optimize_boundary_pairs(tiling, k, core, mapping, boundary):
    """Exhaust all boundary matchings and their two-kind assignments exactly."""
    if tiling.column_period != 2 or len(tiling.signs) != 1 or tiling.shared:
        raise ValueError("this finite boundary control requires exactly two strategy kinds")
    started = monotonic()
    lines = physical_lines(tiling, k)
    pairs = list(perfect_matchings(boundary))
    core_targets = [map_target(target, mapping) for target in core["targets"]]
    policies = [{"targets": sorted(core_targets + [sum(1 << i for i in pair)
                                                    for pair in pairing])}
                for pairing in pairs]
    masks = [[sum(1 << i for i in covered_ids(lines, [{**policy, "kind": kind}]))
              for policy in policies] for kind in range(2)]
    score, choices = -1, None
    for first, second in product(range(len(pairs)), repeat=2):
        candidate = (masks[0][first] | masks[1][second]).bit_count()
        if candidate > score:
            score, choices = candidate, [first, second]
    certificates = [embedded_certificate(core, mapping, pairs[choices[kind]], kind)
                    for kind in range(2)]
    result = partial_record(tiling, k, certificates)
    if result["coverage"]["covered"] != score:
        raise ValueError("boundary matching score failed physical-line verification")
    return result, {
        "method": "all_perfect_matchings_of_boundary_cells",
        "matchings_per_kind": len(pairs), "assignments_checked": len(pairs) ** 2,
        "chosen_pairings": [[list(pair) for pair in pairs[index]] for index in choices],
        "covered": score, "seconds": round(monotonic() - started, 6),
        "scope": "fixed certified core in both kinds; boundary cells answer within fixed pairs",
    }


def pure_pairing_initial(tiling, k, seed=20260905, random_count=24):
    """Choose an explicitly finite heuristic pool, without claiming pairing optimality."""
    lines = physical_lines(tiling, k)
    points = [tiling.unlocate((0, 0), index) for index in range(tiling.size)]
    orders = [list(range(tiling.size)), sorted(range(tiling.size), key=lambda i: points[i])]
    for reverse in (False, True):
        remaining = set(range(tiling.size))
        order = []
        while remaining:
            first = max(remaining) if reverse else min(remaining)
            remaining.remove(first)
            second = min(remaining, key=lambda j: (
                abs(points[first][0] - points[j][0]) + abs(points[first][1] - points[j][1]), j))
            remaining.remove(second)
            order.extend([first, second])
        orders.append(order)
    rng = random.Random(seed)
    for _ in range(random_count):
        order = list(range(tiling.size))
        rng.shuffle(order)
        orders.append(order)
    pairs = sorted({tuple(sorted(tuple(sorted(order[i:i + 2]))
                                for i in range(0, tiling.size, 2))) for order in orders})
    policies = [pairing_certificate(pairing) for pairing in pairs]
    masks = [[sum(1 << i for i in covered_ids(lines, [{**policy, "kind": kind}]))
              for policy in policies] for kind in range(2)]
    choices = max(product(range(len(pairs)), repeat=2),
                  key=lambda choice: (masks[0][choice[0]] | masks[1][choice[1]]).bit_count())
    result = partial_record(tiling, k, [{**policies[index], "kind": kind}
                                       for kind, index in enumerate(choices)])
    return result, {"method": "finite_coordinate_nearest_and_random_pairings", "seed": seed,
                    "random_pairings": random_count, "pairings_per_kind": len(pairs),
                    "assignments_checked": len(pairs) ** 2, "global_pairing_optimum": False}


def compare_controls(tiling, k, pure, independent, inherited, boundary, added_targets):
    lines = physical_lines(tiling, k)
    pure_ids = covered_ids(lines, pure["certificates"])
    initial_ids = covered_ids(lines, independent["certificates"])
    inherited_ids = covered_ids(lines, inherited["certificates"])
    boundary_mask = sum(1 << i for i in boundary)
    candidates = {}
    for line in lines:
        if line["id"] in initial_ids:
            continue
        for part in line["parts"]:
            if part["mask"].bit_count() < 2:
                continue
            key = part["kind"], part["mask"]
            entry = candidates.setdefault(key, {
                "kind": part["kind"], "target": part["mask"],
                "boundary_cell_count": (part["mask"] & boundary_mask).bit_count(),
                "core_cell_count": (part["mask"] & ~boundary_mask).bit_count(), "line_ids": [],
                "intersections": [],
            })
            entry["line_ids"].append(line["id"])
            entry["intersections"].append({"line_id": line["id"], **part})
    core_gain_support = []
    for target in added_targets:
        supporting = [{"line_id": line["id"], **part} for line in lines
                      for part in line["parts"] if target & part["mask"] == target]
        if not supporting:
            raise ValueError("an added core target has no physical seven-line support")
        core_gain_support.append({"target": target, "intersections": supporting})
    return {
        "physical_lines": lines,
        "pure_pairing_covered_ids": sorted(pure_ids),
        "core_independent_covered_ids": sorted(initial_ids),
        "inherited_same_boundary_covered_ids": sorted(inherited_ids),
        "core_gained_ids": sorted(initial_ids - inherited_ids),
        "core_lost_ids": sorted(inherited_ids - initial_ids),
        "core_vs_pairing_gained_ids": sorted(initial_ids - pure_ids),
        "core_vs_pairing_lost_ids": sorted(pure_ids - initial_ids),
        "core_gain_target_support": core_gain_support,
        "related_intersections": sorted(candidates.values(), key=lambda row: (
            -len(row["line_ids"]), -row["boundary_cell_count"], row["kind"], row["target"])),
    }


def verify_case(case):
    if case.get("schema") != "connectplay-boundary-extension-case-v1":
        raise ValueError("invalid boundary experiment schema")
    tiling = verify_embedding(case["embedding"])
    if tiling_data(tiling) != case["tiling"] or tiling.size != case["area"] or case["k"] != 7:
        raise ValueError("case geometry mismatch")
    for label in ("pure_pairing", "core_independent", "inherited_same_boundary"):
        record = case[label]
        if record["tiling"] != case["tiling"] or record["k"] != case["k"]:
            raise ValueError("control geometry mismatch")
        verify_partial(record)
    expected = compare_controls(
        tiling, case["k"], case["pure_pairing"], case["core_independent"],
        case["inherited_same_boundary"], case["embedding"]["boundary_cells"],
        case["mapped_added_targets"])
    if case["comparison"] != expected:
        raise ValueError("physical comparison or proposed intersection was altered")
    mapping = case["embedding"]["core_cells"]
    source_targets = case["source_question"]["targets"]
    if case["source_occurrence"] not in case["source_question"]["occurrences"]:
        raise ValueError("source occurrence is not part of the frozen core question")
    if case["mapped_added_targets"] != [map_target(t, mapping)
                                         for t in case["source_occurrence"]["added"]]:
        raise ValueError("added target binding mismatch")
    for cert in case["core_independent"]["certificates"]:
        core = cert["components"][0]
        if (core["cells"] != mapping or tuple(LocalGame(24, core["certificate"]["targets"]).targets)
                != tuple(LocalGame(24, source_targets).targets)):
            raise ValueError("core proof is not bound to its source question")
    if case["core_independent"]["coverage"]["covered"] <= 0:
        raise ValueError("boundary experiment needs a verified nonzero initial bound")
    return tiling


def search_joint_boundary(tiling, k, initial, required_ids, *, game_factory=LocalGame,
                          seconds=600, max_states=5_000_000, local_seconds=30,
                          max_rounds=1000, seed=20260905, on_event=None, on_best=None,
                          on_witness=None, reuse_defenses=(), reuse_attacks=(),
                          lift_attacks=False, minimize_new_attacks=False, verify_on_return=True,
                          policy_manager=None):
    """CEGAR over full local games; unknown exclusions never enter the proof solver."""
    if (seconds <= 0 or local_seconds <= 0 or max_states < 0 or max_rounds < 0
            or not 0 <= seed < 2**31):
        raise ValueError("invalid bounded boundary search limits")
    setup_started = monotonic()
    (policy_manager.verify_partial if policy_manager else verify_partial)(initial)
    if initial["tiling"] != tiling_data(tiling) or initial["k"] != k:
        raise ValueError("boundary search initial geometry mismatch")
    lines = physical_lines(tiling, k)
    initial_ids = covered_ids(lines, initial["certificates"])
    required_ids = sorted(set(required_ids))
    if not set(required_ids) <= initial_ids:
        raise ValueError("required gains must already have a certified control witness")
    solver, variables, intersections, score = coverage_constraints(tiling, k)
    proof_solver = z3.Solver()
    proof_solver.add(solver.assertions())
    expressions = [z3.Or([variables[pair] for pair in line]) for line in intersections]
    for index in required_ids:
        solver.add(expressions[index])
        proof_solver.add(expressions[index])
    solver.set(random_seed=seed)
    best = initial
    attacks, unknown, safe_cache, new_defenses = [], [], {}, []
    known_defenses = {}
    for certificate in (*initial["certificates"], *reuse_defenses):
        if policy_manager:
            policy_manager.verify(certificate, tiling.size)
        else:
            verify_defense(tiling.size, certificate)
        known_defenses.setdefault(tuple(LocalGame(tiling.size, certificate["targets"]).targets),
                                   certificate)
    stats = {"rounds": 0, "local_calls": 0, "local_states": 0, "reused_defenses": 0,
             "decision_seconds": 0.0, "proof_generation_seconds": 0.0,
             "independent_replay_seconds": 0.0, "artifact_seconds": 0.0, "smt_seconds": 0.0,
             "minimization_seconds": 0.0, "minimization_calls": 0,
             "minimization_unknown": 0, "reused_attacks": 0}
    from connectplay.boundary_followup import (
        family_implies_attack,
        lifted_attack_clause,
        minimize_attack,
    )

    attack_keys = set()

    def register_attack(attack):
        identity = tuple(LocalGame(tiling.size, attack["targets"]).targets)
        if identity in attack_keys:
            return
        attack_keys.add(identity)
        attacks.append(attack)
        for transport_kind in sorted({pair[0] for pair in variables}):
            if lift_attacks:
                clause = lifted_attack_clause(variables, transport_kind, attack["targets"])
            elif all((transport_kind, target) in variables for target in attack["targets"]):
                clause = z3.Or([z3.Not(variables[transport_kind, target])
                                for target in attack["targets"]])
            else:
                continue
            solver.add(clause)
            proof_solver.add(clause)

    for attack in reuse_attacks:
        count = verify_local_certificate(tiling.size, attack["targets"], attack["attack"], False)
        if count != attack["checked_states"]:
            raise ValueError("imported boundary attack replay count mismatch")
        register_attack({"kind": 0, **attack})
        stats["reused_attacks"] += 1
    setup_seconds = monotonic() - setup_started
    started = monotonic()
    deadline = started + seconds
    rng = random.Random(seed)
    status = "time_limit"

    def event(record):
        if on_event:
            on_event(record)

    def selected_coverage(selection):
        return {index for index, line in enumerate(intersections)
                if any(pair in selection for pair in line)}

    for round_index in range(max_rounds):
        if monotonic() >= deadline:
            break
        tick = monotonic()
        solver.set(timeout=max(1, int((deadline - monotonic()) * 1000)))
        verdict = solver.check(score > best["coverage"]["covered"])
        stats["smt_seconds"] += monotonic() - tick
        if verdict != z3.sat:
            if verdict == z3.unsat:
                proof_solver.set(timeout=max(1, int((deadline - monotonic()) * 1000)))
                status = ("constraint_unsat" if proof_solver.check(
                    score > best["coverage"]["covered"]) == z3.unsat else "exploration_exhausted")
            else:
                status = "smt_unknown"
            break
        stats["rounds"] = round_index + 1
        model = solver.model()
        selection = {pair for pair, variable in variables.items()
                     if z3.is_true(model.eval(variable, model_completion=True))}
        order = sorted(selection)
        rng.shuffle(order)
        for pair in order:
            selection.remove(pair)
            covered = selected_coverage(selection)
            if (len(covered) <= best["coverage"]["covered"]
                    or not set(required_ids) <= covered):
                selection.add(pair)
        certificates = []
        failed = False
        for kind in sorted({pair[0] for pair in variables}):
            requested = sorted(target for selected_kind, target in selection
                               if selected_kind == kind)
            targets = list(LocalGame(tiling.size, requested).targets)
            identity = tuple(targets)
            if lift_attacks and any(family_implies_attack(attack["targets"], targets)
                                    for attack in attacks):
                raise ValueError("a learned unsafe target family reappeared after model weakening")
            if identity in safe_cache:
                certificates.append({**safe_cache[identity], "kind": kind})
                continue
            reusable = None
            restrict = policy_manager.restrict if policy_manager else restrict_protected_policy
            for policy in known_defenses.values():
                reusable = restrict(tiling.size, targets, policy)
                if reusable is not None:
                    break
            if reusable is not None:
                safe_cache[identity] = reusable
                certificates.append({**reusable, "kind": kind})
                stats["reused_defenses"] += 1
                continue
            tick = monotonic()
            game = game_factory(tiling.size, targets, max_states,
                                deadline=min(deadline, tick + local_seconds))
            stats["local_calls"] += 1
            phase = "decision_seconds"
            try:
                defender = game.safe()
                stats["decision_seconds"] += monotonic() - tick
                tick = monotonic()
                phase = "proof_generation_seconds"
                proof = game.certificate(defender)
                stats["proof_generation_seconds"] += monotonic() - tick
                tick = monotonic()
                phase = "independent_replay_seconds"
                checked = verify_local_certificate(tiling.size, targets, proof, defender)
                stats["independent_replay_seconds"] += monotonic() - tick
                phase = None
                saved = None
                if on_witness:
                    tick = monotonic()
                    saved = on_witness({"size": tiling.size, "round": round_index, "kind": kind,
                                        "targets": targets, "defender": defender, "proof": proof,
                                        "checked_states": checked})
                    stats["artifact_seconds"] += monotonic() - tick
                if defender:
                    certificate = {"targets": targets, "defense": proof, "checked_states": checked}
                    if policy_manager:
                        certificate = policy_manager.capture(tiling.size, certificate, saved)
                    safe_cache[identity] = certificate
                    known_defenses[identity] = certificate
                    new_defenses.append(certificate)
                    certificates.append({**certificate, "kind": kind})
                    event({"event": "safe", "round": round_index, "kind": kind,
                           "targets": targets, "checked_states": checked})
                else:
                    attack = {"kind": kind, "targets": targets, "attack": proof,
                              "checked_states": checked}
                    if minimize_new_attacks and monotonic() < deadline:
                        tick = monotonic()
                        attack, metadata = minimize_attack(
                            tiling.size, attack, game_factory=game_factory,
                            seconds=min(5, deadline - monotonic()))
                        attack["kind"] = kind
                        stats["minimization_seconds"] += monotonic() - tick
                        stats["minimization_calls"] += metadata["calls"]
                        stats["minimization_unknown"] += metadata["unknown"]
                        if on_witness:
                            on_witness({"size": tiling.size, "round": round_index, "kind": kind,
                                        "targets": attack["targets"], "defender": False,
                                        "proof": attack["attack"],
                                        "checked_states": attack["checked_states"],
                                        "minimization": metadata})
                        event({"event": "minimized_attack", "round": round_index,
                               "kind": kind, "targets": attack["targets"], **metadata})
                    register_attack(attack)
                    event({"event": "unsafe", "round": round_index, "kind": kind,
                           "targets": targets, "checked_states": checked})
                    failed = True
                # Only reference metadata survives for positive policies. Do not
                # retain the previous large proof while generating the next one.
                if policy_manager:
                    del proof
            except SearchLimit as error:
                if phase is not None:
                    stats[phase] += monotonic() - tick
                unresolved = {"round": round_index, "kind": kind, "targets": targets,
                              "requested": requested,
                              "selection": [list(p) for p in sorted(selection)],
                              "proof_status": "unresolved", "reason": str(error)}
                unknown.append(unresolved)
                # Only the exploration solver skips this target family and its supersets.
                solver.add(lifted_attack_clause(variables, kind, targets) if lift_attacks else
                           z3.Or([z3.Not(variables[kind, target]) for target in targets]))
                event({"event": "unknown", **unresolved})
                failed = True
            stats["local_states"] += game.visited
            if failed:
                break
        if not failed:
            candidate = (policy_manager.partial if policy_manager else partial_record)(
                tiling, k, certificates)
            actual_ids = covered_ids(lines, candidate["certificates"])
            if (candidate["coverage"]["covered"] <= best["coverage"]["covered"]
                    or not set(required_ids) <= actual_ids):
                raise ValueError("joint candidate violated its declared geometric objective")
            best = candidate
            if on_best:
                on_best(best)
            event({"event": "improvement", "round": round_index,
                   "covered": best["coverage"]["covered"], "total": best["coverage"]["total"]})
    else:
        status = "round_limit"
    result = {
        "schema": ("connectplay-boundary-reference-search-v1" if policy_manager else
                   "connectplay-boundary-joint-search-v1"), "best": best, "status": status,
        "scope": {"required_line_ids": required_ids,
                  "initial_covered": initial["coverage"]["covered"],
                  "objective": "strictly improve same-geometry core+independent-boundary control",
                  "full_local_game": True, "boundary_pairs_fixed_in_search": False},
        "attacks": attacks, "unknown": unknown, "safe_pool": new_defenses,
        "attack_clause_semantics": "protected_subsets_v1" if lift_attacks else "exact_masks_v1",
        "stats": stats, "setup_seconds": round(setup_seconds, 6),
        "search_seconds": round(monotonic() - started, 6),
        "limits": {"seconds": seconds, "local_seconds": local_seconds,
                   "max_states": max_states, "max_rounds": max_rounds, "seed": seed},
        "initial_covered_ids": sorted(initial_ids),
        "final_covered_ids": sorted(covered_ids(lines, best["certificates"])),
    }
    if verify_on_return:
        verify_search(result, policy_manager=policy_manager)
    return result


def verify_search(result, *, policy_manager=None):
    referenced = result.get("schema") == "connectplay-boundary-reference-search-v1"
    if result.get("schema") not in ("connectplay-boundary-joint-search-v1",
                                     "connectplay-boundary-reference-search-v1"):
        raise ValueError("invalid full boundary search schema")
    if referenced:
        from connectplay.boundary_evidence import replay_policy, verify_reference_partial

        verify_reference_partial(result["best"], replay=policy_manager.verify if policy_manager
                                 else replay_policy)
    else:
        verify_partial(result["best"])
    tiling = BandTiling.from_dict(result["best"]["tiling"])
    k = result["best"]["k"]
    lines = physical_lines(tiling, k)
    ids = covered_ids(lines, result["best"]["certificates"])
    initial_ids = set(result["initial_covered_ids"])
    if (len(initial_ids) != result["scope"]["initial_covered"]
            or not initial_ids <= set(range(len(lines)))
            or not set(result["scope"]["required_line_ids"]) <= initial_ids
            or len(ids) < len(initial_ids)):
        raise ValueError("invalid initial control or gain-preservation binding")
    if (sorted(ids) != result["final_covered_ids"]
            or not set(result["scope"]["required_line_ids"]) <= ids):
        raise ValueError("final coverage does not retain required physical gains")
    for certificate in result["safe_pool"]:
        if referenced:
            (policy_manager.verify if policy_manager else replay_policy)(certificate, tiling.size)
        else:
            verify_defense(tiling.size, certificate)
    solver, variables, intersections, score = coverage_constraints(tiling, k)
    semantics = result.get("attack_clause_semantics", "exact_masks_v1")
    if semantics not in ("exact_masks_v1", "protected_subsets_v1"):
        raise ValueError("unsupported boundary attack clause semantics")
    for index in result["scope"]["required_line_ids"]:
        solver.add(z3.Or([variables[pair] for pair in intersections[index]]))
    for attack in result["attacks"]:
        checked = verify_local_certificate(tiling.size, attack["targets"], attack["attack"], False)
        if checked != attack["checked_states"]:
            raise ValueError("joint boundary attack replay count mismatch")
        for kind in sorted({pair[0] for pair in variables}):
            if semantics == "protected_subsets_v1":
                from connectplay.boundary_followup import lifted_attack_clause

                solver.add(lifted_attack_clause(variables, kind, attack["targets"]))
            elif all((kind, target) in variables for target in attack["targets"]):
                solver.add(z3.Or([z3.Not(variables[kind, target]) for target in attack["targets"]]))
    if result["status"] == "constraint_unsat":
        solver.set(timeout=30_000)
        if solver.check(score > result["best"]["coverage"]["covered"]) != z3.unsat:
            raise ValueError("unverified exclusion of the declared finite boundary objective")
    return True


def verify_case_search(case, result):
    """Bind a search certificate to its actual frozen control and physical gains."""
    tiling = verify_case(case)
    verify_search(result)
    if (result["best"]["tiling"] != case["tiling"] or result["best"]["k"] != case["k"]
            or result["initial_covered_ids"] != case["comparison"]["core_independent_covered_ids"]):
        raise ValueError("boundary result is not bound to its frozen control")
    if result["preservation"] not in ("gains", "all"):
        raise ValueError("invalid boundary preservation scope")
    expected = (case["comparison"]["core_gained_ids"] if result["preservation"] == "gains"
                else case["comparison"]["core_independent_covered_ids"])
    if result["scope"]["required_line_ids"] != expected:
        raise ValueError("boundary result does not preserve its declared physical gains")
    lines = physical_lines(tiling, case["k"])
    initial_ids = set(case["comparison"]["core_independent_covered_ids"])
    actual_ids = covered_ids(lines, result["best"]["certificates"])
    changes = {
        "gained_ids": sorted(actual_ids - initial_ids),
        "lost_ids": sorted(initial_ids - actual_ids),
        "gained_lines": [line for line in lines if line["id"] in actual_ids - initial_ids],
        "lost_lines": [line for line in lines if line["id"] in initial_ids - actual_ids],
        "required_gain_ids_retained": set(expected) <= actual_ids,
    }
    if result["coverage_changes"] != changes:
        raise ValueError("boundary coverage change attribution was altered")
    return True
