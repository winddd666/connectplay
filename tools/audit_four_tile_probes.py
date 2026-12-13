"""Cold-audit persisted exact probes for the 48-cell four-tile screen."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import z3

from connectplay.immutable_records import read_record, write_record
from connectplay.wide_residual import FORMAT as WIDE_FORMAT
from connectplay.wide_residual import replay_wide_residual
from tools.audit_four_tile_screen import audit_skeleton, rebuild

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCREEN = (
    ROOT
    / "certificates/defense-four-tile-defense-v1/exploratory-screen-v1/screen.json"
)
DEFAULT_SCREEN_AUDIT = (
    ROOT
    / "certificates/defense-four-tile-defense-v1/independent-audit-v1/audit.json"
)
DEFAULT_PROBES = (
    ROOT / "certificates/defense-four-tile-defense-v1/exact-probes-top12-v1"
)
DEFAULT_NATIVE_AUDIT = (
    ROOT
    / "certificates/defense-wide-residual-amax77-portable-v1/"
    "independent-audit-v1/audit.json"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def row_key(row):
    return (
        row["shape_class"],
        tuple(row["source_lattice"]),
        tuple(row["abstract_index_four_hnf"]),
    )


def independent_problem(lines):
    unique_lines = tuple(sorted(set(lines)))
    pool = tuple(sorted({item for line in unique_lines for item in line}))
    variables = {item: z3.Bool(f"x_{item[0]}_{item[1]}") for item in pool}
    solver = z3.Solver()
    solver.add(
        [z3.Or([variables[item] for item in line]) for line in unique_lines]
    )
    pairs = [item for item in pool if item[1].bit_count() == 2]
    for left_index, left in enumerate(pairs):
        for right in pairs[left_index + 1 :]:
            if left[0] == right[0] and left[1] & right[1]:
                solver.add(z3.Or(z3.Not(variables[left]), z3.Not(variables[right])))
    return solver, variables


def audit_probe_result(result, expected_row):
    if (
        result.get("schema") != "connectplay-four-tile-defense-probe-v1"
        or result.get("screen_row") != expected_row
        or result.get("shape_class") != expected_row["shape_class"]
        or result.get("source_lattice") != expected_row["source_lattice"]
        or result.get("abstract_index_four_hnf")
        != expected_row["abstract_index_four_hnf"]
        or result.get("seconds_limit") != 15.0
        or result.get("max_states") != 5_000_000
        or result.get("minimize_states") != 100_000
    ):
        raise ValueError("four-tile probe source or budget binding differs")
    tiling, lines = rebuild(expected_row)
    audit_skeleton(expected_row, lines)
    search = result["search"]
    if (
        search.get("tiling")
        != {
            "cells": [list(point) for point in tiling.cells],
            "lattice": list(tiling.lattice),
            "kind_period": [1, 1],
        }
        or search.get("k") != 7
        or search.get("line_classes") != 192
        or search.get("target_variables")
        != len({item for line in lines for item in line})
        or search.get("window") is not None
        or search.get("seed_cores") != 0
        or search.get("minimize_states") != 100_000
        or any(
            search.get(name)
            for name in (
                "triple_forks",
                "centered_forks",
                "forcing_forks",
                "recursive_forks",
                "structural_only",
            )
        )
    ):
        raise ValueError("four-tile probe search geometry or flags differ")

    solver, variables = independent_problem(lines)
    attack_states = 0
    for core in search["cores"]:
        targets = core.get("targets")
        if (
            core.get("kind") != 0
            or core.get("kinds", [0]) != [0]
            or not isinstance(targets, list)
            or not targets
            or len(set(targets)) != len(targets)
            or any((0, target) not in variables for target in targets)
            or core.get("attack", {}).get("format") != WIDE_FORMAT
        ):
            raise ValueError("four-tile attack core identity differs")
        checked = replay_wide_residual(
            48, targets, core["attack"], defender=False
        )
        if checked != core["checked_states"]:
            raise ValueError("four-tile attack certificate replay count differs")
        solver.add(z3.Or([z3.Not(variables[0, target]) for target in targets]))
        attack_states += checked

    status = search["status"]
    verdict = solver.check()
    if status == "excluded_local_games":
        if verdict != z3.unsat or not search["cores"]:
            raise ValueError("four-tile excluded probe is not independently UNSAT")
        final_unsat = True
    elif status.startswith("unknown_"):
        if verdict != z3.sat or search.get("certificates"):
            raise ValueError("four-tile unknown probe learned an exclusion or defense")
        final_unsat = False
    elif status == "candidate":
        raise ValueError("unexpected candidate requires a dedicated positive audit")
    else:
        raise ValueError("invalid four-tile exact probe status")
    expected_verification = {
        "verified": True,
        "status": status,
        "attack_states": attack_states,
        "defense_states": 0,
    }
    if result.get("verification") != expected_verification:
        raise ValueError("stored four-tile probe verification differs")
    return {
        "status": status,
        "cores": len(search["cores"]),
        "attack_states": attack_states,
        "final_unsat": final_unsat,
        "residual_cover_sat": verdict == z3.sat,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screen", type=Path, default=DEFAULT_SCREEN)
    parser.add_argument("--screen-audit", type=Path, default=DEFAULT_SCREEN_AUDIT)
    parser.add_argument("--probes", type=Path, default=DEFAULT_PROBES)
    parser.add_argument("--native-audit", type=Path, default=DEFAULT_NATIVE_AUDIT)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new audit output is required")

    screen_path = args.screen.resolve(strict=True)
    screen, screen_sha = read_record(screen_path)
    screen_audit_path = args.screen_audit.resolve(strict=True)
    screen_audit, screen_audit_sha = read_record(screen_audit_path)
    probes = args.probes.resolve(strict=True)
    probe_manifest, probe_manifest_sha = read_record(probes / "manifest.json")
    native_audit_path = args.native_audit.resolve(strict=True)
    native_audit, native_audit_sha = read_record(native_audit_path)
    native_sha = probe_manifest.get("native_sha256")
    if (
        screen.get("schema") != "connectplay-four-tile-defense-screen-v1"
        or screen_sha != probe_manifest.get("screen_sha256")
        or screen_audit.get("schema")
        != "connectplay-four-tile-defense-audit-v1"
        or screen_audit.get("verified") is not True
        or screen_audit.get("screen_sha256") != screen_sha
        or probe_manifest.get("schema")
        != "connectplay-four-tile-defense-probe-manifest-v1"
        or probe_manifest.get("arguments")
        != {
            "cases": 12,
            "start_rank": 1,
            "workers": 4,
            "seconds": 15.0,
            "max_states": 5_000_000,
            "minimize_states": 100_000,
        }
        or probe_manifest.get("status_counts")
        != {"excluded_local_games": 8, "unknown_template_time": 4}
        or probe_manifest.get("current_tool_sha256")
        != digest(ROOT / "tools/probe_four_tile_defenses.py")
        or native_audit.get("schema")
        != "connectplay-wide-residual-amax77-portable-audit-v1"
        or native_audit.get("verified") is not True
        or native_audit.get("failures") != 0
        or native_audit.get("errors") != 0
        or native_sha
        not in {row["sha256"] for row in native_audit.get("source_hashes", [])}
    ):
        raise ValueError("four-tile probe manifest or source audit differs")
    rows = {row_key(row): row for row in screen["rows"]}
    ranked = screen["ranking"][:12]
    if len(rows) != 1582 or len(probe_manifest.get("cases", [])) != 12:
        raise ValueError("four-tile probe scope differs")

    audited = []
    observed_names = set()
    for rank, (ranked_row, summary) in enumerate(
        zip(ranked, probe_manifest["cases"], strict=True), 1
    ):
        key = (
            ranked_row["shape_class"],
            tuple(ranked_row["source_lattice"]),
            tuple(ranked_row["abstract_index_four_hnf"]),
        )
        result_path = probes / summary["result_file"]
        result, result_sha = read_record(result_path, summary["result_sha256"])
        if (
            key not in rows
            or summary["name"] in observed_names
            or summary["rank"] != rank
            or result.get("rank") != rank
            or result.get("screen_row") != rows[key]
            or result_sha != summary["result_sha256"]
            or result.get("native_sha256") != native_sha
        ):
            raise ValueError("four-tile probe rank or result binding differs")
        checked = audit_probe_result(result, rows[key])
        if (
            checked["status"] != summary["status"]
            or checked["cores"] != summary["cores"]
            or summary["certificates"] != 0
            or summary["verified"] is not True
        ):
            raise ValueError("four-tile probe summary differs")
        observed_names.add(summary["name"])
        audited.append(
            {
                "name": summary["name"],
                "rank": rank,
                "shape_class": summary["shape_class"],
                "source_lattice": summary["source_lattice"],
                "abstract_index_four_hnf": summary[
                    "abstract_index_four_hnf"
                ],
                "result_sha256": result_sha,
                **checked,
            }
        )

    statuses = Counter(row["status"] for row in audited)
    if dict(sorted(statuses.items())) != probe_manifest["status_counts"]:
        raise ValueError("four-tile probe audited status totals differ")
    audit = {
        "schema": "connectplay-four-tile-defense-probe-audit-v1",
        "verified": True,
        "failures": 0,
        "errors": 0,
        "screen_sha256": screen_sha,
        "screen_audit_sha256": screen_audit_sha,
        "probe_manifest_sha256": probe_manifest_sha,
        "probe_tool_sha256": probe_manifest["current_tool_sha256"],
        "native_sha256": native_sha,
        "native_audit_sha256": native_audit_sha,
        "cases": len(audited),
        "ranks": [row["rank"] for row in audited],
        "status_counts": dict(sorted(statuses.items())),
        "attack_cores": sum(row["cores"] for row in audited),
        "attack_states": sum(row["attack_states"] for row in audited),
        "independently_unsat_results": sum(row["final_unsat"] for row in audited),
        "inconclusive_sat_residuals": sum(
            row["residual_cover_sat"] for row in audited
        ),
        "rows": audited,
        "core_files_unchanged": (
            digest(screen_path) == screen_sha
            and digest(probes / "manifest.json") == probe_manifest_sha
        ),
        "current_auditor_sha256": digest(Path(__file__)),
        "boundary": "The four unknown probes remain inconclusive; this audit "
        "accepts exclusions only after certificate replay and final UNSAT.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    audit_sha = write_record(args.output, audit)
    print(
        json.dumps(
            {
                "status_counts": audit["status_counts"],
                "attack_cores": audit["attack_cores"],
                "attack_states": audit["attack_states"],
                "audit_sha256": audit_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
