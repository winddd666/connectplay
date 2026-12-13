"""Periodic assignments of the ambiguous corner targets in four-row strips.

The fixed ``width x 4`` block construction has four possible two-cell corner
targets.  For each diagonal slope and each vertical boundary between blocks,
one of the two adjacent targets is sufficient.  This module represents those
choices explicitly and checks the resulting heterogeneous periodic tiling in
physical coordinates.
"""

from itertools import product

from connectplay.strip_defense import DIRECTIONS, strip_targets

CORNER_LABELS = ("upper_left", "upper_right", "lower_left", "lower_right")

_REFLECT_X = {
    "upper_left": "upper_right",
    "upper_right": "upper_left",
    "lower_left": "lower_right",
    "lower_right": "lower_left",
}
_REFLECT_Y = {
    "upper_left": "lower_left",
    "upper_right": "lower_right",
    "lower_left": "upper_left",
    "lower_right": "upper_right",
}


def corner_pair_masks(width):
    """Return the four two-cell corner targets in a ``width x 4`` block."""
    if type(width) is not int or not 4 <= width <= 16:
        raise ValueError("strip width must be 4 to 16")

    def mask(points):
        return sum(1 << (y * width + x) for x, y in points)

    return {
        "upper_left": mask(((1, 0), (0, 1))),
        "upper_right": mask(((width - 2, 0), (width - 1, 1))),
        "lower_left": mask(((0, 2), (1, 3))),
        "lower_right": mask(((width - 1, 2), (width - 2, 3))),
    }


def reflect_x_mask(width, mask):
    """Reflect a valid block mask across the block's vertical midline."""
    if type(width) is not int or not 4 <= width <= 16:
        raise ValueError("strip width must be 4 to 16")
    if type(mask) is not int or mask <= 0 or mask >> (4 * width):
        raise ValueError("invalid strip mask")
    reflected = 0
    for index in range(4 * width):
        if mask & (1 << index):
            x, y = index % width, index // width
            reflected |= 1 << (y * width + width - 1 - x)
    return reflected


def strip_targets_for_corners(width, corners):
    """Build the fixed strip family with an arbitrary corner-target subset."""
    corners = frozenset(corners)
    if not corners <= set(CORNER_LABELS):
        raise ValueError("unknown corner target")
    # The published upper convention contains exactly two length-two targets.
    # All fixed targets have length at least three, so this removes only the
    # two assignment-dependent targets before adding the requested subset.
    fixed = [mask for mask in strip_targets(width, "upper") if mask.bit_count() != 2]
    masks = corner_pair_masks(width)
    ordered = sorted(
        {*fixed, *(masks[label] for label in corners)},
        key=lambda mask: (mask.bit_count(), mask),
    )
    return tuple(
        mask
        for mask in ordered
        if not any(other != mask and other & mask == other for other in ordered)
    )


def assignment_from_edge_choices(plus_left, minus_left):
    """Convert periodic boundary orientations to local corner target sets.

    Entry ``i`` describes the boundary from block ``i`` to block ``i+1``.
    A true value assigns that boundary's target to its left block.  Every
    boundary and slope is assigned to exactly one endpoint.
    """
    plus_left = tuple(plus_left)
    minus_left = tuple(minus_left)
    if not plus_left or len(plus_left) != len(minus_left):
        raise ValueError("edge-choice periods must have the same positive length")
    if any(type(value) is not bool for value in plus_left + minus_left):
        raise ValueError("edge choices must be booleans")
    period = [set() for _ in plus_left]
    size = len(period)
    for index in range(size):
        if plus_left[index]:
            period[index].add("upper_right")
        else:
            period[(index + 1) % size].add("lower_left")
        if minus_left[index]:
            period[index].add("lower_right")
        else:
            period[(index + 1) % size].add("upper_left")
    return tuple(frozenset(corners) for corners in period)


def verify_corner_period(period):
    """Check the two necessary and sufficient 2+2 boundary conditions."""
    period = tuple(frozenset(corners) for corners in period)
    if not period or any(not corners <= set(CORNER_LABELS) for corners in period):
        raise ValueError("invalid corner period")
    missing = []
    for index, left in enumerate(period):
        right = period[(index + 1) % len(period)]
        if "upper_right" not in left and "lower_left" not in right:
            missing.append({"boundary": index, "slope": 1})
        if "lower_right" not in left and "upper_left" not in right:
            missing.append({"boundary": index, "slope": -1})
    return {"period": len(period), "complete": not missing, "missing": missing}


def verify_periodic_strip_coverage(width, period):
    """Independently check all physical seven-lines modulo a corner period."""
    period = tuple(frozenset(corners) for corners in period)
    simple = verify_corner_period(period)
    families = tuple(
        tuple(
            frozenset((index % width, index // width) for index in range(4 * width)
                      if mask & (1 << index))
            for mask in strip_targets_for_corners(width, corners)
        )
        for corners in period
    )
    super_width = len(period) * width
    witnesses, missing = [], []
    for x, y, (dx, dy) in product(range(super_width), range(4), DIRECTIONS):
        line = frozenset((x + step * dx, y + step * dy) for step in range(7))
        blocks = sorted({(u // width, v // 4) for u, v in line})
        found = None
        for block_x, block_y in blocks:
            family = families[block_x % len(period)]
            for target_index, cells in enumerate(family):
                translated = frozenset(
                    (u + block_x * width, v + block_y * 4) for u, v in cells
                )
                if translated <= line:
                    found = {
                        "start": [x, y],
                        "direction": [dx, dy],
                        "block": [block_x, block_y],
                        "block_type": block_x % len(period),
                        "target_index": target_index,
                    }
                    break
            if found is not None:
                break
        if found is None:
            missing.append({"start": [x, y], "direction": [dx, dy]})
        else:
            witnesses.append(found)
    return {
        "width": width,
        "height": 4,
        "corner_period": len(period),
        "total": super_width * 16,
        "covered": len(witnesses),
        "complete": not missing,
        "corner_conditions_complete": simple["complete"],
        "target_counts": [len(family) for family in families],
        "witnesses": witnesses,
        "missing": missing,
    }


def transform_corner_set(corners, transform):
    """Apply one rectangle symmetry to a local corner subset."""
    corners = frozenset(corners)
    if not corners <= set(CORNER_LABELS):
        raise ValueError("unknown corner target")
    if transform == "identity":
        mapping = {label: label for label in CORNER_LABELS}
    elif transform == "reflect_x":
        mapping = _REFLECT_X
    elif transform == "reflect_y":
        mapping = _REFLECT_Y
    elif transform == "rotate_180":
        mapping = {label: _REFLECT_Y[_REFLECT_X[label]] for label in CORNER_LABELS}
    else:
        raise ValueError("unknown rectangle symmetry")
    return frozenset(mapping[label] for label in corners)


def local_corner_orbit_key(corners):
    """Canonicalize a local subset under the four rectangle symmetries."""
    corners = frozenset(corners)
    images = []
    for transform in ("identity", "reflect_x", "reflect_y", "rotate_180"):
        image = transform_corner_set(corners, transform)
        images.append(tuple(label in image for label in CORNER_LABELS))
    return min(images)


def periodic_corner_orbit_key(period):
    """Canonicalize a period under translation and rectangle reflections."""
    period = tuple(frozenset(corners) for corners in period)
    verify_corner_period(period)
    candidates = []
    for vertical in (False, True):
        sequence = tuple(
            transform_corner_set(corners, "reflect_y") if vertical else corners
            for corners in period
        )
        for horizontal in (False, True):
            image = (
                tuple(transform_corner_set(corners, "reflect_x") for corners in reversed(sequence))
                if horizontal
                else sequence
            )
            for shift in range(len(period)):
                shifted = image[shift:] + image[:shift]
                candidates.append(
                    tuple(tuple(label in corners for label in CORNER_LABELS) for corners in shifted)
                )
    return min(candidates)


def enumerate_minimal_corner_periods(period):
    """Enumerate exact-one endpoint assignments, reduced by geometry symmetry."""
    if type(period) is not int or period <= 0:
        raise ValueError("period must be positive")
    representatives = {}
    for choices in product((False, True), repeat=2 * period):
        assignment = assignment_from_edge_choices(choices[:period], choices[period:])
        key = periodic_corner_orbit_key(assignment)
        representatives.setdefault(key, assignment)
    return tuple(representatives[key] for key in sorted(representatives))
