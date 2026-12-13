"""Exact one-site marginal obstructions for index-12 lattice tilings."""

from collections import Counter
from fractions import Fraction
from itertools import product

import z3

from connectplay.game import DIRECTIONS
from connectplay.lattice_cover import LatticeTiling


def raw_intersection_lines(cells, lattice, k=7):
    """Keep every tile incidence; unlike cover OR clauses, repetitions matter here."""
    tiling = LatticeTiling(tuple(map(tuple, cells)), tuple(lattice))
    lines = []
    for start, direction in product(tiling.cells, DIRECTIONS):
        parts = {}
        for offset in range(k):
            point = (
                start[0] + offset * direction[0],
                start[1] + offset * direction[1],
            )
            tile, _, cell = tiling.locate(point)
            parts[tile] = parts.get(tile, 0) | 1 << cell
        lines.append(tuple(
            mask for _, mask in sorted(parts.items()) if mask.bit_count() >= 2
        ))
    if len(lines) != 48:
        raise ValueError("an index-12 G7 quotient must have 48 raw line orbits")
    return tuple(lines)


def canonical_attacks(attacks):
    rows = sorted({tuple(sorted(set(row))) for row in attacks},
                  key=lambda row: (len(row), row))
    if any(not row or any(type(mask) is not int or mask < 1 for mask in row)
           for row in rows):
        raise ValueError("invalid marginal attack target family")
    return tuple(rows)


def _row(key, relation, coefficients, rhs):
    coefficients = tuple(sorted((mask, coefficient)
                                for mask, coefficient in coefficients.items()
                                if coefficient))
    return {"key": key, "relation": relation,
            "coefficients": coefficients, "rhs": rhs}


def marginal_system(cells, lattice, attacks):
    """Build the exact rational relaxation implied by an invariant full cover."""
    lines = raw_intersection_lines(cells, lattice)
    if any(not line for line in lines):
        raise ValueError("singleton-only geometry has no marginal cover system")
    variables = tuple(sorted({mask for line in lines for mask in line}))
    pool = set(variables)
    attacks = canonical_attacks(attacks)
    if any(any(mask not in pool for mask in attack) for attack in attacks):
        raise ValueError("an attack target is absent from this lattice witness")

    inequalities = []
    for mask in variables:
        inequalities.append(_row(f"lower:{mask}", "le", {mask: -1}, 0))
        inequalities.append(_row(f"upper:{mask}", "le", {mask: 1}, 1))
    for smaller in variables:
        for larger in variables:
            if smaller != larger and smaller & larger == smaller:
                inequalities.append(_row(
                    f"upward:{smaller}:{larger}", "le",
                    {smaller: 1, larger: -1}, 0,
                ))
    for index, attack in enumerate(attacks):
        inequalities.append(_row(
            f"attack:{index}", "le", {mask: 1 for mask in attack},
            len(attack) - 1,
        ))
    equations = [
        _row(f"line:{index}", "eq", dict(Counter(line)), 1)
        for index, line in enumerate(lines)
    ]
    return {
        "variables": variables,
        "lines": lines,
        "attacks": attacks,
        "inequalities": tuple(inequalities),
        "equations": tuple(equations),
    }


def _linear_expression(variables, row):
    return z3.Sum([
        coefficient * variables[mask]
        for mask, coefficient in row["coefficients"]
    ])


def _ratio(value):
    value = z3.simplify(value)
    if not z3.is_rational_value(value):
        raise ValueError("linear rational solver returned a non-rational value")
    return value.numerator_as_long(), value.denominator_as_long()


def verify_farkas(system, certificate):
    """Check a Farkas combination exactly, without asking an SMT solver."""
    rows = {row["key"]: row for row in (
        *system["inequalities"], *system["equations"]
    )}
    inequality_keys = {row["key"] for row in system["inequalities"]}
    coefficients = {mask: Fraction() for mask in system["variables"]}
    rhs = Fraction()
    seen = set()
    for term in certificate["terms"]:
        key = term["constraint"]
        if key in seen or key not in rows:
            raise ValueError("unknown or repeated Farkas constraint")
        seen.add(key)
        multiplier = Fraction(term["numerator"], term["denominator"])
        if not multiplier or (key in inequality_keys and multiplier < 0):
            raise ValueError("invalid Farkas multiplier")
        row = rows[key]
        for mask, coefficient in row["coefficients"]:
            coefficients[mask] += multiplier * coefficient
        rhs += multiplier * row["rhs"]
    if any(coefficients.values()) or rhs >= 0:
        raise ValueError("Farkas terms do not produce 0 <= a negative rational")
    claimed = Fraction(certificate["rhs_numerator"], certificate["rhs_denominator"])
    if claimed != rhs:
        raise ValueError("claimed Farkas right-hand side differs")
    return rhs


def solve_marginal_system(system):
    """Return either an exact rational feasible point or a Farkas certificate."""
    variables = {mask: z3.Real(f"u_{index}")
                 for index, mask in enumerate(system["variables"])}
    solver = z3.Solver()
    labels = {}
    all_rows = (*system["inequalities"], *system["equations"])
    for index, row in enumerate(all_rows):
        label = z3.Bool(f"constraint_{index}")
        expression = _linear_expression(variables, row)
        formula = expression <= row["rhs"] if row["relation"] == "le" else (
            expression == row["rhs"]
        )
        solver.assert_and_track(formula, label)
        labels[str(label)] = row
    verdict = solver.check()
    if verdict == z3.sat:
        model = solver.model()
        values = []
        for mask in system["variables"]:
            numerator, denominator = _ratio(
                model.eval(variables[mask], model_completion=True)
            )
            values.append([mask, numerator, denominator])
        return {"status": "marginal_feasible", "values": values}
    if verdict != z3.unsat:
        raise ValueError("one-site marginal solver returned unknown")

    core = [labels[str(label)] for label in solver.unsat_core()]
    multipliers = []
    dual = z3.Solver()
    for index, row in enumerate(core):
        multiplier = z3.Real(f"dual_{index}")
        multipliers.append(multiplier)
        if row["relation"] == "le":
            dual.add(multiplier >= 0)
    for mask in system["variables"]:
        dual.add(z3.Sum([
            multiplier * dict(row["coefficients"]).get(mask, 0)
            for multiplier, row in zip(multipliers, core, strict=True)
        ]) == 0)
    dual.add(z3.Sum([
        multiplier * row["rhs"]
        for multiplier, row in zip(multipliers, core, strict=True)
    ]) <= -1)
    if dual.check() != z3.sat:
        raise ValueError("UNSAT core lacks a rational Farkas witness")
    model = dual.model()
    terms = []
    for multiplier, row in zip(multipliers, core, strict=True):
        numerator, denominator = _ratio(
            model.eval(multiplier, model_completion=True)
        )
        if numerator:
            terms.append({"constraint": row["key"], "numerator": numerator,
                          "denominator": denominator})
    certificate = {"terms": terms, "rhs_numerator": 0, "rhs_denominator": 1}
    rows = {row["key"]: row for row in all_rows}
    rhs = sum(
        Fraction(term["numerator"], term["denominator"])
        * rows[term["constraint"]]["rhs"]
        for term in terms
    )
    certificate["rhs_numerator"] = rhs.numerator
    certificate["rhs_denominator"] = rhs.denominator
    verify_farkas(system, certificate)
    return {"status": "marginal_infeasible", "farkas": certificate}
