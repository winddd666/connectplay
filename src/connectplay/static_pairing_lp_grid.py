"""Bounded proposals for a small common denominator in periodic q weights.

This is an untrusted numerical front end. Every retained bound is constructed
by the existing exact recovery and checked by the independent Fraction checker.
Infeasible or timed-out numerical grid searches make no mathematical claim.
"""

import math
import warnings
from fractions import Fraction
from itertools import combinations
from time import monotonic

from connectplay.static_pairing_lp import check_dual, rational, validate_problem
from connectplay.static_pairing_lp_highs import recover


def linear_system(problem):
    from scipy.sparse import coo_matrix

    validate_problem(problem)
    count, size, kinds = problem["line_count"], problem["size"], problem["kinds"]
    cursor, layout = count + len(kinds), []
    for kind in kinds:
        lines = len(kind["line_masks"])
        layout.append((cursor, cursor + lines, cursor + 2 * lines))
        cursor += 2 * lines + size
    rows, columns, values, limits = [], [], [], []

    def add(items):
        for column, coefficient in items:
            rows.append(len(limits))
            columns.append(column)
            values.append(coefficient)
        limits.append(0)

    for number, (kind, (aa, bb, uu)) in enumerate(zip(kinds, layout, strict=True)):
        masks, residues = kind["line_masks"], kind["residues"]
        for i, residue in enumerate(residues):
            add([(residue, 1), (aa + i, -1), (bb + i, -1)])
        for first, second in combinations(range(size), 2):
            add(
                [(uu + first, -1), (uu + second, -1)]
                + [
                    (bb + i, 1)
                    for i, mask in enumerate(masks)
                    if mask >> first & 1 and mask >> second & 1
                ]
            )
        add(
            [(count + number, -1)]
            + [(aa + i, 1) for i in range(len(masks))]
            + [(uu + i, 1) for i in range(size)]
        )
        for signature in sorted(set(kind["policy_signatures"])):
            coefficients = {}
            for i, residue in enumerate(residues):
                if signature >> i & 1:
                    coefficients[residue] = coefficients.get(residue, 0) + 1
            add([(count + number, -1), *coefficients.items()])
    matrix = coo_matrix((values, (rows, columns)), shape=(len(limits), cursor)).tocsc()
    objective = [-1] * count + [1] * len(kinds) + [0] * (cursor - count - len(kinds))
    return matrix, limits, objective, layout


def exact_candidate(problem, vector, layout, *, threshold, fixed_weights=None):
    attempts, best = [], None
    denominators = (1, 2, 3, 4, 6, 8, 12, 24, 48, 96, 192, 384, 1536, 6144, 65536, 1000000)
    for denominator in denominators:
        if fixed_weights is not None and denominator < max(q.denominator for q in fixed_weights):
            continue
        try:
            certificate = recover(problem, vector, layout, denominator=denominator)
            weights = list(map(rational, certificate["weights"]))
            if fixed_weights is not None and weights != fixed_weights:
                raise ValueError("recovered q differs from the exact common grid")
            check_dual(problem, certificate)
        except ValueError as error:
            attempts.append({"max_denominator": denominator, "invalid": str(error)})
            continue
        upper = rational(certificate["upper_bound"])
        lcm = math.lcm(*(q.denominator for q in weights))
        attempts.append(
            {
                "max_denominator": denominator,
                "upper_bound": certificate["upper_bound"],
                "weight_lcm": lcm,
            }
        )
        if best is None or upper < rational(best["upper_bound"]):
            best = certificate
        if upper <= threshold:
            break
    return {
        "certificate": best,
        "attempts": attempts,
        "meets_threshold": best is not None and rational(best["upper_bound"]) <= threshold,
    }


def propose_secondary(problem, *, threshold, seconds=30):
    """Minimize sum(q) on the proposed U <= threshold face."""
    from scipy.optimize import linprog
    from scipy.sparse import vstack

    if not 0 < seconds <= 600:
        raise ValueError("bounded positive numerical time required")
    started = monotonic()
    matrix, limits, objective, layout = linear_system(problem)
    count = problem["line_count"]
    matrix = vstack([matrix, objective], format="csc")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = linprog(
            [1] * count + [0] * (len(objective) - count),
            A_ub=matrix,
            b_ub=[*limits, float(threshold - count)],
            bounds=[(0, 1)] * count + [(0, None)] * (len(objective) - count),
            method="highs-ds",
            options={"time_limit": seconds, "threads": 1},
        )
    numerical = {
        "status": int(result.status),
        "message": str(result.message),
        "warnings": [str(w.message) for w in caught],
        "numerical_status_is_not_a_mathematical_conclusion": True,
    }
    exact = {"certificate": None, "attempts": [], "meets_threshold": False}
    if result.x is not None:
        exact = exact_candidate(problem, result.x, layout, threshold=threshold)
    return {**exact, "numerical_proposal": numerical, "seconds": monotonic() - started}


def propose_grid(problem, *, denominator, threshold, seconds=60):
    """Ask MILP for integer z=denominator*q, then repair a fixed-q LP."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, linprog, milp
    from scipy.sparse import vstack

    if type(denominator) is not int or not 1 <= denominator <= 384 or not 0 < seconds <= 600:
        raise ValueError("a bounded common weight grid and positive seconds are required")
    started = monotonic()
    matrix, limits, objective, layout = linear_system(problem)
    count, variables = problem["line_count"], len(objective)
    main_matrix = vstack([matrix, objective], format="csc")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = milp(
            c=np.array([1] * count + [0] * (variables - count), dtype=float),
            integrality=np.array([1] * count + [0] * (variables - count)),
            bounds=Bounds(
                np.zeros(variables),
                np.array([denominator] * count + [np.inf] * (variables - count)),
            ),
            constraints=LinearConstraint(
                main_matrix, -np.inf, np.array([*limits, float((threshold - count) * denominator)])
            ),
            options={"time_limit": seconds, "threads": 1, "mip_rel_gap": 0.0},
        )
    numerical = {
        "status": int(result.status),
        "message": str(result.message),
        "nodes": None
        if getattr(result, "mip_node_count", None) is None
        else int(result.mip_node_count),
        "warnings": [str(w.message) for w in caught],
        "numerical_status_is_not_a_mathematical_conclusion": True,
    }
    exact = {"certificate": None, "attempts": [], "meets_threshold": False}
    if result.x is not None and all(math.isfinite(float(v)) for v in result.x):
        # Rounding is only a proposal. The subsequent fixed-q LP and exact
        # checker remain authoritative even if the integer solver is wrong.
        weights = [
            Fraction(min(denominator, max(0, round(float(v)))), denominator)
            for v in result.x[:count]
        ]
        remaining = min(10.0, max(1.0, seconds - (monotonic() - started)))
        with warnings.catch_warnings(record=True):
            repaired = linprog(
                objective,
                A_ub=matrix,
                b_ub=limits,
                bounds=[(float(q), float(q)) for q in weights] + [(0, None)] * (variables - count),
                method="highs-ds",
                options={"time_limit": remaining, "threads": 1},
            )
        vector = repaired.x if repaired.x is not None else result.x / denominator
        vector[:count] = [float(q) for q in weights]
        exact = exact_candidate(problem, vector, layout, threshold=threshold, fixed_weights=weights)
        if exact["certificate"] is not None:
            q = list(map(rational, exact["certificate"]["weights"]))
            if any((value * denominator).denominator != 1 for value in q):
                raise ValueError("exact output escaped its proposed common q grid")
    return {
        **exact,
        "grid_denominator": denominator,
        "numerical_proposal": numerical,
        "seconds": monotonic() - started,
        "no_exact_bound_is_not_an_exclusion_or_positive_construction": True,
    }
