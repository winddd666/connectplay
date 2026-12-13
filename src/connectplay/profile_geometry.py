"""Finite profile exploration using only a frozen library of target abilities."""

import hashlib
import json
from copy import deepcopy

from connectplay.block_grouped import audit_geometry, decode_tiling
from connectplay.label_transport import protected_lines


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def profile_matrix(templates):
    if len(templates) != 2:
        raise ValueError("two explicitly bound grouping templates are required")
    profiles, seen = [], set()
    for a in range(-3, 4):
        for b in range(-3, 4):
            if (a < 0 or (a == 0 and b < 0)) or (a, b) == (1, 1):
                continue
            profile = [0, a, a + b]
            entry = {"profile_id": len(profiles), "steps": [a, b], "profile": profile,
                     "cases": []}
            for phase in range(4):
                for grouping, template in enumerate(templates):
                    tiling = deepcopy(template)
                    if (tiling["base"]["width"] != 4 or tiling["base"]["profile"] != [0, 1, 2]
                            or tiling["base"]["signs"] != [1, -1]):
                        raise ValueError("unexpected original grouping template")
                    tiling["base"]["profile"] = profile.copy()
                    tiling["base"]["phases"] = [0, phase]
                    identity = digest(tiling)
                    if identity in seen:
                        raise ValueError("duplicate complete tiling in frozen matrix")
                    seen.add(identity)
                    entry["cases"].append({"case_id": 8 * len(profiles) + len(entry["cases"]),
                        "profile_id": len(profiles), "phase": phase, "grouping": grouping,
                        "tiling": tiling, "tiling_sha256": identity})
            profiles.append(entry)
    if len(profiles) != 24 or len(seen) != 192:
        raise ValueError("the declared profile scope changed")
    return profiles


def bbox_lines(cells):
    labels = {tuple(point): index for index, point in enumerate(cells)}
    xs, ys = zip(*cells, strict=True)
    result = []
    for x in range(min(xs) - 6, max(xs) + 7):
        for y in range(min(ys) - 6, max(ys) + 7):
            for direction, (dx, dy) in enumerate(((1, 0), (0, 1), (1, 1), (1, -1))):
                mask = 0
                for step in range(7):
                    label = labels.get((x + step * dx, y + step * dy))
                    if label is not None:
                        mask |= 1 << label
                if mask.bit_count() >= 2:
                    result.append([x, y, direction, mask])
    return result


def shape_projection(cells, policies, *, compare_intervals):
    lines = bbox_lines(cells)
    unique = {target for targets in policies for target in targets}
    cache = {}
    for target in unique:
        hits = [index for index, (_, _, _, mask) in enumerate(lines) if target & mask == target]
        if compare_intervals:
            actual = {tuple(lines[index][:3]) for index in hits}
            if actual != protected_lines(cells, [target], 7):
                raise ValueError("independent interval and bbox target lines disagree")
        cache[target] = sum(1 << index for index in hits)
    signatures = []
    for targets in policies:
        signature = 0
        for target in targets:
            signature |= cache[target]
        signatures.append(signature)
    return lines, signatures


def fold_signatures(lines, signatures, origin, period):
    width, height = period
    ox, oy = origin
    bits = [1 << (4 * (((y + oy) % height) * width + (x + ox) % width) + direction)
            for x, y, direction, _ in lines]
    folded = {}
    for signature in set(signatures):
        remaining, covered = signature, 0
        while remaining:
            bit = remaining & -remaining
            covered |= bits[bit.bit_length() - 1]
            remaining ^= bit
        folded[signature] = covered
    return [folded[signature] for signature in signatures]


def direct_periodic_masks(tiling, policies):
    """Independent global enumeration through actual point ownership and tiles."""
    width, height = tiling.period
    intersections = [[], []]
    for y in range(height):
        for x in range(width):
            for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1)):
                parts = {}
                for step in range(7):
                    tile, kind, label = tiling.locate((x + step * dx, y + step * dy))
                    parts[(tile, kind)] = parts.get((tile, kind), 0) | (1 << label)
                for kind in range(2):
                    intersections[kind].append(tuple(mask for (_, owner), mask in parts.items()
                                                     if owner == kind and mask.bit_count() >= 2))
    unique = {target for family in policies for target in family}
    result = []
    for rows in intersections:
        cache = {target: sum(1 << line for line, masks in enumerate(rows)
                              if any(target & mask == target for mask in masks))
                 for target in unique}
        values = []
        for family in policies:
            mask = 0
            for target in family:
                mask |= cache[target]
            values.append(mask)
        result.append(values)
    return result


def frontier(masks):
    originals = {}
    for index, mask in enumerate(masks):
        originals.setdefault(mask, index)
    kept, dominators = [], {}
    for mask, policy in sorted(originals.items(), key=lambda row: (-row[0].bit_count(), row[0])):
        found = next((i for i, (other, _) in enumerate(kept) if mask & other == mask), None)
        if found is None:
            found = len(kept)
            kept.append((mask, policy))
        dominators[mask] = found
    return {"options": [{"mask": hex(mask), "policy_index": policy} for mask, policy in kept],
            "policy_to_superset_option": [dominators[mask] for mask in masks]}


def exact_two_kind(masks):
    frontiers = [frontier(kind) for kind in masks]
    best, selection, covered = -1, None, None
    for first in frontiers[0]["options"]:
        left = int(first["mask"], 16)
        for second in frontiers[1]["options"]:
            union = left | int(second["mask"], 16)
            if union.bit_count() > best:
                best, covered = union.bit_count(), union
                selection = [first["policy_index"], second["policy_index"]]
    return {"frontiers": frontiers, "coverage": best, "selected_policy_indices": selection,
            "covered_line_mask": hex(covered)}


def verify_finite(masks, proof):
    if len(proof["frontiers"]) != 2:
        raise ValueError("missing finite physical kind")
    kept = []
    for originals, row in zip(masks, proof["frontiers"], strict=True):
        options = row["options"]
        if len(row["policy_to_superset_option"]) != len(originals) or not options:
            raise ValueError("finite frontier omitted original policies")
        values = []
        for option in options:
            index = option["policy_index"]
            if type(index) is not int or not 0 <= index < len(originals):
                raise ValueError("invalid retained original policy")
            mask = int(option["mask"], 16)
            if mask != originals[index]:
                raise ValueError("frontier retained a false physical coverage set")
            values.append(mask)
        for mask, witness in zip(originals, row["policy_to_superset_option"], strict=True):
            if (type(witness) is not int or not 0 <= witness < len(values)
                    or mask & values[witness] != mask):
                raise ValueError("false complete-policy dominance witness")
        kept.append(values)
    optimum = max((left | right).bit_count() for left in kept[0] for right in kept[1])
    first, second = proof["selected_policy_indices"]
    if any(type(value) is not int or not 0 <= value < len(originals)
           for value, originals in zip((first, second), masks, strict=True)):
        raise ValueError("finite selected policy is outside the original index")
    actual = masks[0][first] | masks[1][second]
    if (proof["coverage"] != optimum or actual.bit_count() != optimum
            or proof["covered_line_mask"] != hex(actual)):
        raise ValueError("claimed complete finite optimum differs")
    return optimum


def screen_profile(entry, policies, identities):
    shapes, shape_keys, rows = [], {}, []
    for case in entry["cases"]:
        tiling = decode_tiling(case["tiling"])
        geometry = json.loads(json.dumps(audit_geometry(tiling)))
        if tiling.size != 24 or tiling.kind_count != 2 or tiling.period != (8, 6):
            raise ValueError("profile changed the specified complete tiling")
        positions, projections = [], []
        for kind in range(2):
            cells = [tiling.unlocate((0, 0, kind), label) for label in range(24)]
            ox, oy = cells[0]
            normalized = [[x - ox, y - oy] for x, y in cells]
            key = digest(normalized)
            if key not in shape_keys:
                lines, signatures = shape_projection(normalized, policies, compare_intervals=True)
                shape_keys[key] = len(shapes)
                shapes.append({"cells": normalized, "real_lines": lines,
                               "policy_signatures": [hex(value) for value in signatures]})
            index = shape_keys[key]
            shape = shapes[index]
            signatures = [int(value, 16) for value in shape["policy_signatures"]]
            projections.append(signatures)
            positions.append({"shape_index": index, "origin": [ox, oy]})
        maxima = [max(signature.bit_count() for signature in kind) for kind in projections]
        row = {"case": case, "geometry_audit": geometry, "positions": positions,
               "raw_capacity_maxima": maxima, "raw_capacity_sum": sum(maxima), "finite": None}
        if sum(maxima) <= 176:
            row["status"] = "capacity_upper_bound_at_most_176"
        else:
            masks = [fold_signatures(shapes[pos["shape_index"]]["real_lines"], signatures,
                                     pos["origin"], tiling.period)
                     for pos, signatures in zip(positions, projections, strict=True)]
            row["finite"] = exact_two_kind(masks)
            row["status"] = ("finite_candidate_requires_independent_positive_verification"
                if row["finite"]["coverage"] > 176 else "finite_1x1_maximum_at_most_176")
        rows.append(row)
    return {"schema": "connectplay-profile-geometry-screen-v1", "profile_id": entry["profile_id"],
            "identities": identities, "policy_count": len(policies), "shapes": shapes,
            "cases": rows, "new_game_search_performed": False,
            "scope": "Exact supplied target abilities on the explicit physical tilings; "
                "finite 1x1 failure does not exclude larger strategy periods. "
                "A raw capacity gate is a union bound for this supplied ability family only.",
            "positive_global_defense_claimed": False}


def verify_profile(entry, policies, identities, result):
    if (result["schema"] != "connectplay-profile-geometry-screen-v1"
            or result["profile_id"] != entry["profile_id"] or result["identities"] != identities
            or result["policy_count"] != len(policies)
            or len(result["cases"]) != len(entry["cases"])
            or result["positive_global_defense_claimed"] is not False):
        raise ValueError("profile result changed the frozen scope")
    shapes = []
    for shape in result["shapes"]:
        lines, signatures = shape_projection(shape["cells"], policies, compare_intervals=False)
        if (lines != shape["real_lines"]
                or [hex(value) for value in signatures] != shape["policy_signatures"]):
            raise ValueError("independent bbox policy capacities differ")
        shapes.append((lines, signatures))
    checked = []
    for expected, row in zip(entry["cases"], result["cases"], strict=True):
        if row["case"] != expected:
            raise ValueError("case changed its declared complete tiling")
        tiling = decode_tiling(expected["tiling"])
        if (json.loads(json.dumps(audit_geometry(tiling))) != row["geometry_audit"]
                or len(row["positions"]) != 2):
            raise ValueError("complete grouped tiling audit differs")
        maxima, folded = [], []
        for kind, position in enumerate(row["positions"]):
            shape = result["shapes"][position["shape_index"]]
            lines, signatures = shapes[position["shape_index"]]
            ox, oy = position["origin"]
            actual = [[x + ox, y + oy] for x, y in shape["cells"]]
            if actual != [list(tiling.unlocate((0, 0, kind), label)) for label in range(24)]:
                raise ValueError("normalized projection changed any physical label")
            maxima.append(max(signature.bit_count() for signature in signatures))
            if row["finite"] is not None:
                folded.append(fold_signatures(lines, signatures, position["origin"], tiling.period))
        if maxima != row["raw_capacity_maxima"] or sum(maxima) != row["raw_capacity_sum"]:
            raise ValueError("all-policy raw capacity bound differs")
        coverage = None
        if sum(maxima) <= 176:
            if row["finite"] is not None or row["status"] != "capacity_upper_bound_at_most_176":
                raise ValueError("invalid raw capacity gate")
        else:
            if direct_periodic_masks(tiling, policies) != folded:
                raise ValueError("actual global point ownership differs from periodic folding")
            coverage = verify_finite(folded, row["finite"])
            expected_status = ("finite_candidate_requires_independent_positive_verification"
                               if coverage > 176 else "finite_1x1_maximum_at_most_176")
            if row["status"] != expected_status:
                raise ValueError("finite coverage status differs")
        checked.append({"case_id": expected["case_id"], "status": row["status"],
                        "raw_capacity_sum": sum(maxima), "finite_coverage": coverage})
    return {"verified": True, "profile_id": entry["profile_id"], "cases": checked,
            "complete_physical_policy_signatures": len(shapes) * len(policies),
            "positive_global_defense_claimed": False}
