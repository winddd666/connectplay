"""Use floating-point LP proposals only after exact coverage-bound verification."""

import math
import warnings
from fractions import Fraction
from time import monotonic

from connectplay.periodic_capacity import check_bound


def recover_bound(counts, line_count, values, threshold):
    """Recompute all policy maxima; neither LP maxima nor its objective are trusted."""
    if len(values) != line_count:
        raise ValueError("one floating proposal per periodic line is required")
    floats = tuple(float(value) for value in values)
    if any(not math.isfinite(value) or not -1e-6 <= value <= 1 + 1e-6
           for value in floats):
        raise ValueError("LP proposed invalid or out-of-range weights")
    # Clipping and rational approximation only propose a different legal weight
    # vector. The exact verifier below must establish its actual bound afresh.
    floats = tuple(min(1.0, max(0.0, value)) for value in floats)
    seen, best, attempts = set(), None, []
    threshold = Fraction(threshold)
    for denominator in (1, 2, 3, 4, 6, 8, 12, 24, 48, 96, 192, 384,
                        1024, 4096, 65536, 1000000):
        weights = tuple(Fraction(value).limit_denominator(denominator) for value in floats)
        if weights in seen:
            continue
        seen.add(weights)
        certificate = check_bound(counts, line_count, weights)
        upper = Fraction(*certificate["upper_bound"])
        attempts.append({"max_denominator": denominator, "upper_bound": certificate["upper_bound"]})
        if best is None or upper < Fraction(*best["upper_bound"]):
            best = certificate
        if upper <= threshold:
            break
    return {"status": "bound_verified" if Fraction(*best["upper_bound"]) <= threshold
            else "bound_verified_above_threshold", "certificate": best,
            "rational_recovery_attempts": attempts,
            "meets_threshold": Fraction(*best["upper_bound"]) <= threshold}


def propose_bound_highs(counts, line_count, threshold, timeout_ms=5000, *, minimize_weight=False):
    """Minimize a sparse relaxation; return only exactly checked rational bounds.

    A successful numerical optimum, a time limit, or infeasibility status is
    never a mathematical conclusion. Even a loose recovered certificate is an
    upper bound only for the explicitly supplied library of declared abilities.
    """
    import scipy
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix

    started = monotonic()
    check_bound(counts, line_count, [0] * line_count)  # Validate every integer count.
    if type(timeout_ms) is not int or timeout_ms <= 0:
        raise ValueError("positive integer LP time limit required")
    row_ids, col_ids, values = [], [], []
    row_count = 0
    for kind_index, kind in enumerate(counts):
        for policy in sorted({tuple(sorted(policy.items())) for policy in kind}):
            for line, multiplicity in policy:
                row_ids.append(row_count)
                col_ids.append(line)
                values.append(multiplicity)
            row_ids.append(row_count)
            col_ids.append(line_count + kind_index)
            values.append(-1)
            row_count += 1
    upper_limits = [0] * row_count
    if minimize_weight:
        # A secondary objective may find an equally valid bound with fewer
        # weighted lines. The numerical coverage constraint is untrusted too;
        # exact acceptance still recomputes the original coverage objective.
        for column in range(line_count + len(counts)):
            row_ids.append(row_count)
            col_ids.append(column)
            values.append(-1 if column < line_count else 1)
        upper_limits.append(float(Fraction(threshold) - line_count))
        row_count += 1
    matrix = coo_matrix((values, (row_ids, col_ids)),
                        shape=(row_count, line_count + len(counts))).tocsc()
    built = monotonic()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        objective = ([1] * line_count + [0] * len(counts) if minimize_weight
                     else [-1] * line_count + [1] * len(counts))
        result = linprog(objective, A_ub=matrix, b_ub=upper_limits,
                         bounds=[(0, 1)] * line_count + [(0, None)] * len(counts),
                         method="highs-ds", options={"time_limit": timeout_ms / 1000,
                                                     "threads": 1, "presolve": True})
    solved = monotonic()
    numerical = {"scipy_version": scipy.__version__, "status": int(result.status),
                 "message": str(result.message), "success": bool(result.success),
                 "objective_name": "total_line_weight" if minimize_weight
                 else "coverage_upper_bound_minus_line_count",
                 "objective": float(result.fun)
                 if result.fun is not None and math.isfinite(float(result.fun)) else None,
                 "objective_plus_line_count": float(result.fun) + line_count
                 if not minimize_weight and result.fun is not None
                 and math.isfinite(float(result.fun)) else None,
                 "warnings": [str(item.message) for item in caught],
                 "claim": "Numerical proposal only; neither optimality nor infeasibility is proved"}
    if result.x is None:
        answer = {"status": "unknown_no_weight_proposal", "certificate": None,
                  "meets_threshold": False}
    else:
        try:
            answer = recover_bound(counts, line_count, result.x[:line_count], threshold)
        except ValueError as error:
            answer = {"status": "unknown_invalid_weight_proposal", "certificate": None,
                      "meets_threshold": False, "proposal_error": str(error)}
    return {**answer, "numerical_proposal": numerical, "logic": "highs-ds-exact-replay",
            "minimum_weight_proposal_requested": minimize_weight,
            "constraint_seconds": built - started, "solve_seconds": solved - built,
            "rational_replay_seconds": monotonic() - solved,
            "unique_constraint_rows": row_count, "constraint_nonzeros": len(values)}
