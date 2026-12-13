"""Declared raw-capacity label pricing, independent of any claimed dual bound."""

from connectplay.block_grouped import decode_tiling
from connectplay.label_transport import line_catalog, semantic_sha256, target_family
from connectplay.policy_capacity import physical_line_catalog


def make_raw_question(problem, geometry_sha256, kind, targets, source_index):
    tiling = decode_tiling(problem["tiling"])
    if (tiling.size != 24 or type(kind) is not int or not 0 <= kind < tiling.kind_count
            or len(geometry_sha256) != 64 or problem["line_count"] != 4 * tiling.period[0]
            * tiling.period[1]):
        raise ValueError("complete actual 24-cell geometry required")
    cells = [list(tiling.unlocate((0, 0, kind), i)) for i in range(24)]
    if (cells != problem["kinds"][kind]["cells"]
            or any(tiling.locate(tuple(p)) != ((0, 0, kind), kind, i)
                   for i, p in enumerate(cells))):
        raise ValueError("raw physical labels do not bind the original tiling")
    rows = [row for row in physical_line_catalog(cells)
            if row["intersection_mask"].bit_count() >= 2]
    if [(r["start"][0], r["start"][1], r["direction_index"], r["intersection_mask"])
        for r in rows] != list(line_catalog(cells)):
        raise ValueError("two complete actual seven-line enumerators disagree")
    result = {"schema": "connectplay-raw-label-capacity-question-v1", "size": 24,
        "source_index": source_index, "source_targets": list(target_family(24, targets)),
        "source_geometry_problem_sha256": geometry_sha256,
        "geometry_index": problem["geometry_index"], "tiling": problem["tiling"],
        "kind": kind, "cells": cells, "period": list(tiling.period), "scale": 1,
        "integer_weights": [1] * problem["line_count"], "threshold": 97,
        "lines": [{"start": r["start"], "direction": r["direction_index"],
                   "mask": r["intersection_mask"], "weight": 1} for r in rows],
        "objective": "Number of distinct actual physical seven-lines protected by the "
                     "union of transported source targets",
        "capacity_96_upper_bound_claimed": False, "dual_bound_claimed": False}
    result["question_sha256"] = semantic_sha256(result)
    return result


def verify_raw_question(question, problem, geometry_sha256, kind, targets, source_index):
    expected = make_raw_question(problem, geometry_sha256, kind, targets, source_index)
    if question != expected:
        raise ValueError("raw question changed its exact physical objective or complete source")
