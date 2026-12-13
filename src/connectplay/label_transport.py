"""Exact label-bijection proof transport and physical embedding measurements.

A permutation maps old labels to new labels. Source safety is never inferred
from a geometric score. Full verification replays the unchanged source proof;
the bijection then transports every legal move, target and reply.
"""

import hashlib
import json
from itertools import product

FORMAT = "connectplay-label-permutation-defense-v1"
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))
D4 = (
    (1, 0, 0, 1),
    (0, -1, 1, 0),
    (-1, 0, 0, -1),
    (0, 1, -1, 0),
    (-1, 0, 0, 1),
    (1, 0, 0, -1),
    (0, 1, 1, 0),
    (0, -1, -1, 0),
)


def semantic_sha256(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def permutation(size, values):
    if (
        type(size) is not int
        or not 2 <= size <= 64
        or size % 2
        or not isinstance(values, (list, tuple))
        or len(values) != size
        or any(type(v) is not int for v in values)
        or set(values) != set(range(size))
    ):
        raise ValueError("labels must be an exact bijection of the complete even board")
    return tuple(values)


def target_family(size, targets):
    if not isinstance(targets, (list, tuple)) or any(
        type(t) is not int or t <= 0 or t >> size for t in targets
    ):
        raise ValueError("invalid complete source target family")
    return tuple(sorted(set(targets), key=lambda t: (t.bit_count(), t)))


def map_targets(size, targets, mapping):
    mapping = permutation(size, mapping)
    targets = target_family(size, targets)
    return target_family(
        size, [sum(1 << mapping[i] for i in range(size) if target >> i & 1) for target in targets]
    )


def inverse(mapping):
    mapping = permutation(len(mapping), mapping)
    result = [0] * len(mapping)
    for old, new in enumerate(mapping):
        result[new] = old
    return tuple(result)


def compose(first, second):
    """Apply first, then second; both are old-to-new label maps."""
    first = permutation(len(first), first)
    second = permutation(len(first), second)
    return tuple(second[value] for value in first)


def make_transport(size, source_certificate, mapping):
    mapping = permutation(size, mapping)
    source_targets = target_family(size, source_certificate["targets"])
    return {
        "format": FORMAT,
        "size": size,
        "defender": True,
        "source_certificate_sha256": semantic_sha256(source_certificate),
        "source_targets": list(source_targets),
        "permutation": list(mapping),
        "targets": list(map_targets(size, source_targets, mapping)),
    }


def verify_transport_identity(size, targets, record, source_certificate):
    """Check the theorem's identity premise; this function does NOT prove safety."""
    if not isinstance(record, dict) or not isinstance(source_certificate, dict):
        raise ValueError("transport needs a record and the full source certificate")
    mapping = permutation(size, record.get("permutation"))
    if (
        record.get("format") != FORMAT
        or type(record.get("size")) is not int
        or record["size"] != size
        or record.get("defender") is not True
        or semantic_sha256(source_certificate) != record.get("source_certificate_sha256")
    ):
        raise ValueError("source proof or transported-game identity differs")
    source = target_family(size, source_certificate.get("targets"))
    if tuple(record.get("source_targets", ())) != source:
        raise ValueError("declared source targets differ from the full original proof")
    expected = tuple(
        sorted(
            {sum(1 << mapping[i] for i in range(size) if mask & (1 << i)) for mask in source},
            key=lambda t: (t.bit_count(), t),
        )
    )
    if tuple(record.get("targets", ())) != expected or target_family(size, targets) != expected:
        raise ValueError("transported targets are not the exact image of source targets")
    # Independently invert each target as sets rather than reusing map_targets.
    reverse = {new: old for old, new in enumerate(mapping)}
    preimages = {frozenset(reverse[i] for i in range(size) if t & (1 << i)) for t in expected}
    original = {frozenset(i for i in range(size) if t & (1 << i)) for t in source}
    if preimages != original:
        raise ValueError("transported target inverse does not recover the source")
    return {
        "identity_verified": True,
        "source_safety_replay_required": True,
        "permutation": list(mapping),
        "source_certificate_sha256": record["source_certificate_sha256"],
    }


def verify_transport(size, targets, record, source_certificate):
    """Replay the original full safe proof, then apply the exact bijection theorem."""
    from connectplay.block_grouped import verify_defense

    verify_transport_identity(size, targets, record, source_certificate)
    states = verify_defense(size, source_certificate)
    return {
        "verified": True,
        "source_proof_replayed_states": states,
        "source_certificate_sha256": record["source_certificate_sha256"],
        "transported_targets_sha256": semantic_sha256(record["targets"]),
    }


def validated_cells(cells):
    if (
        not isinstance(cells, (list, tuple))
        or not cells
        or any(
            not isinstance(point, (list, tuple))
            or len(point) != 2
            or any(type(v) is not int for v in point)
            for point in cells
        )
    ):
        raise ValueError("invalid integer physical coordinates")
    result = tuple(map(tuple, cells))
    if len(set(result)) != len(result):
        raise ValueError("physical labels occupy duplicate cells")
    return result


def d4_mapping(source_cells, destination_cells, matrix):
    """Return the exact coordinate-induced label map, or None if shapes differ."""
    source, destination = validated_cells(source_cells), validated_cells(destination_cells)
    matrix = tuple(matrix)
    if len(source) != len(destination) or matrix not in D4:
        raise ValueError("D4 transport requires equally sized actual blocks")
    a, b, c, d = matrix
    moved = [(a * x + b * y, c * x + d * y) for x, y in source]
    shift = (
        min(x for x, _ in destination) - min(x for x, _ in moved),
        min(y for _, y in destination) - min(y for _, y in moved),
    )
    moved = [(x + shift[0], y + shift[1]) for x, y in moved]
    if set(moved) != set(destination):
        return None
    lookup = {point: i for i, point in enumerate(destination)}
    mapping = permutation(len(source), [lookup[point] for point in moved])
    return {"matrix": list(matrix), "translation": list(shift), "permutation": list(mapping)}


def protected_lines(cells, targets, k=7):
    """Enumerate true starts from collinearity intervals, without periodic folding."""
    cells = validated_cells(cells)
    targets = target_family(len(cells), targets)
    if type(k) is not int or k < 2:
        raise ValueError("invalid winning-line length")
    covered = set()
    for target in targets:
        points = [point for i, point in enumerate(cells) if target >> i & 1]
        for direction, (dx, dy) in enumerate(DIRECTIONS):
            parameters = [y if dx == 0 else x for x, y in points]
            offsets = {x if dx == 0 else y - dy * x for x, y in points}
            if len(offsets) != 1:
                continue
            offset = next(iter(offsets))
            for start in range(max(parameters) - k + 1, min(parameters) + 1):
                x, y = (offset, start) if dx == 0 else (start, dy * start + offset)
                covered.add((x, y, direction))
    return covered


def line_catalog(cells, k=7, *, minimum_intersection=2):
    """Independent brute coordinate box used for verification and fast mask scoring."""
    cells = validated_cells(cells)
    if (
        type(k) is not int
        or k < 2
        or type(minimum_intersection) is not int
        or not 1 <= minimum_intersection <= len(cells)
    ):
        raise ValueError("invalid full line catalog request")
    labels = {point: i for i, point in enumerate(cells)}
    xmin, xmax = min(x for x, _ in cells), max(x for x, _ in cells)
    ymin, ymax = min(y for _, y in cells), max(y for _, y in cells)
    result = []
    for x, y, direction in product(
        range(xmin - k + 1, xmax + k), range(ymin - k + 1, ymax + k), range(4)
    ):
        dx, dy = DIRECTIONS[direction]
        intersection = {
            labels[(x + j * dx, y + j * dy)] for j in range(k) if (x + j * dx, y + j * dy) in labels
        }
        if len(intersection) >= minimum_intersection:
            result.append((x, y, direction, sum(1 << i for i in intersection)))
    return tuple(result)


def score(cells, targets, period, weights, k=7):
    if (
        not isinstance(period, (list, tuple))
        or len(period) != 2
        or any(type(v) is not int or v <= 0 for v in period)
        or len(weights) != 4 * period[0] * period[1]
        or any(type(v) is not int or v not in (0, 1) for v in weights)
    ):
        raise ValueError("invalid complete periodic binary line weights")
    lines = protected_lines(cells, targets, k)
    width, height = period
    weighted = sorted(
        line
        for line in lines
        if weights[4 * ((line[1] % height) * width + line[0] % width) + line[2]]
    )
    return {
        "capacity": len(lines),
        "by_direction": [sum(t[2] == d for t in lines) for d in range(4)],
        "weighted_score": len(weighted),
        "weighted_real_lines": [list(t) for t in weighted],
        "protected_real_lines": [list(t) for t in sorted(lines)],
    }
