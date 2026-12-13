"""Exact evidence for arbitrary label-swap proposals, without new game solving."""

import gzip
import hashlib
import json
from fractions import Fraction
from math import lcm

from connectplay.block_grouped import decode_tiling
from connectplay.declared_policy_release import check_release_binding
from connectplay.label_transport import (
    line_catalog,
    map_targets,
    permutation,
    protected_lines,
    semantic_sha256,
    target_family,
)
from connectplay.policy_capacity import physical_line_catalog


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_identity(release_raw, pool_raw, verification_raw, expected):
    for key, raw in (
        ("release", release_raw),
        ("pool", pool_raw),
        ("verification", verification_raw),
    ):
        if sha(raw) != expected[key + "_sha256"]:
            raise ValueError("complete original source bytes differ: " + key)
    release, report = json.loads(release_raw), json.loads(verification_raw)
    basis = check_release_binding(release)
    pool = json.loads(gzip.decompress(pool_raw))
    if pool["size"] != 24 or len(pool["certificates"]) != 1:
        raise ValueError("one complete ordinary 24-cell proof required")
    certificate = pool["certificates"][0]
    identity = semantic_sha256(certificate)
    if (
        identity != release["certificate_semantic_sha256"]
        or identity != expected["certificate_semantic_sha256"]
        or certificate["targets"] != release["targets"]
        or certificate["checked_states"] != release["certificate_checked_states"]
        or certificate["checked_states"] != report["defense_states"]
        or release["policy_file"]["sha256"] != sha(pool_raw)
        or release["source_verification"]["full_report"] != report
        or release["source_verification"]["sha256"] != sha(verification_raw)
        or pool["source_verification_sha256"] != sha(verification_raw)
        or pool["source_result_sha256"] != report["result_sha256"]
        or report["result_sha256"] != release["source_result"]["sha256"]
    ):
        raise ValueError("source pool does not bind the original complete replay")
    return {
        "source_targets": list(target_family(24, certificate["targets"])),
        "source_certificate_sha256": identity,
        "source_proof_states_previously_replayed": certificate["checked_states"],
        "source_pool_sha256": sha(pool_raw),
        "source_release_sha256": sha(release_raw),
        "original_full_replay_sha256": sha(verification_raw),
        "original_full_replay": report,
        "original_verification_basis": basis,
        "full_game_replayed_here": False,
        "source_identity_verified": True,
    }


def make_question(bound_raw, kind, source_targets, source_index):
    bound = json.loads(bound_raw)
    certificate = bound["result"]["certificate"]
    if bound["result"]["status"] not in ("bound_verified", "bound_verified_above_threshold"):
        raise ValueError("an exact proposed weight record is required")
    weights = [Fraction(*q) for q in certificate["weights"]]
    maxima = [Fraction(*q) for q in certificate["kind_maxima"]]
    tiling = decode_tiling(bound["tiling"])
    if (
        tiling.size != 24
        or list(tiling.period) != bound["period"]
        or type(kind) is not int
        or not 0 <= kind < tiling.kind_count
        or len(maxima) != tiling.kind_count
        or len(weights) != certificate["line_count"]
        or any(not 0 <= q <= 1 for q in weights)
    ):
        raise ValueError("incomplete physical kind or exact periodic weights")
    width, height = tiling.period
    if certificate["line_count"] != 4 * width * height or Fraction(
        *certificate["upper_bound"]
    ) != 4 * width * height - sum(weights) + sum(maxima):
        raise ValueError("periodic bound arithmetic differs")
    cells = [list(tiling.unlocate((0, 0, kind), i)) for i in range(24)]
    if any(tiling.locate(tuple(p)) != ((0, 0, kind), kind, i) for i, p in enumerate(cells)):
        raise ValueError("actual cell labels do not round trip")
    scale = lcm(*(q.denominator for q in weights))
    integers = [int(q * scale) for q in weights]
    lines = [r for r in physical_line_catalog(cells) if r["intersection_mask"].bit_count() >= 2]
    if [
        (r["start"][0], r["start"][1], r["direction_index"], r["intersection_mask"]) for r in lines
    ] != list(line_catalog(cells)):
        raise ValueError("independent complete physical line catalogs disagree")
    result = {
        "schema": "connectplay-arbitrary-label-pricing-question-v1",
        "size": 24,
        "source_index": source_index,
        "source_targets": list(target_family(24, source_targets)),
        "bound_sha256": sha(bound_raw),
        "geometry_index": bound["geometry_index"],
        "kind": kind,
        "tiling": bound["tiling"],
        "period": [width, height],
        "cells": cells,
        "scale": scale,
        "integer_weights": integers,
        "threshold": int(maxima[kind] * scale // 1) + 1,
        "kind_maximum": [maxima[kind].numerator, maxima[kind].denominator],
        "lines": [
            {
                "start": r["start"],
                "direction": r["direction_index"],
                "mask": r["intersection_mask"],
                "weight": integers[
                    4 * ((r["start"][1] % height) * width + r["start"][0] % width)
                    + r["direction_index"]
                ],
            }
            for r in lines
        ],
    }
    result["question_sha256"] = semantic_sha256(result)
    return result


def verify_question(question, bound_raw, source_targets):
    expected = make_question(bound_raw, question["kind"], source_targets, question["source_index"])
    if question != expected:
        raise ValueError("frozen question differs from its complete physical and proof sources")


def native_input(size, targets, lines, mappings):
    mappings = [permutation(size, p) for p in mappings]
    rows = [
        f"TRANSPORT_SWAP_V1 {size} {len(lines)} {len(targets)} {len(mappings)}",
        " ".join(map(str, targets)),
    ]
    rows.extend(f"{line['mask']} {line['weight']}" for line in lines)
    rows.extend(" ".join(map(str, p)) for p in mappings)
    return ("\n".join(rows) + "\n").encode()


def independent_score(question, targets):
    targets = target_family(24, targets)
    actual = protected_lines(question["cells"], targets)
    box = {
        (x, y, d)
        for x, y, d, mask in line_catalog(question["cells"])
        if any(target & mask == target for target in targets)
    }
    if actual != box:
        raise ValueError("independent bbox and target-interval coverage differ")
    width, height = question["period"]
    weights = question["integer_weights"]
    directions = [
        sum(
            weights[4 * ((y % height) * width + x % width) + d]
            for x, y, d in actual
            if d == direction
        )
        for direction in range(4)
    ]
    return {
        "raw": len(actual),
        "score": sum(directions),
        "weighted_directions": directions,
        "protected_real_lines": [list(line) for line in sorted(actual)],
        "bbox_interval_sets_equal": True,
    }


def verify_proposal(question, proposal, source):
    if question["source_targets"] != source["source_targets"]:
        raise ValueError("question has another original complete proof target family")
    mapping = permutation(24, proposal["permutation"])
    targets = map_targets(24, source["source_targets"], mapping)
    reverse = {new: old for old, new in enumerate(mapping)}
    restored = {frozenset(reverse[i] for i in range(24) if target >> i & 1) for target in targets}
    original = {
        frozenset(i for i in range(24) if target >> i & 1) for target in source["source_targets"]
    }
    if restored != original:
        raise ValueError("inverse target transport lost an original winning condition")
    score = independent_score(question, targets)
    if score["score"] != proposal["score"] or score["raw"] != proposal["raw"]:
        raise ValueError("native proposal's real line union or score is incorrect")
    return {
        "verified": True,
        "verification_kind": (
            "prior-full-replay-bytes+source-identity+exact-bijection+physical-bbox-v1"
        ),
        "size": 24,
        "targets": list(targets),
        "permutation": list(mapping),
        "source": source,
        "question_sha256": question["question_sha256"],
        "proposal_sha256": semantic_sha256(proposal),
        "physical_score": score,
        "threshold_reached": score["score"] >= question["threshold"],
        "full_game_replayed_here": False,
        "ordinary_same_label_checker_format": False,
        "complete_global_defense_claimed": False,
        "unsuccessful_search_is_not_an_exclusion": True,
    }
