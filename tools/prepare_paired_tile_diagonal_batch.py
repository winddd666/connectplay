"""Freeze the 79 unresolved m+n-even paired-tile CEGAR problems."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from tools.probe_paired_tile_diagonal_coset import row_key, verify_probe
from tools.screen_paired_tile_diagonal_coset import diagonal_paired_tiling

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCREEN = (
    ROOT
    / "certificates/defense-paired-tile-diagonal-v1/"
    "exploratory-screen-v1/screen.json"
)
DEFAULT_AUDIT = (
    ROOT
    / "certificates/defense-paired-tile-diagonal-v1/"
    "independent-audit-v2/audit.json"
)
DEFAULT_AUDIT_SHA256 = (
    "fb19a704da1aaf55dce78a1815779841099958649b62c9f2fe580fb65dc58225"
)
DEFAULT_PROBES = (
    ROOT
    / "certificates/defense-paired-tile-diagonal-v1/"
    "exact-probes-top12-v1/manifest.json",
    ROOT
    / "certificates/defense-paired-tile-diagonal-v1/"
    "exact-probe-novel-rank25-v1/manifest.json",
)
SECONDS = 120
MAX_STATES = 5_000_000
MINIMIZE_STATES = 100_000


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def value_digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def ordered_sat_rows(screen):
    return sorted(
        (
            row
            for row in screen["rows"]
            if row["skeleton"]["status"] == "pair_skeleton_sat"
        ),
        key=lambda row: (
            len(row["skeleton"]["model_targets"]),
            row["skeleton"]["target_variables"],
            -row["geometry"]["unique_protectable_line_classes"],
            row["shape_class"],
            row["source_lattice"],
        ),
    )


def load_probes(paths, screen_sha, rows, priorities, audit):
    probes = {}
    manifest_hashes = {}
    summaries = []
    expected_manifest_hashes = {
        audit["probe_manifest_sha256"],
        *audit["additional_probe_manifests"].values(),
    }
    for manifest_path in paths:
        manifest, manifest_sha = read_record(manifest_path)
        if (
            manifest.get("schema")
            != "connectplay-paired-tile-diagonal-probe-manifest-v1"
            or manifest.get("screen_sha256") != screen_sha
            or manifest_sha not in expected_manifest_hashes
            or len(manifest.get("cases", []))
            != manifest.get("arguments", {}).get("cases")
        ):
            raise ValueError("diagonal probe manifest identity differs")
        relative_manifest = str(manifest_path.relative_to(ROOT))
        manifest_hashes[relative_manifest] = manifest_sha
        for summary in manifest["cases"]:
            result_path = manifest_path.parent / summary["result_file"]
            result, result_sha = read_record(result_path, summary["result_sha256"])
            key = row_key(result["screen_row"])
            if (
                key not in rows
                or key in probes
                or result["screen_row"] != rows[key]
                or result["rank"] != priorities[key]
                or summary["rank"] != priorities[key]
                or result["shape_class"] != summary["shape_class"]
                or result["source_lattice"] != summary["source_lattice"]
                or result_sha != summary["result_sha256"]
            ):
                raise ValueError("diagonal probe result binding differs")
            checked = verify_probe(rows[key], result["search"])
            if (
                checked != result["verification"]
                or checked["status"] != summary["status"]
                or summary["verified"] is not True
                or len(result["search"]["cores"]) != summary["cores"]
            ):
                raise ValueError("diagonal probe replay or summary differs")
            record = {
                "rank": priorities[key],
                "shape_class": key[0],
                "source_lattice": list(key[1]),
                "status": checked["status"],
                "cores": len(result["search"]["cores"]),
                "manifest": relative_manifest,
                "manifest_sha256": manifest_sha,
                "result": str(result_path.relative_to(ROOT)),
                "result_sha256": result_sha,
            }
            probes[key] = {"result": result, "record": record}
            summaries.append(record)
    if (
        set(manifest_hashes.values()) != expected_manifest_hashes
        or len(probes) != 13
        or Counter(item["record"]["status"] for item in probes.values())
        != {"excluded_local_games": 12, "unknown_template_time": 1}
    ):
        raise ValueError("diagonal probe coverage differs from the source audit")
    return probes, manifest_hashes, sorted(summaries, key=lambda row: row["rank"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--screen", type=Path, default=DEFAULT_SCREEN)
    parser.add_argument("--source-audit", type=Path, default=DEFAULT_AUDIT)
    parser.add_argument(
        "--source-audit-sha256", default=DEFAULT_AUDIT_SHA256
    )
    parser.add_argument("--probe-manifest", type=Path, action="append")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    screen_path = args.screen.resolve(strict=True)
    screen, screen_sha = read_record(screen_path)
    audit_path = args.source_audit.resolve(strict=True)
    audit, audit_sha = read_record(audit_path, args.source_audit_sha256)
    if (
        screen.get("schema") != "connectplay-paired-tile-diagonal-screen-v1"
        or screen.get("paired_witnesses") != 226
        or screen.get("status_counts")
        != {"pair_skeleton_sat": 91, "pair_skeleton_unsat": 135}
        or not screen.get("all_transversals_verified")
        or not screen.get("all_rooted_line_counts_verified")
        or audit.get("schema") != "connectplay-paired-tile-diagonal-audit-v1"
        or audit.get("verified") is not True
        or audit.get("screen_sha256") != screen_sha
        or audit.get("status_counts") != screen["status_counts"]
        or audit.get("probe_status_counts")
        != {"excluded_local_games": 12, "unknown_template_time": 1}
        or audit.get("all_24_residue_transversals_rebuilt") is not True
        or audit.get("all_96_rooted_line_sets_rebuilt") is not True
    ):
        raise ValueError("diagonal source screen or audit scope differs")
    all_rows = {row_key(row): row for row in screen["rows"]}
    if len(all_rows) != 226:
        raise ValueError("diagonal source screen has duplicate rows")
    ordered = ordered_sat_rows(screen)
    rows = {row_key(row): row for row in ordered}
    priorities = {row_key(row): index for index, row in enumerate(ordered, 1)}
    if len(rows) != 91:
        raise ValueError("diagonal SAT scope differs")
    stored_ranking = [
        (item["rank"], item["shape_class"], tuple(item["source_lattice"]))
        for item in screen["ranking"]
    ]
    rebuilt_ranking = [
        (index, row["shape_class"], tuple(row["source_lattice"]))
        for index, row in enumerate(ordered[: len(stored_ranking)], 1)
    ]
    if stored_ranking != rebuilt_ranking:
        raise ValueError("diagonal full ordering does not extend stored ranking")
    probe_paths = tuple(
        path.resolve(strict=True)
        for path in (args.probe_manifest or DEFAULT_PROBES)
    )
    probes, probe_hashes, probe_summaries = load_probes(
        probe_paths, screen_sha, rows, priorities, audit
    )
    excluded = {
        key for key, item in probes.items() if item["record"]["status"].startswith("excluded_")
    }
    pending = [row for row in ordered if row_key(row) not in excluded]
    if len(excluded) != 12 or len(pending) != 79:
        raise ValueError("diagonal unresolved case count differs")
    args.output.mkdir(parents=True)
    cases = []
    source_statuses = Counter()
    total_seed_cores = 0
    for pending_index, row in enumerate(pending, 1):
        key = row_key(row)
        tiling, shift = diagonal_paired_tiling(
            row["source_cells"], row["source_lattice"]
        )
        lines = tiling.intersection_classes(7)
        pool = {item for line in lines for item in line}
        if (
            len(lines) != 96
            or any(not line for line in lines)
            or len(pool) != row["skeleton"]["target_variables"]
            or list(shift) != row["pair_shift_physical"]
            or [list(point) for point in tiling.cells] != row["paired_cells"]
            or list(tiling.lattice) != row["paired_lattice"]
        ):
            raise ValueError("diagonal prepared problem geometry differs")
        probe = probes.get(key)
        if probe is None:
            prior_status = None
            seed_cores = []
            seed_source = None
            source_statuses["unprobed"] += 1
        else:
            prior_status = probe["record"]["status"]
            if not prior_status.startswith("unknown_"):
                raise ValueError("terminal diagonal probe entered pending scope")
            seed_cores = probe["result"]["search"]["cores"]
            seed_source = probe["record"]
            source_statuses[prior_status] += 1
        problem = {
            "schema": "connectplay-paired-tile-diagonal-cover-problem-v1",
            "priority": priorities[key],
            "pending_index": pending_index,
            "shape_class": row["shape_class"],
            "source_cells": row["source_cells"],
            "source_lattice": row["source_lattice"],
            "pair_subgroup": "m+n-even",
            "pair_subgroup_mod2_kernel": [1, 1],
            "pair_shift_tile_coordinates": [1, 0],
            "pair_shift_physical": list(shift),
            "paired_cells": row["paired_cells"],
            "paired_lattice": row["paired_lattice"],
            "k": 7,
            "raw_rooted_line_orbits": 96,
            "unique_line_classes": len(set(lines)),
            "target_variables": len(pool),
            "screen": str(screen_path.relative_to(ROOT)),
            "screen_sha256": screen_sha,
            "source_audit": str(audit_path.relative_to(ROOT)),
            "source_audit_sha256": audit_sha,
            "screen_row": row,
            "seed_cores": seed_cores,
            "seed_source": seed_source,
            "run_budget": {
                "seconds": SECONDS,
                "max_states": MAX_STATES,
                "minimize_states": MINIMIZE_STATES,
                "max_rounds": 100_000,
            },
        }
        problem["problem_sha256"] = value_digest(problem)
        name = (
            f"pending-{pending_index:03d}-rank-{priorities[key]:03d}-"
            f"shape-{row['shape_class']:04d}-"
            f"hnf-{'-'.join(map(str, row['source_lattice']))}-diag"
        )
        problem_path = args.output / f"{name}.json.gz"
        file_sha = write_record(problem_path, problem)
        cases.append(
            {
                "name": name,
                "problem": problem_path.name,
                "file_sha256": file_sha,
                "problem_sha256": problem["problem_sha256"],
                "pending_index": pending_index,
                "priority": priorities[key],
                "shape_class": row["shape_class"],
                "source_lattice": row["source_lattice"],
                "line_classes": 96,
                "target_variables": len(pool),
                "seed_cores": len(seed_cores),
                "prior_status": prior_status,
                "max_states": MAX_STATES,
            }
        )
        total_seed_cores += len(seed_cores)
    if source_statuses != {"unprobed": 78, "unknown_template_time": 1}:
        raise ValueError("diagonal pending source status count differs")
    manifest = {
        "schema": "connectplay-paired-tile-diagonal-cover-manifest-v1",
        "scope": "all 79 unresolved m+n-even paired-tile directions",
        "screen": str(screen_path.relative_to(ROOT)),
        "screen_sha256": screen_sha,
        "source_audit": str(audit_path.relative_to(ROOT)),
        "source_audit_sha256": audit_sha,
        "source_sat_cases": 91,
        "excluded_probe_cases": 12,
        "cases_count": len(cases),
        "source_status_counts": dict(sorted(source_statuses.items())),
        "seconds_per_case": SECONDS,
        "max_states": MAX_STATES,
        "minimize_states": MINIMIZE_STATES,
        "seeded_cases": sum(bool(row["seed_cores"]) for row in cases),
        "seed_cores": total_seed_cores,
        "probe_manifests": dict(sorted(probe_hashes.items())),
        "probe_results": probe_summaries,
        "cases": cases,
        "current_tool_sha256": digest(Path(__file__)),
        "boundary": "Unknown remains inconclusive. Only a cold-replayed candidate "
        "defense is positive evidence.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "cases": len(cases),
                "source_status_counts": dict(sorted(source_statuses.items())),
                "seed_cores": total_seed_cores,
                "manifest_sha256": manifest_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
