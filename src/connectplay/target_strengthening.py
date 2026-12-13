"""Finite loss-directed modifications of certified joint defensive targets.

The candidate envelope is fixed before oracle calls. Eligibility for dropping
an inherited long target is restricted to independently replayed attacks from
the single-addition phase. Physical line signatures retain coordinates and the
exact part that can take responsibility for each recovered line.
"""

import gzip
import hashlib
import json
from itertools import combinations
from pathlib import Path

from connectplay.block_coverage import line_report, verify_partial
from connectplay.block_grouped import decode_tiling, verify_defense, verify_local_certificate
from connectplay.block_search import LocalGame

SCHEMA = "connectplay-target-strengthening-matrix-v1"


def read_json(path):
    raw = Path(path).read_bytes()
    return json.loads(gzip.decompress(raw) if str(path).endswith(".gz") else raw)


def file_sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical_targets(size, targets):
    return list(LocalGame(size, targets).targets)


def implies(stronger, weaker):
    """Every weaker obligation contains a protected stronger obligation."""
    return all(any(s & w == s for s in stronger) for w in weaker)


def covered_mask(lines, policies):
    value = 0
    for index, line in enumerate(lines):
        if any(target & part["mask"] == target for part in line["parts"]
               for target in policies.get(part["kind"], ())):
            value |= 1 << index
    return value


def indices(value):
    return [index for index in range(value.bit_length()) if value >> index & 1]


def signature(geometry, kind, targets):
    policies = {cert["kind"]: cert["targets"]
                for cert in geometry["baseline"]["certificates"]}
    policies[kind] = targets
    return covered_mask(geometry["lines"], policies)


def candidate_predictions(matrix, seed, targets):
    result = []
    for occurrence in seed["occurrences"]:
        geometry = matrix["geometries"][occurrence["case"]]
        mask = signature(geometry, occurrence["kind"], targets)
        old = int(occurrence["seed_signature"], 16)
        gains = int(occurrence["seed_gain_signature"], 16)
        result.append({"signature": hex(mask), "covered": mask.bit_count(),
                       "gained": (mask & ~old).bit_count(),
                       "lost": (old & ~mask).bit_count(),
                       "strictly_contains_seed": mask != old and mask & old == old,
                       "retains_seed_gains": mask & gains == gains})
    return result


def enumerate_candidates(matrix, seed):
    """Freeze all one/two relevant additions and zero/one old long removals."""
    targets, candidates = seed["targets"], {}
    relevant = [row["mask"] for row in seed["relevant_intersections"]]
    additions = [(target,) for target in relevant] + list(combinations(relevant, 2))
    for removed in [None, *seed["removable_long_targets"]]:
        for added in additions:
            requested = tuple(canonical_targets(
                matrix["size"], [t for t in targets if t != removed] + list(added)))
            if not implies(requested, seed["fixed_gap_targets"]):
                raise ValueError("candidate lost a fixed gap obligation")
            modification = {"removed": removed, "added": list(added),
                            "phase": 1 if removed is None and len(added) == 1 else 2}
            candidates.setdefault(requested, []).append(modification)
    rows = []
    for requested, modifications in sorted(candidates.items()):
        predictions = candidate_predictions(matrix, seed, requested)
        rows.append({"requested": list(requested), "modifications": modifications,
                     "phase": min(row["phase"] for row in modifications),
                     "predictions": predictions})
    rows.sort(key=lambda row: (row["phase"],
                              -sum(p["strictly_contains_seed"] for p in row["predictions"]),
                              -sum(p["retains_seed_gains"] for p in row["predictions"]),
                              -sum(p["covered"] for p in row["predictions"]),
                              row["requested"]))
    for index, row in enumerate(rows):
        row["id"] = f"s{seed['double_gap_index']:03d}-c{index:05d}"
    return rows


def prepare_matrix(frontier_path, index_path, source_root):
    root = Path(source_root)
    frontier, index = read_json(frontier_path), read_json(index_path)
    if file_sha256(frontier_path) != index["source_frontier_sha256"]:
        raise ValueError("cooperative index does not bind the frontier")
    matrix = {"schema": SCHEMA, "size": frontier["size"], "k": frontier["k"],
              "sources": {"frontier": {"path": str(Path(frontier_path).relative_to(root)),
                                       "sha256": file_sha256(frontier_path)},
                          "index": {"path": str(Path(index_path).relative_to(root)),
                                    "sha256": file_sha256(index_path)}},
              "scope": {"max_removed_inherited_targets": 1,
                        "removable_sizes": [3, 4], "max_added_intersections": 2,
                        "relevance": "uncovered changed-kind parts of seed loss lines",
                        "removal_eligibility": "target occurs in replayed single-addition attack",
                        "fixed": "both new cross-block gap obligations remain protected",
                        "unknown_is_exclusion": False},
              "geometries": {}, "seeds": []}
    for item in index["certificates"]:
        number = item["double_gap_index"]
        question = frontier["questions"][number]
        seed = {"double_gap_index": number,
                "targets": canonical_targets(matrix["size"], question["targets"]),
                "proof_source": item, "occurrences": []}
        related, removables, gaps = {}, None, None
        for occurrence in question["occurrences"]:
            case, kind = occurrence["case"], occurrence["kind"]
            paths = [path for path in frontier["parents"] if f"/{case}/" in path]
            if len(paths) != 1:
                raise ValueError("ambiguous source geometry")
            parent = paths[0]
            if case not in matrix["geometries"]:
                if file_sha256(root / parent) != frontier["parents"][parent]:
                    raise ValueError("parent file hash changed")
                record = read_json(root / parent)
                baseline = record["baseline"]
                verify_partial(baseline)
                tiling = decode_tiling(baseline["tiling"])
                lines = line_report(tiling, matrix["k"], [])["gaps"]
                matrix["geometries"][case] = {
                    "parent": {"path": parent, "sha256": frontier["parents"][parent]},
                    "baseline": baseline, "lines": lines,
                    "line_order": "x, then y, then game.DIRECTIONS; coordinates unreduced"}
            geometry = matrix["geometries"][case]
            baseline_policies = {c["kind"]: c["targets"]
                                 for c in geometry["baseline"]["certificates"]}
            original = baseline_policies[kind]
            expected = canonical_targets(matrix["size"],
                                         [t for t in original if t not in occurrence["removed"]]
                                         + occurrence["added"])
            if expected != seed["targets"] or len(occurrence["added"]) != 2:
                raise ValueError("seed is not the declared double-gap modification")
            current_gaps = sorted(occurrence["added"])
            current_removables = sorted(t for t in seed["targets"] if t in original
                                        and t.bit_count() in (3, 4) and t not in current_gaps)
            if gaps is not None and (gaps != current_gaps or removables != current_removables):
                raise ValueError("seed occurrences have different modification scopes")
            gaps, removables = current_gaps, current_removables
            base_mask = covered_mask(geometry["lines"], baseline_policies)
            seed_mask = signature(geometry, kind, seed["targets"])
            lost, gained = base_mask & ~seed_mask, seed_mask & ~base_mask
            occurrence_index = len(seed["occurrences"])
            seed["occurrences"].append({**occurrence,
                "baseline_signature": hex(base_mask), "seed_signature": hex(seed_mask),
                "seed_loss_signature": hex(lost), "seed_gain_signature": hex(gained),
                "lost_line_ids": indices(lost), "gained_line_ids": indices(gained)})
            for line_id in indices(lost):
                for part in geometry["lines"][line_id]["parts"]:
                    mask = part["mask"]
                    if (part["kind"] == kind and mask.bit_count() >= 2
                            and not implies(seed["targets"], [mask])):
                        related.setdefault(mask, []).append({"occurrence": occurrence_index,
                                                             "line_id": line_id,
                                                             "part": part})
        seed["fixed_gap_targets"] = gaps
        seed["removable_long_targets"] = removables
        seed["relevant_intersections"] = [
            {"mask": mask, "witnesses": witnesses} for mask, witnesses in sorted(related.items())]
        seed["candidates"] = enumerate_candidates(matrix, seed)
        matrix["seeds"].append(seed)
    matrix["counts"] = {"seeds": len(matrix["seeds"]),
                        "occurrences": sum(len(s["occurrences"]) for s in matrix["seeds"]),
                        "candidate_queries": sum(len(s["candidates"]) for s in matrix["seeds"]),
                        "single_additions": sum(c["phase"] == 1 for s in matrix["seeds"]
                                                for c in s["candidates"]),
                        "modifications": sum(len(c["modifications"]) for s in matrix["seeds"]
                                             for c in s["candidates"])}
    return matrix


def eligible_modifications(candidate, single_attacks):
    """Return modifications justified by the fixed first-phase attack rule."""
    return [row for row in candidate["modifications"] if row["removed"] is None
            or any(row["removed"] in attack["targets"] for target in row["added"]
                   for attack in single_attacks.get(target, ()))]


def physical_signature(matrix, seed, targets):
    result = []
    for occurrence_id, occurrence in enumerate(seed["occurrences"]):
        geometry = matrix["geometries"][occurrence["case"]]
        mask = signature(geometry, occurrence["kind"], targets)
        old, base = (int(occurrence[key], 16)
                     for key in ("seed_signature", "baseline_signature"))
        acquired = mask & ~old
        witnesses = []
        for line_id in indices(acquired):
            line = geometry["lines"][line_id]
            parts = [{**part, "protected_by": [t for t in targets if t & part["mask"] == t]}
                     for part in line["parts"] if part["kind"] == occurrence["kind"]
                     and any(t & part["mask"] == t for t in targets)]
            witnesses.append({"line_id": line_id, "start": line["start"],
                              "direction": line["direction"], "responsible_parts": parts})
        result.append({"occurrence": occurrence_id, "case": occurrence["case"],
                       "kind": occurrence["kind"], "period": list(decode_tiling(
                           geometry["baseline"]["tiling"]).period),
                       "total": len(geometry["lines"]), "covered": mask.bit_count(),
                       "signature": hex(mask), "covered_line_ids": indices(mask),
                       "gained_from_seed": indices(acquired),
                       "lost_from_seed": indices(old & ~mask),
                       "gained_from_baseline": indices(mask & ~base),
                       "lost_from_baseline": indices(base & ~mask),
                       "responsibility": witnesses})
    return result


def verify_answer(matrix, seed, candidate, answer):
    """Independent proof replay plus fresh physical-coordinate coverage."""
    if answer["candidate_id"] != candidate["id"] or answer["requested"] != candidate["requested"]:
        raise ValueError("answer changed its candidate identity")
    if answer["status"] == "unknown":
        return
    if answer["status"] == "safe":
        cert = answer["certificate"]
        if canonical_targets(matrix["size"], cert["targets"]) != candidate["requested"]:
            raise ValueError("safe answer changed its target obligations")
        verify_defense(matrix["size"], cert)
        expected = physical_signature(matrix, seed, cert["targets"])
        if answer["physical_coverage"] != expected:
            raise ValueError("physical coverage signature mismatch")
        for occurrence, measured in zip(seed["occurrences"], expected, strict=True):
            geometry = matrix["geometries"][occurrence["case"]]
            baseline = geometry["baseline"]
            policies = [c for c in baseline["certificates"] if c["kind"] != occurrence["kind"]]
            policies.append({"kind": occurrence["kind"], **cert})
            report = {**baseline, "certificates": policies,
                      "coverage": line_report(decode_tiling(baseline["tiling"]),
                                              matrix["k"], policies)}
            verify_partial(report)
            if report["coverage"]["covered"] != measured["covered"]:
                raise ValueError("fresh line_report disagrees with signature")
    elif answer["status"] == "unsafe":
        witness = answer["witness"]
        if not implies(candidate["requested"], witness["targets"]):
            raise ValueError("attack is not implied by the requested target family")
        checked = verify_local_certificate(matrix["size"], witness["targets"],
                                           witness["attack"], False)
        if checked != witness["checked_states"]:
            raise ValueError("attack replay count mismatch")
    else:
        raise ValueError("unsupported answer status")
