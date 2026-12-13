"""Complete D4 classes of connected equal-row-width twelve-cell band shapes."""

from itertools import pairwise, product

AREA = 12


def canonical_free_shape(cells):
    """Canonicalize a nonempty finite square-grid shape under translation and D4."""
    points = [tuple(point) for point in cells]
    if not points or len(set(points)) != len(points):
        raise ValueError("a shape must contain distinct points")
    variants = []
    for swap in (False, True):
        for sx in (-1, 1):
            for sy in (-1, 1):
                transformed = [
                    (sx * (y if swap else x), sy * (x if swap else y))
                    for x, y in points
                ]
                xmin = min(x for x, _ in transformed)
                ymin = min(y for _, y in transformed)
                variants.append(tuple(sorted((x - xmin, y - ymin)
                                             for x, y in transformed)))
    return min(variants)


def canonical_d4(cells):
    points = tuple(map(tuple, cells))
    if len(points) != AREA:
        raise ValueError("a twelve-cell shape must contain twelve points")
    return canonical_free_shape(points)


def row_profile_cells(width, profile):
    if (not isinstance(width, int) or width < 1 or not profile
            or width * len(profile) != AREA or profile[0] != 0
            or any(not isinstance(offset, int) for offset in profile)
            or any(abs(right - left) >= width for left, right in pairwise(profile))):
        raise ValueError("invalid connected equal-width twelve-cell row profile")
    return tuple((offset + x, y)
                 for y, offset in enumerate(profile) for x in range(width))


def raw_profiles():
    """All normalized profiles; consecutive rows overlap in at least one column."""
    for width in range(1, AREA + 1):
        if AREA % width:
            continue
        height = AREA // width
        for steps in product(range(1 - width, width), repeat=height - 1):
            profile = [0]
            for step in steps:
                profile.append(profile[-1] + step)
            yield width, tuple(profile)


def shape_classes():
    groups = {}
    for width, profile in raw_profiles():
        key = canonical_d4(row_profile_cells(width, profile))
        groups.setdefault(key, []).append({"width": width, "profile": list(profile)})
    rows = []
    for index, (cells, members) in enumerate(sorted(groups.items())):
        exemplar = members[0]
        rows.append({
            "class_index": index,
            "cells": [list(point) for point in cells],
            "members": members,
            "translation_tiling": {
                "profile": exemplar,
                "basis": [[exemplar["width"], 0],
                          [0, AREA // exemplar["width"]]],
                "covolume": AREA,
            },
        })
    return rows


def verify_shape_scope(rows):
    expected = shape_classes()
    if rows != expected or len(list(raw_profiles())) != 430 or len(rows) != 130:
        raise ValueError("twelve-cell row-profile scope changed")
    for index, row in enumerate(rows):
        if (row["class_index"] != index
                or canonical_d4(row["cells"]) != tuple(map(tuple, row["cells"]))
                or row["translation_tiling"]["covolume"] != AREA):
            raise ValueError("invalid canonical shape class")
        exemplar = row["translation_tiling"]["profile"]
        width, profile = exemplar["width"], tuple(exemplar["profile"])
        if canonical_d4(row_profile_cells(width, profile)) != tuple(map(tuple, row["cells"])):
            raise ValueError("translation-tiling witness belongs to another shape")
    return {"raw_profiles": 430, "shape_classes": 130}
