"""Exact physical-block union bounds for a fixed library of declared targets."""

from fractions import Fraction

from connectplay.game import DIRECTIONS


def physical_line_catalog(cells, k=7):
    """Every distinct real k-line meeting this one block, without period folding."""
    cells = tuple(tuple(point) for point in cells)
    if len(set(cells)) != len(cells) or k < 1:
        raise ValueError("invalid physical block or line length")
    starts = {(x - offset * dx, y - offset * dy, direction)
              for x, y in cells for direction, (dx, dy) in enumerate(DIRECTIONS)
              for offset in range(k)}
    index = {point: cell for cell, point in enumerate(cells)}
    lines = []
    for x, y, direction in sorted(starts):
        dx, dy = DIRECTIONS[direction]
        mask = 0
        for offset in range(k):
            cell = index.get((x + offset * dx, y + offset * dy))
            if cell is not None:
                mask |= 1 << cell
        lines.append({"start": [x, y], "direction": [dx, dy],
                      "direction_index": direction, "intersection_mask": mask})
    return lines


def policy_capacities(cells, policies, k=7):
    lines = physical_line_catalog(cells, k)
    result = []
    for targets in policies:
        if any(type(target) is not int or target <= 0 or target >> len(cells)
               for target in targets):
            raise ValueError("invalid target for this physical block")
        signature, counts = 0, [0] * len(DIRECTIONS)
        for index, line in enumerate(lines):
            mask = line["intersection_mask"]
            if any(target & mask == target for target in targets):
                signature |= 1 << index
                counts[line["direction_index"]] += 1
        result.append({"total": sum(counts), "by_direction": counts,
                       "covered_line_signature": hex(signature)})
    return lines, result


def rational_record(value):
    value = Fraction(value)
    return {"numerator": value.numerator, "denominator": value.denominator}


def check_weight_witness(capacities, weights, area):
    weights = tuple(Fraction(value) for value in weights)
    if len(weights) != len(DIRECTIONS) or min(weights) < 0 or sum(weights) != 1:
        raise ValueError("weights must be nonnegative and sum to one")
    maxima = [max(sum(weight * count for weight, count in zip(weights, vector, strict=True))
                  for vector in kind) for kind in capacities]
    bound = sum(maxima)
    return {"weights": [rational_record(value) for value in weights],
            "kind_maxima": [rational_record(value) for value in maxima],
            "weighted_capacity_sum": rational_record(bound),
            "full_coverage_required": area * len(capacities),
            "strict_deficit": rational_record(area * len(capacities) - bound),
            "verified": bound < area * len(capacities)}


def directional_witness(capacities, area, timeout_ms=1000):
    """Find any rational separating weights; no LP optimality claim is needed."""
    uniform = check_weight_witness(capacities, [Fraction(1, 4)] * 4, area)
    if uniform["verified"]:
        return {"status": "uniform_witness", **uniform}
    import z3

    solver = z3.Solver()
    solver.set(timeout=timeout_ms)
    weights = z3.Reals("capacity_w0 capacity_w1 capacity_w2 capacity_w3")
    maxima = [z3.Real(f"capacity_maximum_{kind}") for kind in range(len(capacities))]
    solver.add(*(weight >= 0 for weight in weights), z3.Sum(weights) == 1)
    for maximum, kind in zip(maxima, capacities, strict=True):
        for vector in sorted(set(map(tuple, kind))):
            solver.add(maximum >= z3.Sum([count * weight for count, weight
                                         in zip(vector, weights, strict=True)]))
    solver.add(z3.Sum(maxima) < area * len(capacities))
    status = solver.check()
    if status != z3.sat:
        return {"status": str(status), "verified": False,
                "reason_unknown": solver.reason_unknown() if status == z3.unknown else None,
                "claim": "No separating witness returned; this is not a coverage result"}
    model = solver.model()
    exact = []
    for weight in weights:
        value = model.eval(weight, model_completion=True)
        exact.append(Fraction(value.numerator_as_long(), value.denominator_as_long()))
    result = check_weight_witness(capacities, exact, area)
    if not result["verified"]:
        raise ValueError("solver weights failed exact independent rational verification")
    return {"status": "rational_witness", **result}


def audit_grouped_geometry(tiling, policies, k=7):
    if not hasattr(tiling, "groups") or tiling.size * tiling.kind_count != (
            tiling.period[0] * tiling.period[1]):
        raise ValueError("audit requires one equal-area grouped block of each kind per period")
    kinds = []
    for kind in range(tiling.kind_count):
        tile = (0, 0, kind)
        cells = [tiling.unlocate(tile, index) for index in range(tiling.size)]
        if any(tiling.locate(point) != (tile, kind, index)
               for index, point in enumerate(cells)):
            raise ValueError("physical coordinates do not round trip")
        lines, capacities = policy_capacities(cells, policies, k)
        maximum = max(row["total"] for row in capacities)
        kinds.append({"kind": kind, "tile": list(tile), "cells": cells,
                      "lines": lines, "policies": capacities, "maximum_total": maximum,
                      "maximizing_policy_indices": [i for i, row in enumerate(capacities)
                                                    if row["total"] == maximum]})
    required = 4 * tiling.size * tiling.kind_count
    maximum = sum(row["maximum_total"] for row in kinds)
    upper = min(Fraction(1), Fraction(maximum, required))
    witness = directional_witness(
        [[row["by_direction"] for row in kind["policies"]] for kind in kinds], tiling.size)
    return {"area_per_block": tiling.size, "period": list(tiling.period), "k": k,
            "directions": list(DIRECTIONS), "kinds": kinds,
            "capacity_sum": maximum, "full_coverage_line_density": required,
            "union_bound": rational_record(upper),
            "beat_eleven_twelfths_excluded": upper <= Fraction(11, 12),
            "full_coverage_excluded": upper < 1 or witness["verified"],
            "directional_witness": witness,
            "scope": "Any policy assignment or periodic mixture using these complete target sets; "
                     "different blocks may cover the same line, so this is only an upper bound"}
