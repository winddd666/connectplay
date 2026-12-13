"""Check rational bounds on declared coverage for arbitrary policy periods.

Each row counts actual protected lines of one physical block, folded to the
geometric base period with multiplicity.  This is a coverage bound, not a
local-game solver or a statement about capabilities beyond declared targets.
"""

from fractions import Fraction
from math import lcm
from time import monotonic


def rational(value):
    value = Fraction(value)
    return [value.numerator, value.denominator]


def check_bound(counts, line_count, weights):
    """Use only exact arithmetic; the proposing LP solver is not trusted."""
    if type(line_count) is not int or line_count < 1 or not counts:
        raise ValueError("invalid line count or physical block list")
    weights = tuple(Fraction(*value) if isinstance(value, (list, tuple))
                    else Fraction(value) for value in weights)
    if len(weights) != line_count or any(not 0 <= value <= 1 for value in weights):
        raise ValueError("one weight in [0,1] is required per base-period line")
    # All scores share this exact denominator. Python integers have no fixed
    # width, so large or relatively-prime denominators cannot overflow.
    scale = lcm(*(value.denominator for value in weights))
    integer_weights = [value.numerator * (scale // value.denominator) for value in weights]
    maxima, maximizers = [], []
    for kind in counts:
        if not kind:
            raise ValueError("empty policy library")
        scores = []
        for policy in kind:
            if any(type(line) is not int or not 0 <= line < line_count
                   or type(multiplicity) is not int or multiplicity < 1
                   for line, multiplicity in policy.items()):
                raise ValueError("invalid real-line multiplicity")
            scores.append(sum(integer_weights[line] * multiplicity
                              for line, multiplicity in policy.items()))
        maximum = max(scores)
        maxima.append(Fraction(maximum, scale))
        maximizers.append([i for i, value in enumerate(scores) if value == maximum])
    bound = line_count - sum(weights) + sum(maxima)
    return {"line_count": line_count, "weights": list(map(rational, weights)),
            "kind_maxima": list(map(rational, maxima)), "maximizing_policies": maximizers,
            "upper_bound": rational(bound), "density_upper_bound": rational(bound / line_count),
            "claim": "Any periodic assignment, and upper density on growing rectangular "
                     "windows for arbitrary assignments, from these declared target abilities"}


def propose_bound(counts, line_count, threshold, timeout_ms=5000, *, logic=None):
    """Ask for a feasible dual certificate, without claiming LP optimality."""
    import z3

    started = monotonic()
    threshold = Fraction(threshold)
    if logic not in (None, "QF_LRA"):
        raise ValueError("unsupported rational bound solver logic")
    solver = z3.SolverFor(logic) if logic else z3.Solver()
    solver.set(timeout=timeout_ms)
    weights = [z3.Real(f"line_weight_{i}") for i in range(line_count)]
    maxima = [z3.Real(f"kind_maximum_{i}") for i in range(len(counts))]
    solver.add(*(weight >= 0 for weight in weights), *(weight <= 1 for weight in weights))
    for maximum, kind in zip(maxima, counts, strict=True):
        solver.add(maximum >= 0)
        unique_rows = {tuple(sorted(policy.items())) for policy in kind}
        for policy in unique_rows:
            solver.add(maximum >= z3.Sum([multiplicity * weights[line]
                                          for line, multiplicity in policy]))
    solver.add(line_count - z3.Sum(weights) + z3.Sum(maxima)
               <= z3.Q(threshold.numerator, threshold.denominator))
    built = monotonic()
    status = solver.check()
    timing = {"constraint_seconds": built - started, "solve_seconds": monotonic() - built,
              "logic": logic or "generic"}
    if status != z3.sat:
        return {"status": str(status), "certificate": None, **timing,
                "reason_unknown": solver.reason_unknown() if status == z3.unknown else None,
                "claim": "No rational bound returned; this is not a coverage lower bound"}
    model = solver.model()
    values = []
    for weight in weights:
        value = model.eval(weight, model_completion=True)
        values.append(Fraction(value.numerator_as_long(), value.denominator_as_long()))
    certificate = check_bound(counts, line_count, values)
    if Fraction(*certificate["upper_bound"]) > threshold:
        raise ValueError("LP candidate failed exact rational verification")
    return {"status": "bound_verified", "certificate": certificate, **timing}
