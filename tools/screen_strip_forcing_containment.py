"""Screen diagonal strip targets against the audited short-forcing libraries.

An exact hypergraph embedding is stronger than necessary.  If every concrete
strip target assigned to a forcing edge is contained in that edge after one
injective vertex map, completing the forcing edge also completes the strip
target.  This tool exhaustively searches those containment embeddings.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import verify_forcing_tree
from connectplay.strip_periodic import strip_targets_for_corners


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LIBRARY = ROOT / (
    "certificates/defense-four-batch-forcing-v1/proofs-pre-paired-v1"
)
A_CORNERS = frozenset(("upper_left", "lower_right"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def incidence_vertices(targets: tuple[int, ...]) -> list[tuple[int, int]]:
    union = 0
    for target in targets:
        union |= target
    return [
        (
            vertex,
            sum(
                1 << index
                for index, target in enumerate(targets)
                if target & 1 << vertex
            ),
        )
        for vertex in range(union.bit_length())
        if union & 1 << vertex
    ]


def containment_map(
    abstract: tuple[int, ...], actual: tuple[int, ...], board_size: int
) -> tuple[int, ...] | None:
    """Map every abstract union vertex injectively to the concrete board.

    Concrete membership code ``d`` may use an abstract vertex with code ``c``
    exactly when every requested edge contains it, or ``c & d == d``.
    """
    abstract_vertices = incidence_vertices(abstract)
    actual_vertices = incidence_vertices(actual)
    if len(actual_vertices) > len(abstract_vertices):
        return None
    candidates = {
        actual_vertex: [
            abstract_vertex
            for abstract_vertex, abstract_code in abstract_vertices
            if abstract_code & actual_code == actual_code
        ]
        for actual_vertex, actual_code in actual_vertices
    }
    if any(not rows for rows in candidates.values()):
        return None
    matched_abstract: dict[int, int] = {}

    def augment(actual_vertex: int, seen: set[int]) -> bool:
        for abstract_vertex in candidates[actual_vertex]:
            if abstract_vertex in seen:
                continue
            seen.add(abstract_vertex)
            previous = matched_abstract.get(abstract_vertex)
            if previous is None or augment(previous, seen):
                matched_abstract[abstract_vertex] = actual_vertex
                return True
        return False

    for actual_vertex in sorted(candidates, key=lambda item: len(candidates[item])):
        if not augment(actual_vertex, set()):
            return None
    mapping: dict[int, int] = dict(matched_abstract)
    used_actual = set(mapping.values())
    spare = iter(vertex for vertex in range(board_size) if vertex not in used_actual)
    for abstract_vertex, _ in abstract_vertices:
        if abstract_vertex not in mapping:
            mapping[abstract_vertex] = next(spare)
    result_list = [-1] * (abstract_vertices[-1][0] + 1)
    for abstract_vertex, _ in abstract_vertices:
        result_list[abstract_vertex] = mapping[abstract_vertex]
    result = tuple(result_list)
    used_result = [value for value in result if value >= 0]
    if len(set(used_result)) != len(used_result):
        raise AssertionError("containment map is not injective")
    for source, target in zip(abstract, actual, strict=True):
        image = sum(
            1 << result[index]
            for index in range(len(result))
            if source & 1 << index
        )
        if target & image != target:
            raise AssertionError("containment map does not contain a concrete target")
    return result


def find_containment(
    pool: tuple[int, ...], abstract: tuple[int, ...], board_size: int
) -> dict | None:
    abstract = tuple(abstract)
    candidates = {
        index: tuple(
            target
            for target in pool
            if target.bit_count() <= abstract[index].bit_count()
        )
        for index in range(len(abstract))
    }
    pair_caps = {
        (left, right): (abstract[left] & abstract[right]).bit_count()
        for left in range(len(abstract))
        for right in range(left)
    }
    assigned: dict[int, int] = {}

    def viable(index: int) -> list[tuple[int, tuple[int, ...]]]:
        rows = []
        for target in candidates[index]:
            if any(
                (target & old_target).bit_count()
                > pair_caps[max(index, old_index), min(index, old_index)]
                for old_index, old_target in assigned.items()
            ):
                continue
            indices = sorted((*assigned, index))
            selected_abstract = tuple(abstract[item] for item in indices)
            selected_actual = tuple(
                target if item == index else assigned[item] for item in indices
            )
            partial_map = containment_map(
                selected_abstract, selected_actual, board_size
            )
            if partial_map is not None:
                rows.append((target, partial_map))
        return rows

    def visit() -> dict | None:
        if len(assigned) == len(abstract):
            actual = tuple(assigned[index] for index in range(len(abstract)))
            mapping = containment_map(abstract, actual, board_size)
            if mapping is None:
                raise AssertionError("full assignment lost its partial matching")
            return {"actual_targets": list(actual), "vertex_map": list(mapping)}
        options = [
            (rows, index)
            for index in range(len(abstract))
            if index not in assigned
            for rows in (viable(index),)
        ]
        rows, index = min(options, key=lambda item: (len(item[0]), item[1]))
        for target, _ in rows:
            assigned[index] = target
            answer = visit()
            if answer is not None:
                return answer
            del assigned[index]
        return None

    return visit()


def screen_width(task: tuple[int, list[dict]]) -> dict:
    width, types = task
    board_size = 4 * width
    pool = tuple(strip_targets_for_corners(width, A_CORNERS))
    tested = 0
    for row in types:
        tested += 1
        abstract = tuple(row["abstract_targets"])
        hit = find_containment(pool, abstract, board_size)
        if hit is not None:
            return {
                "width": width,
                "board_size": board_size,
                "strip_targets": len(pool),
                "tested_types": tested,
                "status": "forcing_containment",
                "type_id": row["type_id"],
                "target_count": row["target_count"],
                "maker_moves": row["maker_moves"],
                **hit,
            }
    return {
        "width": width,
        "board_size": board_size,
        "strip_targets": len(pool),
        "tested_types": tested,
        "status": "no_library_containment",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--library", type=Path, default=DEFAULT_LIBRARY)
    parser.add_argument("--widths", type=int, nargs="+", default=list(range(8, 17)))
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 4:
        parser.error("output must be new and workers must be between one and four")
    if not args.widths or any(width < 2 or width > 16 for width in args.widths):
        parser.error("widths must be distinct values from two through sixteen")
    widths = sorted(set(args.widths))
    library = args.library.resolve(strict=True)
    manifest, manifest_sha = read_record(library / "manifest.json")
    catalog, catalog_sha = read_record(
        library / manifest["types_file"], manifest["types_file_sha256"]
    )
    types = []
    sources = []
    for bundle in catalog["existing_type_bundles"]:
        audit, audit_sha = read_record(ROOT / bundle["audit"], bundle["audit_sha256"])
        old, old_sha = read_record(ROOT / bundle["catalog"], bundle["catalog_sha256"])
        if audit.get("verified") is not True or old_sha != bundle["catalog_sha256"]:
            raise ValueError("baseline forcing bundle is not independently audited")
        types.extend(old["types"])
        sources.append(
            {
                "catalog": bundle["catalog"],
                "catalog_sha256": old_sha,
                "audit": bundle["audit"],
                "audit_sha256": audit_sha,
                "types": len(old["types"]),
            }
        )
    types.extend(catalog["types"])
    # ``find_forcing_tree`` canonicalizes the target order before assigning
    # ``win_target`` indices.  Older catalogs preserve their source order, so
    # use that same canonical order for the containment correspondence.
    types = [
        {**row, "abstract_targets": sorted(set(row["abstract_targets"]))}
        for row in types
    ]
    if (
        manifest.get("forcing_types") != len(catalog["types"])
        or catalog_sha != manifest["types_file_sha256"]
        or len(types) != 829
        or len({row["type_id"] for row in types}) != len(types)
        or any(
            row["target_count"] != len(row["abstract_targets"])
            or row["abstract_targets"] != sorted(set(row["abstract_targets"]))
            for row in types
        )
    ):
        raise ValueError("forcing library identity or type set differs")
    types.sort(
        key=lambda row: (
            row["target_count"],
            row["union_cells"],
            row["type_id"],
        )
    )
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        rows = list(executor.map(screen_width, ((width, types) for width in widths)))
    hits = [row for row in rows if row["status"] == "forcing_containment"]
    for hit in hits:
        type_row = next(row for row in types if row["type_id"] == hit["type_id"])
        tree = type_row.get("forcing_tree")
        if tree is None:
            tree_record, _ = read_record(
                library / type_row["tree_file"], type_row["tree_file_sha256"]
            )
            tree = tree_record["forcing_tree"]
        verified = verify_forcing_tree(
            hit["board_size"],
            tuple(type_row["abstract_targets"]),
            type_row["maker_moves"],
            tree,
        )
        if verified != type_row["forcing_tree_nodes"]:
            raise ValueError("positive forcing type failed a fresh tree replay")
        hit["abstract_tree_replayed_nodes"] = verified
    report = {
        "schema": "connectplay-strip-forcing-containment-screen-v1",
        "library_manifest": str((library / "manifest.json").relative_to(ROOT)),
        "library_manifest_sha256": manifest_sha,
        "new_catalog_sha256": catalog_sha,
        "baseline_sources": sources,
        "baseline_types": sum(row["types"] for row in sources),
        "new_types": len(catalog["types"]),
        "total_types": len(types),
        "widths": widths,
        "rows": rows,
        "forcing_containment_widths": [row["width"] for row in hits],
        "current_tool_sha256": digest(Path(__file__)),
        "boundary": "A hit is a valid short Maker attack after independently "
        "transporting and replaying its tree.  A miss excludes only containment "
        "embeddings of these 829 finite forcing types.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sha = write_record(args.output, report)
    print(
        json.dumps(
            {
                "widths": widths,
                "forcing_containment_widths": report["forcing_containment_widths"],
                "total_types_per_width": len(types),
                "report_sha256": sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
