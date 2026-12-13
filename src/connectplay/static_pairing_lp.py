"""Exact certificates for declared policies plus all static pairings.

The checker uses only integers, sets and Fraction inequalities. It does not
import a numerical optimizer or the sparse LP assembly. Actual geometry is
verified by the calling artifact reader before supplying intersection masks.
"""

import hashlib
import json
from fractions import Fraction
from itertools import combinations

FORMAT = "connectplay-static-pairing-extended-dual-v1"


def semantic_sha256(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def rational(value):
    if isinstance(value, Fraction):
        return value
    if type(value) is int:
        return Fraction(value)
    if (
        not isinstance(value, list)
        or len(value) != 2
        or any(type(v) is not int for v in value)
        or value[1] <= 0
    ):
        raise ValueError("an exact rational integer pair is required")
    return Fraction(value[0], value[1])


def encoded(value):
    value = Fraction(value)
    return [value.numerator, value.denominator]


def validate_problem(problem):
    size, count = problem.get("size"), problem.get("line_count")
    if type(size) is not int or not 2 <= size <= 64 or size % 2:
        raise ValueError("static pairing requires an even complete board")
    if (
        type(count) is not int
        or count < 1
        or not isinstance(problem.get("kinds"), list)
        or not problem["kinds"]
    ):
        raise ValueError("a positive line count and complete physical kinds are required")
    for kind in problem["kinds"]:
        masks, residues, policies = (
            kind.get("line_masks"),
            kind.get("residues"),
            kind.get("policy_signatures"),
        )
        if (
            not isinstance(masks, list)
            or not isinstance(residues, list)
            or len(masks) != len(residues)
            or not isinstance(policies, list)
            or not policies
        ):
            raise ValueError("one residue per distinct actual line and declared abilities required")
        if any(type(m) is not int or m <= 0 or m >> size or m.bit_count() < 2 for m in masks):
            raise ValueError("invalid complete-block intersection")
        if any(type(r) is not int or not 0 <= r < count for r in residues):
            raise ValueError("actual line has an invalid periodic residue")
        if any(type(p) is not int or p < 0 or p >> len(masks) for p in policies):
            raise ValueError("declared ability references an absent actual line")


def weighted_signature(signature, residues, weights):
    value = Fraction(0)
    while signature:
        bit = signature & -signature
        value += weights[residues[bit.bit_length() - 1]]
        signature ^= bit
    return value


def check_dual(problem, certificate):
    """Check local matching duals and the global coverage inequality exactly."""
    validate_problem(problem)
    if certificate.get("format") != FORMAT or certificate.get("problem_sha256") != semantic_sha256(
        problem
    ):
        raise ValueError("extended bound identity differs from its complete problem")
    count, size = problem["line_count"], problem["size"]
    weights = [rational(v) for v in certificate.get("weights", [])]
    if len(weights) != count or any(not 0 <= q <= 1 for q in weights):
        raise ValueError("global weights must be in the exact interval [0,1]")
    locals_ = certificate.get("local_duals")
    if not isinstance(locals_, list) or len(locals_) != len(problem["kinds"]):
        raise ValueError("a complete dual for every physical kind is required")
    total, reports = Fraction(count) - sum(weights), []
    for number, (kind, local) in enumerate(zip(problem["kinds"], locals_, strict=True)):
        a, b, u = ([rational(v) for v in local.get(key, [])] for key in ("a", "b", "u"))
        t = rational(local.get("t"))
        masks, residues = kind["line_masks"], kind["residues"]
        if len(a) != len(masks) or len(b) != len(masks) or len(u) != size:
            raise ValueError("local dual omits an actual line or cell")
        if t < 0 or any(v < 0 for v in a + b + u):
            raise ValueError("all local dual variables must be nonnegative")
        for i, residue in enumerate(residues):
            if a[i] + b[i] < weights[residue]:
                raise ValueError("a real line has insufficient dual weight")
        pair_checks = 0
        for first, second in combinations(range(size), 2):
            required = sum(
                (
                    value
                    for mask, value in zip(masks, b, strict=True)
                    if mask >> first & 1 and mask >> second & 1
                ),
                Fraction(0),
            )
            if u[first] + u[second] < required:
                raise ValueError("a complete cell pair violates the local matching dual")
            pair_checks += 1
        d = sum(a) + sum(u)
        if t < d:
            raise ValueError("kind maximum is below its matching relaxation bound")
        declared = max(
            weighted_signature(signature, residues, weights)
            for signature in set(kind["policy_signatures"])
        )
        if t < declared:
            raise ValueError("a declared policy exceeds its kind maximum")
        total += t
        reports.append(
            {
                "kind": number,
                "actual_line_constraints": len(masks),
                "pair_constraints": pair_checks,
                "cell_variables": size,
                "declared_policy_count": len(kind["policy_signatures"]),
                "distinct_declared_abilities": len(set(kind["policy_signatures"])),
                "matching_relaxation_bound": encoded(d),
                "declared_policy_maximum": encoded(declared),
                "kind_bound": encoded(t),
            }
        )
    if rational(certificate.get("upper_bound")) != total:
        raise ValueError("claimed global objective differs from exact dual arithmetic")
    return {
        "verified": True,
        "upper_bound": encoded(total),
        "density_upper_bound": encoded(total / count),
        "kinds": reports,
        "all_static_pairings_included": True,
        "arbitrary_dynamic_safe_policies_included": False,
        "positive_construction_claimed": False,
    }


def check_fractional_witness(kind, size, weights, pair_values, line_values):
    """Independent exact primal control, including fractional odd-cycle examples."""
    pairs = list(combinations(range(size), 2))
    if len(pair_values) != len(pairs) or len(line_values) != len(kind["line_masks"]):
        raise ValueError("incomplete fractional matching control")
    x, y = [rational(v) for v in pair_values], [rational(v) for v in line_values]
    weights = [rational(v) for v in weights]
    if any(v < 0 for v in x) or any(not 0 <= v <= 1 for v in y):
        raise ValueError("invalid primal nonnegativity or per-line OR cap")
    for cell in range(size):
        if sum(v for pair, v in zip(pairs, x, strict=True) if cell in pair) > 1:
            raise ValueError("fractional pair occupancy exceeds one cell")
    for mask, hit in zip(kind["line_masks"], y, strict=True):
        contained = sum(
            v for (a, b), v in zip(pairs, x, strict=True) if mask >> a & 1 and mask >> b & 1
        )
        if hit > contained:
            raise ValueError("fractional line coverage is unsupported")
    return sum((hit * weights[r] for hit, r in zip(y, kind["residues"], strict=True)), Fraction(0))


def certificate_from_values(problem, weights, local_values):
    """Propose exact values; the separate checker always validates the result."""
    total = Fraction(problem["line_count"]) - sum(weights)
    rows = []
    for a, b, u, t in local_values:
        rows.append(
            {
                "a": list(map(encoded, a)),
                "b": list(map(encoded, b)),
                "u": list(map(encoded, u)),
                "t": encoded(t),
            }
        )
        total += t
    result = {
        "format": FORMAT,
        "problem_sha256": semantic_sha256(problem),
        "weights": list(map(encoded, weights)),
        "local_duals": rows,
        "upper_bound": encoded(total),
    }
    check_dual(problem, result)
    return result
