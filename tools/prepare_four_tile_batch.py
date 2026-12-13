"""Freeze four-tile skeleton-SAT ranks 13--899 as exact CEGAR problems."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.wide_residual import FORMAT as WIDE_FORMAT
from tools.audit_four_tile_probes import audit_probe_result
from tools.probe_four_tile_defenses import row_key
from tools.screen_four_tile_defenses import four_tile_tiling

ROOT = Path(__file__).resolve().parents[1]
SCREEN = ROOT / "certificates/defense-four-tile-defense-v1/exploratory-screen-v1/screen.json"
SCREEN_AUDIT = (
    ROOT / "certificates/defense-four-tile-defense-v1/independent-audit-v1/audit.json"
)
TOP12 = ROOT / "certificates/defense-four-tile-defense-v1/exact-probes-top12-v1"
TOP12_AUDIT = TOP12 / "independent-audit-v1/audit.json"
NATIVE = (
    ROOT / "certificates/defense-wide-residual-amax77-portable-v1/wide-residual-static"
)
NATIVE_AUDIT = (
    ROOT
    / "certificates/defense-wide-residual-amax77-portable-v1/"
    "independent-audit-v1/audit.json"
)
SCREEN_SHA256 = "f451d9dc0fe6275642b6b0b08880210ae11e4c36c44a7b6abb6961e259502fc8"
SCREEN_AUDIT_SHA256 = "af52afd455f911b004be88868746eb4970503f6590baae517986bba30a0291d3"
TOP12_AUDIT_SHA256 = "9c2d995e004b5f9406e8553899b0c571e3f3f7021b9e71546499871be278b485"
NATIVE_SHA256 = "cea2593c5b0354b3c1380773f7779146aaef71c1687ba358a9918798d97589cb"
NATIVE_AUDIT_SHA256 = "c2e5496f61cb9e8ddcae9e9dde0f6233ba08e8b6eec31ecd8ae640fadc5e5339"
RUN_BUDGET = {
    "seconds": 15,
    "max_states": 5_000_000,
    "minimize_states": 100_000,
    "max_rounds": 100_000,
}
BOUND_TOOLS = (
    "src/connectplay/block_search.py",
    "src/connectplay/wide_residual.py",
    "tools/audit_four_tile_probes.py",
    "tools/audit_four_tile_screen.py",
    "tools/probe_four_tile_defenses.py",
    "tools/run_four_tile_case.py",
    "tools/screen_four_tile_defenses.py",
    "tools/verify_four_tile_case.py",
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def value_digest(value) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def load_top12(screen, rows):
    manifest, manifest_sha = read_record(TOP12 / "manifest.json")
    audit, audit_sha = read_record(TOP12_AUDIT, TOP12_AUDIT_SHA256)
    if (
        manifest.get("schema") != "connectplay-four-tile-defense-probe-manifest-v1"
        or manifest.get("screen_sha256") != SCREEN_SHA256
        or manifest.get("native_sha256") != NATIVE_SHA256
        or manifest.get("status_counts")
        != {"excluded_local_games": 8, "unknown_template_time": 4}
        or audit.get("schema")
        != "connectplay-four-tile-defense-probe-audit-v1"
        or audit.get("verified") is not True
        or audit.get("probe_manifest_sha256") != manifest_sha
        or audit.get("screen_sha256") != SCREEN_SHA256
        or audit.get("native_sha256") != NATIVE_SHA256
        or audit_sha != TOP12_AUDIT_SHA256
    ):
        raise ValueError("four-tile top12 evidence identity differs")
    results = []
    statuses = Counter()
    for rank, (ranked, summary) in enumerate(
        zip(screen["ranking"][:12], manifest["cases"], strict=True), 1
    ):
        key = (
            ranked["shape_class"],
            tuple(ranked["source_lattice"]),
            tuple(ranked["abstract_index_four_hnf"]),
        )
        result_path = TOP12 / summary["result_file"]
        result, result_sha = read_record(result_path, summary["result_sha256"])
        checked = audit_probe_result(result, rows[key])
        if (
            summary["rank"] != rank
            or result["rank"] != rank
            or result["screen_row"] != rows[key]
            or result_sha != summary["result_sha256"]
            or checked["status"] != summary["status"]
            or checked["cores"] != summary["cores"]
        ):
            raise ValueError("four-tile top12 result binding differs")
        statuses[checked["status"]] += 1
        results.append(
            {
                "rank": rank,
                "status": checked["status"],
                "cores": checked["cores"],
                "result": str(result_path.relative_to(ROOT)),
                "result_sha256": result_sha,
            }
        )
    if dict(sorted(statuses.items())) != manifest["status_counts"]:
        raise ValueError("four-tile top12 replay totals differ")
    return manifest_sha, audit_sha, results, dict(sorted(statuses.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")

    screen, screen_sha = read_record(SCREEN, SCREEN_SHA256)
    screen_audit, screen_audit_sha = read_record(
        SCREEN_AUDIT, SCREEN_AUDIT_SHA256
    )
    native_audit, native_audit_sha = read_record(
        NATIVE_AUDIT, NATIVE_AUDIT_SHA256
    )
    native_hashes = {row["sha256"] for row in native_audit.get("source_hashes", [])}
    if (
        screen_sha != SCREEN_SHA256
        or screen.get("schema") != "connectplay-four-tile-defense-screen-v1"
        or screen.get("status_counts")
        != {"pair_skeleton_sat": 899, "pair_skeleton_unsat": 683}
        or len(screen.get("ranking", [])) != 899
        or screen_audit.get("schema") != "connectplay-four-tile-defense-audit-v1"
        or screen_audit.get("verified") is not True
        or screen_audit.get("screen_sha256") != screen_sha
        or screen_audit_sha != SCREEN_AUDIT_SHA256
        or native_audit.get("schema")
        != "connectplay-wide-residual-amax77-portable-audit-v1"
        or native_audit.get("verified") is not True
        or native_audit.get("failures") != 0
        or native_audit.get("errors") != 0
        or native_audit_sha != NATIVE_AUDIT_SHA256
        or digest(NATIVE) != NATIVE_SHA256
        or NATIVE_SHA256 not in native_hashes
    ):
        raise ValueError("four-tile screen or native evidence differs")
    rows = {row_key(row): row for row in screen["rows"]}
    if len(rows) != 1582:
        raise ValueError("four-tile screen rows differ")
    top12_manifest_sha, top12_audit_sha, prior_results, prior_statuses = load_top12(
        screen, rows
    )
    tool_sha = {name: digest(ROOT / name) for name in BOUND_TOOLS}
    evidence_sha = {
        "screen": screen_sha,
        "screen_audit": screen_audit_sha,
        "top12_manifest": top12_manifest_sha,
        "top12_audit": top12_audit_sha,
        "portable_native_audit": native_audit_sha,
    }

    args.output.mkdir(parents=True)
    cases = []
    for pending_index, ranked in enumerate(screen["ranking"][12:], 1):
        rank = ranked["rank"]
        key = (
            ranked["shape_class"],
            tuple(ranked["source_lattice"]),
            tuple(ranked["abstract_index_four_hnf"]),
        )
        row = rows[key]
        tiling = four_tile_tiling(
            row["source_cells"],
            row["source_lattice"],
            row["abstract_index_four_hnf"],
        )
        lines = tiling.intersection_classes(7)
        pool = {item for line in lines for item in line}
        if (
            rank != pending_index + 12
            or row["skeleton"]["status"] != "pair_skeleton_sat"
            or len(lines) != 192
            or any(not line for line in lines)
            or len(pool) != row["skeleton"]["target_variables"]
        ):
            raise ValueError("pending four-tile geometry differs from its ranking")
        problem = {
            "schema": "connectplay-four-tile-cover-problem-v1",
            "pending_index": pending_index,
            "rank": rank,
            "shape_class": row["shape_class"],
            "source_cells": row["source_cells"],
            "source_lattice": row["source_lattice"],
            "abstract_index_four_hnf": row["abstract_index_four_hnf"],
            "four_tile_cells": row["four_tile_cells"],
            "four_tile_lattice": row["four_tile_lattice"],
            "k": 7,
            "raw_rooted_line_orbits": 192,
            "unique_line_classes": len(set(lines)),
            "target_variables": len(pool),
            "screen_row": row,
            "evidence_sha256": evidence_sha,
            "native_format": WIDE_FORMAT,
            "native_sha256": NATIVE_SHA256,
            "run_budget": RUN_BUDGET,
            "required_tool_sha256": tool_sha,
        }
        problem["problem_sha256"] = value_digest(problem)
        subgroup = "-".join(map(str, row["abstract_index_four_hnf"]))
        name = (
            f"four-{rank:03d}-shape-{row['shape_class']:04d}-"
            f"hnf-{'-'.join(map(str, row['source_lattice']))}-sub-{subgroup}"
        )
        path = args.output / f"{name}.json.gz"
        file_sha = write_record(path, problem)
        cases.append(
            {
                "name": name,
                "problem": path.name,
                "file_sha256": file_sha,
                "problem_sha256": problem["problem_sha256"],
                "pending_index": pending_index,
                "rank": rank,
                "shape_class": row["shape_class"],
                "source_lattice": row["source_lattice"],
                "abstract_index_four_hnf": row["abstract_index_four_hnf"],
                "line_classes": 192,
                "target_variables": len(pool),
            }
        )

    manifest = {
        "schema": "connectplay-four-tile-cover-manifest-v1",
        "scope": "all 887 four-tile skeleton-SAT ranks 13--899 after top12 probes",
        "screen": str(SCREEN.relative_to(ROOT)),
        "screen_audit": str(SCREEN_AUDIT.relative_to(ROOT)),
        "top12_manifest": str((TOP12 / "manifest.json").relative_to(ROOT)),
        "top12_audit": str(TOP12_AUDIT.relative_to(ROOT)),
        "portable_native_audit": str(NATIVE_AUDIT.relative_to(ROOT)),
        "evidence_sha256": evidence_sha,
        "prior_probe_results": prior_results,
        "prior_probe_status_counts": prior_statuses,
        "prior_probe_ranks": list(range(1, 13)),
        "native": str(NATIVE.relative_to(ROOT)),
        "native_sha256": NATIVE_SHA256,
        "native_format": WIDE_FORMAT,
        "required_tool_sha256": tool_sha,
        "run_budget": RUN_BUDGET,
        "cases_count": len(cases),
        "rank_first": 13,
        "rank_last": 899,
        "cases": cases,
        "current_tool_sha256": digest(Path(__file__)),
        "boundary": "Unknown remains inconclusive; only a replayed candidate "
        "defense is positive evidence.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({"cases": len(cases), "manifest_sha256": manifest_sha}), flush=True)


if __name__ == "__main__":
    main()
