"""Freeze the unprobed ranks 41--470 of the triple-tile SAT ranking."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.wide_residual import FORMAT as WIDE_FORMAT
from tools.probe_triple_tile_defenses import row_key, verify_probe
from tools.screen_triple_tile_defenses import triple_tiling

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCREEN = (
    ROOT
    / "certificates/defense-triple-tile-defense-v1/exploratory-screen-v1/screen.json"
)
DEFAULT_AUDIT = (
    ROOT
    / "certificates/defense-triple-tile-defense-v1/independent-audit-v1/audit.json"
)
DEFAULT_PROBES = (
    ROOT
    / "certificates/defense-triple-tile-defense-v1/exploratory-probes-v3/manifest.json",
    ROOT
    / "certificates/defense-triple-tile-defense-v1/"
    "exploratory-probes-ranks13-40-v1/manifest.json",
)
DEFAULT_NATIVE = (
    ROOT / "certificates/defense-wide-residual-audit-v1/source/wide-residual-control"
)
DEFAULT_NATIVE_AUDIT = (
    ROOT / "certificates/defense-wide-residual-audit-v1/audit-result.json"
)
REFERENCE_NATIVE_SHA256 = (
    "e1890faf0b88d2ba9f25dea567a81122b8c1b145ce8b2bc81b35c550083fe6a4"
)
WIDE_SOURCE_SHA256 = (
    "d4ccf2d2a69a3773f36f6c677876a52f0f11a9b723d2f1d1a04393ff0eccd3b8"
)
PORTABLE_NATIVE_SHA256 = (
    "cea2593c5b0354b3c1380773f7779146aaef71c1687ba358a9918798d97589cb"
)
RUN_BUDGET = {
    "seconds": 15,
    "max_states": 5_000_000,
    "minimize_states": 100_000,
    "max_rounds": 100_000,
}
BOUND_TOOLS = (
    "src/connectplay/block_search.py",
    "src/connectplay/wide_residual.py",
    "tools/audit_triple_tile_screen.py",
    "tools/probe_triple_tile_defenses.py",
    "tools/run_triple_tile_case.py",
    "tools/screen_triple_tile_defenses.py",
    "tools/verify_triple_tile_case.py",
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def value_digest(value) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def load_prior_probes(paths, rows, screen_sha):
    sources = []
    ranks = set()
    statuses = Counter()
    for manifest_path in paths:
        manifest, manifest_sha = read_record(manifest_path)
        if (
            manifest.get("schema")
            != "connectplay-triple-tile-defense-probe-manifest-v1"
            or manifest.get("screen_sha256") != screen_sha
            or manifest.get("native_sha256") != REFERENCE_NATIVE_SHA256
        ):
            raise ValueError("triple probe manifest identity differs")
        for case in manifest["cases"]:
            result_path = manifest_path.parent / case["result_file"]
            result, result_sha = read_record(result_path, case["result_sha256"])
            key = row_key(result["screen_row"])
            rank = result["rank"]
            if (
                key not in rows
                or result["screen_row"] != rows[key]
                or rank != case["rank"]
                or rank in ranks
                or result["search"]["status"] != case["status"]
                or verify_probe(rows[key], result["search"])
                != result["verification"]
            ):
                raise ValueError("triple probe result binding differs")
            ranks.add(rank)
            statuses[case["status"]] += 1
            sources.append(
                {
                    "manifest": str(manifest_path.relative_to(ROOT)),
                    "manifest_sha256": manifest_sha,
                    "result": str(result_path.relative_to(ROOT)),
                    "result_sha256": result_sha,
                    "rank": rank,
                    "status": case["status"],
                    "cores": len(result["search"]["cores"]),
                }
            )
    if ranks != set(range(1, 41)) or statuses != {
        "excluded_local_games": 31,
        "unknown_template_time": 9,
    }:
        raise ValueError("prior triple probes do not cover exactly ranks 1--40")
    return (
        sorted(sources, key=lambda row: row["rank"]),
        dict(sorted(statuses.items())),
        [REFERENCE_NATIVE_SHA256],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--screen", type=Path, default=DEFAULT_SCREEN)
    parser.add_argument("--source-audit", type=Path, default=DEFAULT_AUDIT)
    parser.add_argument("--probe-manifest", type=Path, action="append")
    parser.add_argument("--native", type=Path, default=DEFAULT_NATIVE)
    parser.add_argument("--native-audit", type=Path, default=DEFAULT_NATIVE_AUDIT)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")

    screen_path = args.screen.resolve(strict=True)
    screen, screen_sha = read_record(screen_path)
    if (
        screen.get("schema") != "connectplay-triple-tile-defense-screen-v1"
        or screen.get("status_counts")
        != {"pair_skeleton_sat": 470, "pair_skeleton_unsat": 434}
        or len(screen.get("ranking", [])) != 470
    ):
        raise ValueError("triple screen scope differs")
    rows = {row_key(row): row for row in screen["rows"]}
    if len(rows) != 904:
        raise ValueError("triple screen rows differ")

    source_audit_path = args.source_audit.resolve(strict=True)
    source_audit, source_audit_sha = read_record(source_audit_path)
    if (
        source_audit.get("schema") != "connectplay-triple-tile-defense-audit-v1"
        or source_audit.get("verified") is not True
        or source_audit.get("screen_sha256") != screen_sha
        or source_audit.get("probe_ranks") != list(range(1, 41))
    ):
        raise ValueError("triple independent source audit differs")

    native = args.native.resolve(strict=True)
    native_sha = digest(native)
    native_audit_path = args.native_audit.resolve(strict=True)
    native_audit, native_audit_sha = read_record(native_audit_path)
    native_audit_hashes = {
        row["sha256"] for row in native_audit.get("source_hashes", [])
    }
    if (
        native_sha not in {REFERENCE_NATIVE_SHA256, PORTABLE_NATIVE_SHA256}
        or native_sha not in native_audit_hashes
        or WIDE_SOURCE_SHA256 not in native_audit_hashes
        or native_audit.get("failures") != 0
        or native_audit.get("errors") != 0
        or native_audit.get("core_files_unchanged") is not True
        or not (
            native_audit.get("verified") is True
            or native_audit.get("finding")
            == "no soundness discrepancy found in the audited scope"
        )
    ):
        raise ValueError("audited wide residual native identity differs")

    probe_paths = tuple(
        path.resolve(strict=True) for path in (args.probe_manifest or DEFAULT_PROBES)
    )
    prior_results, prior_statuses, prior_native_hashes = load_prior_probes(
        probe_paths, rows, screen_sha
    )
    tool_sha = {name: digest(ROOT / name) for name in BOUND_TOOLS}

    args.output.mkdir(parents=True)
    cases = []
    for pending_index, ranked in enumerate(screen["ranking"][40:], 1):
        rank = ranked["rank"]
        key = (
            ranked["shape_class"],
            tuple(ranked["source_lattice"]),
            tuple(ranked["triple_subgroup_mod3_kernel"]),
        )
        row = rows[key]
        tiling, shift = triple_tiling(
            row["source_cells"], row["source_lattice"],
            row["triple_subgroup_mod3_kernel"],
        )
        lines = tiling.intersection_classes(7)
        pool = {item for line in lines for item in line}
        if (
            rank != pending_index + 40
            or row["skeleton"]["status"] != "pair_skeleton_sat"
            or len(lines) != 144
            or any(not line for line in lines)
            or list(shift) != row["coset_shift_physical"]
            or len(pool) != row["skeleton"]["target_variables"]
        ):
            raise ValueError("pending triple geometry differs from its ranking")
        problem = {
            "schema": "connectplay-triple-tile-cover-problem-v1",
            "pending_index": pending_index,
            "rank": rank,
            "shape_class": row["shape_class"],
            "source_cells": row["source_cells"],
            "source_lattice": row["source_lattice"],
            "triple_subgroup": row["triple_subgroup"],
            "triple_subgroup_mod3_kernel": row["triple_subgroup_mod3_kernel"],
            "coset_shift_physical": row["coset_shift_physical"],
            "triple_cells": row["triple_cells"],
            "triple_lattice": row["triple_lattice"],
            "k": 7,
            "raw_rooted_line_orbits": 144,
            "unique_line_classes": len(set(lines)),
            "target_variables": len(pool),
            "screen_sha256": screen_sha,
            "screen_row": row,
            "native_format": WIDE_FORMAT,
            "native_sha256": native_sha,
            "run_budget": RUN_BUDGET,
            "required_tool_sha256": tool_sha,
        }
        problem["problem_sha256"] = value_digest(problem)
        kernel = "-".join(map(str, row["triple_subgroup_mod3_kernel"]))
        name = (
            f"triple-{rank:03d}-shape-{row['shape_class']:04d}-"
            f"hnf-{'-'.join(map(str, row['source_lattice']))}-kernel-{kernel}"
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
                "triple_subgroup_mod3_kernel": row[
                    "triple_subgroup_mod3_kernel"
                ],
                "line_classes": 144,
                "target_variables": len(pool),
            }
        )

    manifest = {
        "schema": "connectplay-triple-tile-cover-manifest-v1",
        "scope": "all 430 unprobed skeleton-SAT triple-tile ranks 41--470",
        "screen": str(screen_path.relative_to(ROOT)),
        "screen_sha256": screen_sha,
        "source_audit": str(source_audit_path.relative_to(ROOT)),
        "source_audit_sha256": source_audit_sha,
        "prior_probe_manifests": {
            str(path.relative_to(ROOT)): digest(path) for path in probe_paths
        },
        "prior_probe_results": prior_results,
        "prior_probe_status_counts": prior_statuses,
        "prior_probe_ranks": list(range(1, 41)),
        "prior_probe_native_sha256": prior_native_hashes,
        "native": str(native.relative_to(ROOT)),
        "native_sha256": native_sha,
        "native_format": WIDE_FORMAT,
        "native_audit": str(native_audit_path.relative_to(ROOT)),
        "native_audit_sha256": native_audit_sha,
        "required_tool_sha256": tool_sha,
        "run_budget": RUN_BUDGET,
        "cases_count": len(cases),
        "rank_first": 41,
        "rank_last": 470,
        "cases": cases,
        "current_tool_sha256": digest(Path(__file__)),
        "boundary": "Unknown is inconclusive; only a replayed candidate defense "
        "is positive evidence.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({"cases": len(cases), "manifest_sha256": manifest_sha}), flush=True)


if __name__ == "__main__":
    main()
