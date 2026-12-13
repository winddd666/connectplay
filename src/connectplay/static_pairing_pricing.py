"""Propose complete static pairings and independently check their real-line union.

Solver output is only a proposal. A positive column has an ordinary two-cell
component proof, plus a separate complete-matching and physical-box check.
An unsuccessful proposal never proves all pairings closed or optimal.
"""

import hashlib
import json
from fractions import Fraction
from itertools import combinations
from math import lcm
from time import monotonic

import z3

from connectplay.block_grouped import verify_defense

DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))
PROBLEM_SCHEMA = "connectplay-static-pairing-pricing-problem-v1"
RESULT_SCHEMA = "connectplay-static-pairing-pricing-result-v1"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True,
                                    separators=(",", ":")).encode()).hexdigest()


def exact(value):
    if isinstance(value, Fraction):
        return value
    if type(value) is int:
        return Fraction(value)
    if (isinstance(value, (list, tuple)) and len(value) == 2
            and all(type(v) is int for v in value) and value[1] > 0):
        return Fraction(*value)
    raise ValueError("pricing weights and threshold must be exact rationals, never floats")


def rational(value):
    value = Fraction(value)
    return [value.numerator, value.denominator]


def make_pairing_problem(cells, period, weights, threshold, *, k=7):
    cells, period = [list(point) for point in cells], list(period)
    if (not 2 <= len(cells) <= 24 or len(cells) % 2
            or any(len(p) != 2 or any(type(v) is not int for v in p) for p in cells)
            or len(set(map(tuple, cells))) != len(cells)
            or len(period) != 2 or any(type(v) is not int or v <= 0 for v in period)
            or type(k) is not int or not 2 <= k <= 7):
        raise ValueError("pricing requires an even physical block of at most 24 distinct cells")
    values, threshold = list(map(exact, weights)), exact(threshold)
    if (len(values) != 4 * period[0] * period[1] or any(v < 0 for v in values)
            or threshold <= 0):
        raise ValueError("invalid complete nonnegative periodic weights or positive threshold")
    scale = lcm(*(value.denominator for value in values))
    scaled_threshold = scale * threshold
    if scaled_threshold.denominator != 1:
        raise ValueError("threshold must be integral under the exact weight-denominator LCM")
    problem = {"schema": PROBLEM_SCHEMA, "size": len(cells), "cells": cells, "k": k,
               "period": period, "weights": list(map(rational, values)), "scale": scale,
               "integer_weights": [int(value * scale) for value in values],
               "threshold": rational(threshold), "integer_threshold": int(scaled_threshold)}
    problem["problem_sha256"] = digest(problem)
    return problem


def verify_pairing_problem(problem):
    rebuilt = make_pairing_problem(problem["cells"], problem["period"], problem["weights"],
                                   problem["threshold"], k=problem["k"])
    if problem != rebuilt:
        raise ValueError("static pricing problem, exact scale or complete weights changed")
    return rebuilt


def complete_pairing(size, pairs):
    """Complete a disjoint partial matching using its remaining actual labels."""
    used, result = set(), []
    for row in pairs:
        if (not isinstance(row, (list, tuple)) or len(row) != 2
                or any(type(v) is not int or not 0 <= v < size for v in row)
                or row[0] == row[1] or used.intersection(row)):
            raise ValueError("pairing contains repeated, overlapping or unavailable labels")
        used.update(row)
        result.append(sorted(row))
    remaining = sorted(set(range(size)) - used)
    if len(remaining) % 2:
        raise ValueError("unmatched actual labels cannot be completed into pairs")
    result.extend([remaining[i], remaining[i + 1]] for i in range(0, len(remaining), 2))
    return sorted(result)


def ordinary_pairing_certificate(size, pairs):
    pairs = complete_pairing(size, pairs)
    return {"targets": sorted((1 << a) | (1 << b) for a, b in pairs),
            "components": [{"cells": row, "certificate": {"targets": [3],
                            "defense": [[1, 0, 1], [2, 0, 0]], "checked_states": 3}}
                           for row in pairs], "checked_states": 3 * len(pairs)}


def model_line_catalog(cells, k):
    """Enumerate all possible starts from exact pair collinearity intervals."""
    starts = set()
    for first, second in combinations(cells, 2):
        for direction, (dx, dy) in enumerate(DIRECTIONS):
            parameters = [p[1] if dx == 0 else p[0] for p in (first, second)]
            offsets = {p[0] if dx == 0 else p[1] - dy * p[0] for p in (first, second)}
            if len(offsets) != 1:
                continue
            offset = next(iter(offsets))
            for start in range(max(parameters) - k + 1, min(parameters) + 1):
                x, y = (offset, start) if dx == 0 else (start, dy * start + offset)
                starts.add((x, y, direction))
    labels = {tuple(point): index for index, point in enumerate(cells)}
    lines = []
    for x, y, direction in sorted(starts):
        dx, dy = DIRECTIONS[direction]
        mask = 0
        for j in range(k):
            label = labels.get((x + j * dx, y + j * dy))
            if label is not None:
                mask |= 1 << label
        lines.append((x, y, direction, mask))
    return lines


def bbox_pairing_capacity(problem, pairing):
    """Independent coordinate-box enumeration, with sets of two physical cells."""
    cells, k = list(map(tuple, problem["cells"])), problem["k"]
    physical_pairs = [{cells[a], cells[b]} for a, b in pairing]
    width, height = problem["period"]
    xmin, xmax = min(x for x, _ in cells), max(x for x, _ in cells)
    ymin, ymax = min(y for _, y in cells), max(y for _, y in cells)
    covered = []
    for x in range(xmin - k + 1, xmax + k):
        for y in range(ymin - k + 1, ymax + k):
            for direction, (dx, dy) in enumerate(DIRECTIONS):
                points = {(x + j * dx, y + j * dy) for j in range(k)}
                if any(pair <= points for pair in physical_pairs):
                    covered.append([x, y, direction])
    totals, weighted = [0] * 4, [0] * 4
    for x, y, direction in covered:
        totals[direction] += 1
        weighted[direction] += problem["integer_weights"][
            4 * ((y % height) * width + x % width) + direction]
    return {"total": len(covered), "by_direction": totals, "covered_real_lines": covered,
            "weighted_total": sum(weighted), "weighted_by_direction": weighted,
            "rational_weighted_total": rational(Fraction(sum(weighted), problem["scale"]))}


def verify_static_pairing_column(result):
    problem = verify_pairing_problem(result["problem"])
    if (result.get("schema") != RESULT_SCHEMA
            or result["problem_sha256"] != problem["problem_sha256"]
            or type(result.get("scale")) is not int or result["scale"] != problem["scale"]
            or any(result.get(key) is not None for key in (
                "coverage_upper_bound", "static_pairing_upper_bound"))
            or result.get("optimality_claimed") is not False):
        raise ValueError(
            "static pricing result changed its identity or claimed unproved optimality")
    if result["status"] == "unknown":
        if any(result.get(key) is not None for key in (
                "certificate", "pairing", "capacity", "weighted_score", "rational_weighted_score")):
            raise ValueError("unknown pricing result claims a released column")
        return {"verified": True, "status": "unknown", "no_exclusion_proved": True}
    if result["status"] != "verified_new_column":
        raise ValueError("unrecognized static pricing status")
    pairs, certificate = result["pairing"], result["certificate"]
    if (not isinstance(pairs, list) or len(pairs) != problem["size"] // 2
            or complete_pairing(problem["size"], pairs) != pairs
            or certificate != ordinary_pairing_certificate(problem["size"], pairs)):
        raise ValueError(
            "ordinary proof does not encode the exact complete matching and pair targets")
    checked = verify_defense(problem["size"], certificate)
    report = bbox_pairing_capacity(problem, pairs)
    if (result["capacity"] != report or type(result["weighted_score"]) is not int
            or result["weighted_score"] != report["weighted_total"]
            or result["rational_weighted_score"] != report["rational_weighted_total"]
            or report["weighted_total"] < problem["integer_threshold"]):
        raise ValueError("independent physical line union fails the claimed score or threshold")
    return {"verified": True, "status": "verified_new_column", "defense_states": checked,
            "pairing_complete": True, "ordinary_components_replayed": True,
            "independent_bbox_line_union": True, "weighted_total": report["weighted_total"],
            "rational_weighted_total": report["rational_weighted_total"],
            "scale": problem["scale"], "optimality_claimed": False}


def price_static_pairing(cells, period, weights, threshold, *, k=7, timeout_ms=3000,
                         maximize=True):
    if type(timeout_ms) is not int or timeout_ms < 1 or type(maximize) is not bool:
        raise ValueError("positive integer solver budget and explicit optimization flag required")
    started = monotonic()
    problem = make_pairing_problem(cells, period, weights, threshold, k=k)
    size = problem["size"]
    pairs = list(combinations(range(size), 2))
    variables = [z3.Bool(f"pair_{a}_{b}") for a, b in pairs]
    pair_masks = [(1 << a) | (1 << b) for a, b in pairs]
    lines = model_line_catalog(problem["cells"], k)
    solver = z3.Optimize() if maximize else z3.Solver()
    solver.set(timeout=timeout_ms)
    for cell in range(size):
        solver.add(z3.PbLe([(variable, 1) for variable, (a, b) in zip(variables, pairs, strict=True)
                           if cell in (a, b)], 1))
    coverage = [z3.Bool(f"real_line_{i}") for i in range(len(lines))]
    coefficients = []
    width, height = problem["period"]
    for covered, (x, y, direction, mask) in zip(coverage, lines, strict=True):
        solver.add(covered == z3.Or([variable for variable, pair_mask
            in zip(variables, pair_masks, strict=True) if pair_mask & mask == pair_mask]))
        coefficients.append(problem["integer_weights"][
            4 * ((y % height) * width + x % width) + direction])
    score = z3.Sum([coefficient * z3.If(covered, 1, 0)
                    for covered, coefficient in zip(coverage, coefficients, strict=True)])
    if maximize:
        solver.maximize(score)
    else:
        solver.add(score >= problem["integer_threshold"])
    built = monotonic()
    status = solver.check()
    solved = monotonic()
    candidates = [complete_pairing(size, [])]
    proposal_error = None
    try:
        model = solver.model()
        selected = [pair for pair, variable in zip(pairs, variables, strict=True)
                    if z3.is_true(model.eval(variable, model_completion=True))]
        candidates.append(complete_pairing(size, selected))
    except (z3.Z3Exception, ValueError) as error:
        proposal_error = str(error)
    best_pairs, best_capacity = max(
        ((pairing, bbox_pairing_capacity(problem, pairing)) for pairing in candidates),
        key=lambda row: row[1]["weighted_total"])
    reached = best_capacity["weighted_total"] >= problem["integer_threshold"]
    result = {"schema": RESULT_SCHEMA, "problem": problem,
              "problem_sha256": problem["problem_sha256"], "scale": problem["scale"],
              "status": "verified_new_column" if reached else "unknown",
              "certificate": ordinary_pairing_certificate(size, best_pairs) if reached else None,
              "pairing": best_pairs if reached else None,
              "capacity": best_capacity if reached else None,
              "weighted_score": best_capacity["weighted_total"] if reached else None,
              "rational_weighted_score": (
                  best_capacity["rational_weighted_total"] if reached else None),
              "optimality_claimed": False,
              "proposal": {"solver": "z3-optimize" if maximize else "z3-solver",
                           "status": str(status), "error": proposal_error,
                           "timeout_ms": timeout_ms, "pair_variables": len(pairs),
                           "distinct_real_line_variables": len(lines),
                           "best_observed_scaled_score": best_capacity["weighted_total"],
                           "constraint_seconds": built - started, "solver_seconds": solved - built,
                           "claim": (
                               "Proposal only; failure does not prove all static pairings closed")}}
    result["verification"] = verify_static_pairing_column(result)
    result["seconds"] = monotonic() - started
    return result


def price_above_kind_max(cells, period, weights, old_kind_maximum, **kwargs):
    values = list(map(exact, weights))
    scale = lcm(*(value.denominator for value in values))
    maximum = exact(old_kind_maximum)
    if (scale * maximum).denominator != 1 or maximum < 0:
        raise ValueError("old kind maximum is not integral under the exact weight LCM")
    return price_static_pairing(cells, period, values, maximum + Fraction(1, scale), **kwargs)
