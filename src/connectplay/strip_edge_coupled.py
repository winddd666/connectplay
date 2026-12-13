"""Two-block four-row strips with an unsplit internal diagonal boundary.

The ordinary strip construction assigns each diagonal 2+2 crossing to one
of its two endpoint blocks.  Here two adjacent width-by-four blocks form one
response cell.  The two internal crossings stay as four-cell targets spanning
both halves.  At the response-cell boundary the two slopes are split so that
each half receives only one two-cell corner target.
"""

from collections import Counter
from itertools import product

from connectplay.strip_defense import DIRECTIONS
from connectplay.strip_periodic import corner_pair_masks, strip_targets_for_corners


def _translate_local_mask(width: int, half: int, mask: int) -> int:
    result = 0
    for index in range(4 * width):
        if mask & (1 << index):
            x, y = index % width, index // width
            result |= 1 << (y * (2 * width) + half * width + x)
    return result


def _mask(width: int, points) -> int:
    return sum(1 << (y * (2 * width) + x) for x, y in points)


def edge_coupled_pair_targets(width: int) -> tuple[int, ...]:
    """Return the target family for one coupled ``(2*width) x 4`` cell.

    The left half owns ``upper_left`` at the response-cell's left boundary;
    the right half owns ``upper_right`` at its right boundary.  The internal
    boundary uses the two unsplit four-cell diagonal crossings.
    """
    if type(width) is not int or not 4 <= width <= 16:
        raise ValueError("half width must be 4 to 16")

    targets = []
    for half, outer_corner in ((0, "upper_left"), (1, "upper_right")):
        local = [*strip_targets_for_corners(width, ()), corner_pair_masks(width)[outer_corner]]
        targets.extend(_translate_local_mask(width, half, target) for target in local)

    targets.extend(
        (
            _mask(width, ((width - 2, 0), (width - 1, 1), (width, 2), (width + 1, 3))),
            _mask(width, ((width + 1, 0), (width, 1), (width - 1, 2), (width - 2, 3))),
        )
    )
    ordered = sorted(set(targets), key=lambda value: (value.bit_count(), value))
    return tuple(
        target
        for target in ordered
        if not any(other != target and other & target == other for other in ordered)
    )


def edge_coupled_pair_parts(width: int) -> dict[str, tuple[int, ...]]:
    """Expose the three exact pieces used by the scope and geometry audits."""
    targets = set(edge_coupled_pair_targets(width))
    left = {
        _translate_local_mask(width, 0, target)
        for target in (
            *strip_targets_for_corners(width, ()),
            corner_pair_masks(width)["upper_left"],
        )
    }
    right = {
        _translate_local_mask(width, 1, target)
        for target in (
            *strip_targets_for_corners(width, ()),
            corner_pair_masks(width)["upper_right"],
        )
    }
    internal = {
        _mask(width, ((width - 2, 0), (width - 1, 1), (width, 2), (width + 1, 3))),
        _mask(width, ((width + 1, 0), (width, 1), (width - 1, 2), (width - 2, 3))),
    }
    return {
        "left": tuple(sorted(left & targets)),
        "right": tuple(sorted(right & targets)),
        "internal_crossings": tuple(sorted(internal & targets)),
    }


def verify_edge_coupled_pair_coverage(width: int) -> dict:
    """Check every physical G7 line modulo the ``(2*width) x 4`` period."""
    targets = edge_coupled_pair_targets(width)
    super_width = 2 * width
    local_sets = [
        frozenset(
            (index % super_width, index // super_width)
            for index in range(4 * super_width)
            if target & (1 << index)
        )
        for target in targets
    ]
    witnesses, missing = [], []
    for x, y, (dx, dy) in product(range(super_width), range(4), DIRECTIONS):
        line = frozenset((x + step * dx, y + step * dy) for step in range(7))
        cells = sorted({(u // super_width, v // 4) for u, v in line})
        found = None
        for cell_x, cell_y in cells:
            for target_index, local in enumerate(local_sets):
                translated = frozenset(
                    (u + cell_x * super_width, v + cell_y * 4) for u, v in local
                )
                if translated <= line:
                    found = {
                        "start": [x, y],
                        "direction": [dx, dy],
                        "response_cell": [cell_x, cell_y],
                        "target_index": target_index,
                    }
                    break
            if found is not None:
                break
        if found is None:
            missing.append({"start": [x, y], "direction": [dx, dy]})
        else:
            witnesses.append(found)
    parts = edge_coupled_pair_parts(width)
    return {
        "width": width,
        "response_cell": [2 * width, 4],
        "area": 8 * width,
        "period": [2 * width, 4],
        "checked": 32 * width,
        "covered": len(witnesses),
        "complete": not missing,
        "target_count": len(targets),
        "target_length_counts": dict(
            sorted(Counter(target.bit_count() for target in targets).items())
        ),
        "half_corner_counts": [
            sum(target.bit_count() == 2 for target in parts[name])
            for name in ("left", "right")
        ],
        "internal_crossing_lengths": [
            target.bit_count() for target in parts["internal_crossings"]
        ],
        "witnesses": witnesses,
        "missing": missing,
    }
