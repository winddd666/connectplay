"""Independently audit the strip-forcing containment screen with Z3.

The production screen uses recursive assignment plus bipartite matching.  This
auditor instead gives Z3 one target-choice variable per abstract edge and one
board-cell variable per abstract vertex.  A satisfying model is exactly an
injective map for which every chosen concrete target is contained in the image
of its abstract edge.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import z3

from connectplay.immutable_records import read_record, write_record
from connectplay.strip_periodic import strip_targets_for_corners


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCREEN = ROOT / (
    "certificates/defense-strip-forcing-containment-v1/screen-v1/screen.json"
)
A_CORNERS = frozenset(("upper_left", "lower_right"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_types(screen: dict) -> tuple[list[dict], list[dict]]:
    manifest_path = ROOT / screen["library_manifest"]
    manifest, manifest_sha = read_record(
        manifest_path, screen["library_manifest_sha256"]
    )
    catalog_path = manifest_path.parent / manifest["types_file"]
    catalog, catalog_sha = read_record(catalog_path, manifest["types_file_sha256"])
    if catalog_sha != screen["new_catalog_sha256"]:
        raise ValueError("screen and forcing catalog identities differ")
    types: list[dict] = []
    sources: list[dict] = []
    for bundle in catalog["existing_type_bundles"]:
        audit, audit_sha = read_record(ROOT / bundle["audit"], bundle["audit_sha256"])
        old, old_sha = read_record(ROOT / bundle["catalog"], bundle["catalog_sha256"])
        if audit.get("verified") is not True:
            raise ValueError("a baseline forcing catalog lacks an accepted cold audit")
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
    types = [
        {**row, "abstract_targets": sorted(set(row["abstract_targets"]))}
        for row in types
    ]
    types.sort(
        key=lambda row: (row["target_count"], row["union_cells"], row["type_id"])
    )
    if (
        manifest_sha != screen["library_manifest_sha256"]
        or len(types) != screen["total_types"]
        or len(types) != 829
        or len({row["type_id"] for row in types}) != len(types)
        or any(
            row["target_count"] != len(row["abstract_targets"])
            for row in types
        )
    ):
        raise ValueError("forcing type set differs from the screened set")
    return types, sources


def solve_embedding(
    width: int, pool: tuple[int, ...], row: dict, timeout_ms: int
) -> tuple[str, dict | None]:
    abstract = tuple(row["abstract_targets"])
    union = 0
    for edge in abstract:
        union |= edge
    vertices = tuple(index for index in range(union.bit_length()) if union & 1 << index)
    board_size = 4 * width
    if len(vertices) > board_size:
        return "unsat", None

    solver = z3.Solver()
    solver.set(timeout=timeout_ms)
    mapped = {vertex: z3.Int(f"v_{vertex}") for vertex in vertices}
    solver.add([z3.And(0 <= value, value < board_size) for value in mapped.values()])
    solver.add(z3.Distinct(list(mapped.values())))
    choices: list[z3.IntNumRef] = []
    edge_candidates: list[tuple[int, ...]] = []
    for edge_index, edge in enumerate(abstract):
        candidates = tuple(
            index for index, target in enumerate(pool) if target.bit_count() <= edge.bit_count()
        )
        if not candidates:
            return "unsat", None
        choice = z3.Int(f"choice_{edge_index}")
        choices.append(choice)
        edge_candidates.append(candidates)
        solver.add(z3.Or([choice == index for index in candidates]))
        edge_vertices = tuple(
            vertex for vertex in vertices if edge & 1 << vertex
        )
        for point in range(board_size):
            containing = tuple(
                index for index in candidates if pool[index] & 1 << point
            )
            if containing:
                solver.add(
                    z3.Implies(
                        z3.Or([choice == index for index in containing]),
                        z3.Or([mapped[vertex] == point for vertex in edge_vertices]),
                    )
                )

    verdict = solver.check()
    if verdict == z3.unsat:
        return "unsat", None
    if verdict == z3.unknown:
        return "unknown", {"reason": solver.reason_unknown()}
    model = solver.model()
    vertex_map = {
        str(vertex): model.eval(mapped[vertex], model_completion=True).as_long()
        for vertex in vertices
    }
    selected = [
        pool[model.eval(choice, model_completion=True).as_long()]
        for choice in choices
    ]
    # Check the decoded witness without asking Z3 again.
    if len(set(vertex_map.values())) != len(vertex_map):
        raise AssertionError("Z3 model did not decode to an injection")
    for edge, target in zip(abstract, selected, strict=True):
        image = sum(
            1 << vertex_map[str(vertex)]
            for vertex in vertices
            if edge & 1 << vertex
        )
        if target & image != target:
            raise AssertionError("Z3 model did not decode to containment")
    return "sat", {"selected_targets": selected, "vertex_map": vertex_map}


def audit_width(task: tuple[int, list[dict], int]) -> dict:
    width, types, timeout_ms = task
    pool = tuple(strip_targets_for_corners(width, A_CORNERS))
    counts: Counter[str] = Counter()
    first_non_unsat = None
    for row in types:
        status, witness = solve_embedding(width, pool, row, timeout_ms)
        counts[status] += 1
        if status != "unsat" and first_non_unsat is None:
            first_non_unsat = {
                "type_id": row["type_id"],
                "target_count": row["target_count"],
                "status": status,
                "witness": witness,
            }
    return {
        "width": width,
        "board_size": 4 * width,
        "strip_targets": len(pool),
        "solver_cases": len(types),
        "status_counts": dict(sorted(counts.items())),
        "first_non_unsat": first_non_unsat,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--screen", type=Path, default=DEFAULT_SCREEN)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--timeout-ms", type=int, default=10_000)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    if not 1 <= args.workers <= 4 or not 100 <= args.timeout_ms <= 120_000:
        parser.error("workers or timeout is outside the accepted audit range")

    screen_path = args.screen.resolve(strict=True)
    screen, screen_sha = read_record(screen_path)
    types, sources = load_types(screen)
    widths = screen["widths"]
    if (
        screen.get("schema") != "connectplay-strip-forcing-containment-screen-v1"
        or screen.get("forcing_containment_widths") != []
        or widths != list(range(8, 17))
        or any(
            row.get("status") != "no_library_containment"
            or row.get("tested_types") != len(types)
            for row in screen["rows"]
        )
    ):
        raise ValueError("the claimed negative screen has unexpected scope")

    z3.set_param("parallel.enable", False)
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        rows = list(
            executor.map(
                audit_width,
                ((width, types, args.timeout_ms) for width in widths),
            )
        )
    rows.sort(key=lambda row: row["width"])
    verified = all(
        row["status_counts"] == {"unsat": len(types)}
        and row["first_non_unsat"] is None
        for row in rows
    )
    report = {
        "schema": "connectplay-strip-forcing-containment-independent-audit-v1",
        "verified": verified,
        "method": "independent Z3 integer encoding of target choices and injective vertex maps",
        "screen": str(screen_path.relative_to(ROOT)),
        "screen_sha256": screen_sha,
        "library_sources": sources,
        "total_types": len(types),
        "widths": widths,
        "solver_cases": len(types) * len(widths),
        "timeout_ms_per_case": args.timeout_ms,
        "z3_version": z3.get_version_string(),
        "rows": rows,
        "current_tool_sha256": digest(Path(__file__)),
        "boundary": "This proves only that none of the frozen 829 forcing types has the defined containment embedding into these nine finite strip target systems.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sha = write_record(args.output, report)
    print(
        json.dumps(
            {
                "verified": verified,
                "solver_cases": report["solver_cases"],
                "audit_sha256": sha,
            }
        ),
        flush=True,
    )
    if not verified:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
