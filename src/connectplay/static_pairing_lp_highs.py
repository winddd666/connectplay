"""Numerical proposals for the independently checked extended pairing dual."""

import math
import warnings
from fractions import Fraction
from itertools import combinations
from time import monotonic

from connectplay.static_pairing_lp import (
    certificate_from_values,
    check_dual,
    rational,
    validate_problem,
    weighted_signature,
)


def recover(problem, vector, layout, *, denominator):
    """Repair every inequality in exact arithmetic; never trust the floating t."""
    if any(not math.isfinite(float(v)) for v in vector):
        raise ValueError("nonfinite LP proposal")
    count, size = problem["line_count"], problem["size"]
    if len(vector) != max(uu + size for _, _, uu in layout):
        raise ValueError("incomplete numerical dual vector")

    def frac(v):
        return Fraction(max(0.0, float(v))).limit_denominator(denominator)

    weights = [frac(min(1.0, max(0.0, float(v)))) for v in vector[:count]]
    locals_ = []
    for kind, (_aa, bb, uu) in zip(problem["kinds"], layout, strict=True):
        masks, residues = kind["line_masks"], kind["residues"]
        b = [frac(vector[bb + i]) for i in range(len(masks))]
        # The minimum nonnegative a for these exact q,b improves the bound and
        # is safe even if the original a proposal was malformed.
        a = [max(Fraction(0), weights[r] - v) for r, v in zip(residues, b, strict=True)]
        u = [frac(vector[uu + i]) for i in range(size)]
        deficit = max(
            (
                sum(
                    (
                        v
                        for m, v in zip(masks, b, strict=True)
                        if m >> first & 1 and m >> second & 1
                    ),
                    Fraction(0),
                )
                - u[first]
                - u[second]
                for first, second in combinations(range(size), 2)
            ),
            default=Fraction(0),
        )
        if deficit > 0:
            u = [v + deficit / 2 for v in u]
        t = max(
            sum(a) + sum(u),
            max(weighted_signature(p, residues, weights) for p in set(kind["policy_signatures"])),
        )
        locals_.append((a, b, u, t))
    return certificate_from_values(problem, weights, locals_)


def propose(problem, *, seconds=120, threshold=None):
    import scipy
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix

    validate_problem(problem)
    if not 0 < seconds <= 600:
        raise ValueError("positive bounded LP seconds required")
    started = monotonic()
    count, size, kinds = problem["line_count"], problem["size"], problem["kinds"]
    cursor, layout = count + len(kinds), []
    for kind in kinds:
        lines = len(kind["line_masks"])
        layout.append((cursor, cursor + lines, cursor + 2 * lines))
        cursor += 2 * lines + size
    rows, cols, values, limits = [], [], [], []

    def inequality(items):
        row = len(limits)
        for column, coefficient in items:
            rows.append(row)
            cols.append(column)
            values.append(coefficient)
        limits.append(0)

    for number, (kind, (aa, bb, uu)) in enumerate(zip(kinds, layout, strict=True)):
        t = count + number
        masks, residues = kind["line_masks"], kind["residues"]
        for i, residue in enumerate(residues):
            inequality([(residue, 1), (aa + i, -1), (bb + i, -1)])
        for first, second in combinations(range(size), 2):
            inequality(
                [(uu + first, -1), (uu + second, -1)]
                + [
                    (bb + i, 1)
                    for i, mask in enumerate(masks)
                    if mask >> first & 1 and mask >> second & 1
                ]
            )
        inequality(
            [(t, -1)]
            + [(aa + i, 1) for i in range(len(masks))]
            + [(uu + i, 1) for i in range(size)]
        )
        for signature in sorted(set(kind["policy_signatures"])):
            coefficients = {}
            for i, residue in enumerate(residues):
                if signature >> i & 1:
                    coefficients[residue] = coefficients.get(residue, 0) + 1
            inequality([(t, -1), *coefficients.items()])
    matrix = coo_matrix((values, (rows, cols)), shape=(len(limits), cursor)).tocsc()
    objective = [-1] * count + [1] * len(kinds) + [0] * (cursor - count - len(kinds))
    built = monotonic()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = linprog(
            objective,
            A_ub=matrix,
            b_ub=limits,
            bounds=[(0, 1)] * count + [(0, None)] * (cursor - count),
            method="highs-ds",
            options={"time_limit": seconds, "threads": 1},
        )
    solved = monotonic()
    numerical = {
        "status": int(result.status),
        "message": str(result.message),
        "success": bool(result.success),
        "scipy_version": scipy.__version__,
        "objective_plus_line_count": None if result.fun is None else float(result.fun) + count,
        "variables": cursor,
        "constraints": len(limits),
        "nonzeros": len(values),
        "warnings": [str(w.message) for w in caught],
        "numerical_status_is_not_a_mathematical_conclusion": True,
    }
    if result.x is None:
        return {
            "status": "unknown_no_dual_proposal",
            "certificate": None,
            "numerical_proposal": numerical,
            "seconds": monotonic() - started,
        }
    attempts, best = [], None
    for denominator in (1, 2, 3, 4, 6, 8, 12, 24, 48, 96, 192, 384, 1024, 4096, 65536, 1000000):
        try:
            certificate = recover(problem, result.x, layout, denominator=denominator)
        except ValueError as error:
            attempts.append({"denominator": denominator, "invalid": str(error)})
            continue
        upper = rational(certificate["upper_bound"])
        attempts.append({"denominator": denominator, "upper_bound": certificate["upper_bound"]})
        if best is None or upper < rational(best["upper_bound"]):
            best = certificate
        if threshold is not None and upper <= threshold:
            break
    if best is None:
        return {
            "status": "unknown_no_exact_dual",
            "certificate": None,
            "numerical_proposal": numerical,
            "recovery_attempts": attempts,
        }
    checked = check_dual(problem, best)
    meets = threshold is not None and rational(best["upper_bound"]) <= threshold
    return {
        "status": "bound_verified" if meets else "bound_verified_above_threshold",
        "certificate": best,
        "exact_verification": checked,
        "meets_threshold": meets,
        "numerical_proposal": numerical,
        "recovery_attempts": attempts,
        "constraint_seconds": built - started,
        "solve_seconds": solved - built,
        "recovery_seconds": monotonic() - solved,
        "seconds": monotonic() - started,
    }
