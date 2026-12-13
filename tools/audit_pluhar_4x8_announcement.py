"""Cold-audit the 4x8 local game announced in Oberwolfach Report 20/2007.

The target construction below is a direct coordinate transcription of the four
small diagrams on report page 1097.  It deliberately does not import the strip
geometry or residual-proof checkers used to produce the candidate attack.
"""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from itertools import product
from pathlib import Path


PDF_SHA256 = "768fe59dc4e9afbe9b4cd04d87374ef456f0823d4c0d90a80c9b13f179e1bc45"
NATIVE_SHA256 = "b6fe59509c2bb1412d2bbb17fa1a72c5e786ca62eb2ab98928284855cd7888db"
NATIVE_SOURCE_SHA256 = "23ef71cbf8502ee3dd8bf01318a1887419e981b129e56a9bad3c9ce89a18bd5b"
BASIC_NATIVE_SHA256 = "cea2593c5b0354b3c1380773f7779146aaef71c1687ba358a9918798d97589cb"
BASIC_SOURCE_SHA256 = "d4ccf2d2a69a3773f36f6c677876a52f0f11a9b723d2f1d1a04393ff0eccd3b8"
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def mask(points):
    return sum(1 << (8 * y + x) for x, y in points)


def published_targets():
    """Transcribe the connected strokes in the four page-1097 diagrams."""
    targets = []

    # The first diagram has two horizontal four-cell strokes in every row.
    for y in range(4):
        targets.append(mask((x, y) for x in range(4)))
        targets.append(mask((x, y) for x in range(4, 8)))

    # The second diagram has one vertical four-cell stroke in every column.
    for x in range(8):
        targets.append(mask((x, y) for y in range(4)))

    # Each diagonal diagram has five four-cell strokes and two three-cell
    # boundary strokes.  The final isolated stroke joins the two lower corner
    # cells, as visible in the vector rendering of the report.
    for start in range(5):
        targets.append(mask((start + y, y) for y in range(4)))
        targets.append(mask((start + 3 - y, y) for y in range(4)))
    targets.extend((
        mask(((2, 0), (1, 1), (0, 2))),
        mask(((0, 1), (1, 2), (2, 3))),
        mask(((5, 0), (6, 1), (7, 2))),
        mask(((7, 1), (6, 2), (5, 3))),
        mask(((0, 2), (1, 3))),
        mask(((7, 2), (6, 3))),
    ))
    ordered = tuple(sorted(set(targets), key=lambda value: (value.bit_count(), value)))
    if len(ordered) != 32:
        raise ValueError("the page-1097 transcription no longer has 32 targets")
    return ordered


def orientation_targets(corner):
    """Return the three alternative placements of the two ambiguous strokes."""
    fixed = tuple(value for value in published_targets() if value.bit_count() != 2)
    pairs = {
        "upper": (((6, 0), (7, 1)), ((1, 0), (0, 1))),
        "lower": (((0, 2), (1, 3)), ((7, 2), (6, 3))),
        "left": (((0, 2), (1, 3)), ((1, 0), (0, 1))),
        "right": (((6, 0), (7, 1)), ((7, 2), (6, 3))),
    }
    if corner not in pairs:
        raise ValueError("unknown orientation control")
    return tuple(sorted((*fixed, *(mask(pair) for pair in pairs[corner])),
                        key=lambda value: (value.bit_count(), value)))


def locate(point):
    """Locate a point in T+i(8,0)+j(4,4), returning tile and local cell."""
    x, y = point
    j = y // 4
    shifted_x = x - 4 * j
    i = shifted_x // 8
    return (i, j), (shifted_x % 8, y % 4)


def unlocate(tile, cell):
    i, j = tile
    x, y = cell
    return 8 * i + 4 * j + x, 4 * j + y


def audit_geometry(targets):
    local = tuple(
        frozenset((index % 8, index // 8) for index in range(32) if value >> index & 1)
        for value in targets
    )
    # Check a finite patch directly before using the coordinate formula for
    # the line-orbit audit.
    owners = {}
    for i, j in product(range(-2, 3), repeat=2):
        for x, y in product(range(8), range(4)):
            point = unlocate((i, j), (x, y))
            if point in owners:
                raise ValueError("published lattice tiles overlap")
            owners[point] = ((i, j), (x, y))
            if locate(point) != owners[point]:
                raise ValueError("published lattice inverse differs")
    for x, y in product(range(-12, 13), repeat=2):
        tile, cell = locate((x, y))
        if unlocate(tile, cell) != (x, y):
            raise ValueError("published lattice leaves a hole")

    def uncovered(without=None):
        family = tuple(cells for index, cells in enumerate(local) if index != without)
        missing = []
        witnesses = []
        for x, y, direction in product(range(8), range(4), DIRECTIONS):
            dx, dy = direction
            line = frozenset((x + step * dx, y + step * dy) for step in range(7))
            found = None
            for tile in sorted({locate(point)[0] for point in line}):
                for target_index, cells in enumerate(family):
                    translated = frozenset(unlocate(tile, cell) for cell in cells)
                    if translated <= line:
                        found = {"tile": list(tile), "target": target_index}
                        break
                if found is not None:
                    break
            row = {"start": [x, y], "direction": list(direction)}
            if found is None:
                missing.append(row)
            else:
                witnesses.append({**row, **found})
        return missing, witnesses

    missing, witnesses = uncovered()
    if missing or len(witnesses) != 128:
        raise ValueError("transcribed family does not cover every sheared-lattice line orbit")
    removal_missing = [len(uncovered(index)[0]) for index in range(len(targets))]
    if any(count == 0 for count in removal_missing):
        raise ValueError("a drawn target is redundant in the physical coverage audit")
    return {
        "basis": [[8, 0], [4, 4]],
        "tile_size": [8, 4],
        "checked_patch_tiles": 25,
        "checked_patch_cells": len(owners),
        "line_orbits": 128,
        "covered_line_orbits": len(witnesses),
        "complete": True,
        "target_removal_missing_line_counts": removal_missing,
        "every_transcribed_target_is_coverage_essential": True,
    }


def family(masks):
    return frozenset(
        frozenset(index for index in range(value.bit_length()) if value >> index & 1)
        for value in masks
    )


def normalize(edges):
    edges = frozenset(edges)
    minimal = tuple(edge for edge in edges if not any(other < edge for other in edges))
    vertices = sorted(set().union(*minimal)) if minimal else []
    labels = {vertex: index for index, vertex in enumerate(vertices)}
    return tuple(sorted(sum(1 << labels[vertex] for vertex in edge) for edge in minimal))


def validate_masks(size, masks):
    if not isinstance(masks, (list, tuple)) or any(
        type(value) is not int or value <= 0 or value >> size for value in masks
    ):
        raise ValueError("invalid residual masks")
    return normalize(family(masks))


def potential_safe(empty_count, edges):
    edges_as_sets = family(edges)
    if not edges_as_sets:
        return True
    if frozenset() in edges_as_sets:
        return False
    exponent = max(map(len, edges_as_sets))
    weights = {edge: 1 << (exponent - len(edge)) for edge in edges_as_sets}
    total = sum(weights.values())
    if empty_count % 2 == 0:
        vertices = set().union(*edges_as_sets)
        total += max(sum(weight for edge, weight in weights.items() if vertex in edge)
                     for vertex in vertices)
    return total < 1 << exponent


def replay_attack(size, targets, rows):
    """Replay a Maker strategy with plain sets and independently generated replies."""
    root = validate_masks(size, targets)
    if not isinstance(rows, list):
        raise ValueError("missing attack rows")
    choices = {}
    for row in rows:
        if not isinstance(row, list) or len(row) != 3:
            raise ValueError("malformed attack row")
        count, edges, move = row
        if type(count) is not int or not 0 < count <= size or count % 2:
            raise ValueError("attack choice is not on Maker's turn")
        canonical = validate_masks(count, edges)
        if tuple(edges) != canonical or not canonical:
            raise ValueError("attack row is not canonical")
        active = set().union(*family(edges))
        if len(active) > count or type(move) is not int or (
            move not in active and not (move == -1 and len(active) < count)
        ):
            raise ValueError("attack move is unavailable")
        key = count, canonical
        if key in choices:
            raise ValueError("duplicate attack state")
        choices[key] = move

    seen, used = set(), set()
    wins = 0
    max_ply = 0

    def visit(count, edges, ply):
        nonlocal wins, max_ply
        key = count, edges
        if key in seen:
            return
        seen.add(key)
        max_ply = max(max_ply, ply)
        if 0 in edges:
            wins += 1
            return
        if not edges or count <= 0 or potential_safe(count, edges):
            raise ValueError("attack reaches a defensive leaf")
        edge_sets = family(edges)
        active = set().union(*edge_sets)
        if len(active) > count:
            raise ValueError("residual state has too many active vertices")
        maker_turn = count % 2 == 0
        if maker_turn:
            if key not in choices:
                raise ValueError("missing Maker choice")
            used.add(key)
            moves = (choices[key],)
        else:
            moves = tuple(sorted(active)) + ((-1,) if len(active) < count else ())
        for move in moves:
            if maker_turn:
                after = frozenset(edge - {move} for edge in edge_sets)
            else:
                after = frozenset(edge for edge in edge_sets if move not in edge)
            visit(count - 1, normalize(after), ply + 1)

    visit(size, root, 0)
    if used != choices.keys():
        raise ValueError("attack contains unreachable rows")
    return {"states": len(seen), "maker_choice_states": len(used),
            "terminal_winning_states": wins, "maximum_ply": max_ply,
            "root_move": choices[(size, root)]}


def audit_candidate(proof, targets, target_sha256, *, corner, schema, certificate_format,
                    native_sha256, native_source_sha256):
    result_path = proof / "result.json"
    native_path = proof / "native-output.json.gz"
    result = json.loads(result_path.read_text())
    with gzip.open(native_path, "rt") as stream:
        native = json.load(stream)
    if (
        result.get("schema") != schema
        or result.get("width") != 8 or result.get("height") != 4
        or result.get("size") != 32 or result.get("corner") != corner
        or result.get("targets") != list(targets)
        or result.get("targets_sha256") != target_sha256
        or result.get("native_sha256") != native_sha256
        or result.get("native_source_sha256") != native_source_sha256
        or result.get("native_output_sha256") != digest(native_path)
        or result.get("status") != "unsafe"
        or result.get("proof_checked") is not True
        or result.get("full_g7_defense") is not False
        or native.get("status") != "unsafe"
        or native.get("certificate_format") != certificate_format
        or native.get("residual_pairing_leaves", []) != []
    ):
        raise ValueError("candidate attack identity or verdict differs")
    replay = replay_attack(32, targets, native.get("residual_choices"))
    if replay["states"] != result.get("replayed_states"):
        raise ValueError("independent replay state count differs")
    return result_path, native_path, native, replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_pdf", type=Path)
    parser.add_argument("portfolio_proof_directory", type=Path)
    parser.add_argument("basic_proof_directory", type=Path)
    parser.add_argument("upper_control_directory", type=Path)
    parser.add_argument("left_control_directory", type=Path)
    parser.add_argument("right_control_directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    pdf = args.source_pdf.resolve(strict=True)
    portfolio_proof = args.portfolio_proof_directory.resolve(strict=True)
    basic_proof = args.basic_proof_directory.resolve(strict=True)
    control_proofs = {
        "upper": args.upper_control_directory.resolve(strict=True),
        "left": args.left_control_directory.resolve(strict=True),
        "right": args.right_control_directory.resolve(strict=True),
    }
    if args.output.exists():
        parser.error("output must be new")
    if digest(pdf) != PDF_SHA256:
        raise ValueError("Oberwolfach source PDF differs")

    targets = published_targets()
    target_bytes = json.dumps(list(targets), separators=(",", ":")).encode()
    target_sha256 = hashlib.sha256(target_bytes).hexdigest()
    geometry = audit_geometry(targets)
    result_path, native_path, native, replay = audit_candidate(
        portfolio_proof, targets, target_sha256,
        corner="lower",
        schema="connectplay-strip-pairing-result-v1",
        certificate_format="residual-hypergraph-pairing64-v1",
        native_sha256=NATIVE_SHA256,
        native_source_sha256=NATIVE_SOURCE_SHA256,
    )
    basic_result_path, basic_native_path, basic_native, basic_replay = audit_candidate(
        basic_proof, targets, target_sha256,
        corner="lower",
        schema="connectplay-strip-defense-result-v1",
        certificate_format="residual-hypergraph-potential64-v1",
        native_sha256=BASIC_NATIVE_SHA256,
        native_source_sha256=BASIC_SOURCE_SHA256,
    )
    if basic_replay["root_move"] != replay["root_move"]:
        raise ValueError("the two attacks disagree on the root move")
    orientation_controls = {}
    for corner, directory in control_proofs.items():
        control_targets = orientation_targets(corner)
        control_sha256 = hashlib.sha256(json.dumps(
            list(control_targets), separators=(",", ":")
        ).encode()).hexdigest()
        control_result, control_native, _, control_replay = audit_candidate(
            directory, control_targets, control_sha256,
            corner=corner,
            schema="connectplay-strip-pairing-result-v1",
            certificate_format="residual-hypergraph-pairing64-v1",
            native_sha256=NATIVE_SHA256,
            native_source_sha256=NATIVE_SOURCE_SHA256,
        )
        orientation_controls[corner] = {
            "status": "unsafe", "targets_sha256": control_sha256,
            "result_sha256": digest(control_result),
            "native_output_sha256": digest(control_native), **control_replay,
        }

    # A missing strategy row and a changed target must both be rejected by the
    # same replay, guarding against vacuous or unbound acceptance.
    negative_controls = {}
    for name, changed_targets, changed_rows in (
        ("missing_choice", targets, native["residual_choices"][:-1]),
        ("changed_target", targets[:-1], native["residual_choices"]),
        ("basic_missing_choice", targets, basic_native["residual_choices"][:-1]),
    ):
        try:
            replay_attack(32, changed_targets, changed_rows)
        except ValueError:
            negative_controls[name] = "rejected"
        else:
            raise ValueError(f"negative control unexpectedly passed: {name}")

    counts = Counter(value.bit_count() for value in targets)
    report = {
        "schema": "connectplay-pluhar-4x8-announcement-audit-v1",
        "verified": True,
        "source": {
            "report": "Oberwolfach Reports 20/2007, page 1097",
            "pdf": str(pdf), "pdf_sha256": PDF_SHA256,
            "announced_basis": [[8, 0], [4, 4]],
        },
        "transcription": {
            "coordinate_convention": "x=0..7 left-to-right, y=0..3 top-to-bottom",
            "target_count": len(targets),
            "target_length_counts": dict(sorted(counts.items())),
            "targets": list(targets), "targets_sha256": target_sha256,
            "lower_corner_pairs": [[[0, 2], [1, 3]], [[7, 2], [6, 3]]],
        },
        "geometry": geometry,
        "portfolio_attack": {
            "status": "unsafe",
            "meaning": "Maker wins the transcribed finite local game",
            "result_sha256": digest(result_path),
            "native_output_sha256": digest(native_path),
            "native_sha256": NATIVE_SHA256,
            "native_source_sha256": NATIVE_SOURCE_SHA256,
            **replay,
            "root_move_coordinate": [replay["root_move"] % 8, replay["root_move"] // 8],
        },
        "basic_attack": {
            "status": "unsafe",
            "meaning": "a second frozen solver independently finds Maker's win",
            "result_sha256": digest(basic_result_path),
            "native_output_sha256": digest(basic_native_path),
            "native_sha256": BASIC_NATIVE_SHA256,
            "native_source_sha256": BASIC_SOURCE_SHA256,
            **basic_replay,
            "root_move_coordinate": [basic_replay["root_move"] % 8,
                                     basic_replay["root_move"] // 8],
        },
        "orientation_controls": orientation_controls,
        "negative_controls": negative_controls,
        "conclusion": (
            "The pictured 32-target local game is Maker-winning, so the report's "
            "announced proof cannot establish its claimed Breaker strategy under "
            "this literal coordinate transcription."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"verified": True, "targets": len(targets),
                      "coverage": geometry["covered_line_orbits"],
                      "portfolio_replay": replay, "basic_replay": basic_replay}))


if __name__ == "__main__":
    main()
