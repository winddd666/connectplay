"""Seal the paired raw1410 exact24 cycle-9 checkpoint and recovery metadata."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
from time import time_ns


ROOT = Path(__file__).resolve().parents[1]
BASE = (
    ROOT
    / "certificates"
    / "defense-paired-safe-transport-v1"
    / "raw1410-fresh-exact24-v1"
)

EXACT_STAGES = [
    ("initial", "run-local-r2/summary.json", "cold-audit-r1/audit.json", 9),
    *[
        (
            f"cycle-{cycle:02d}",
            f"cycle-{cycle:02d}-exact24-r1/summary.json",
            f"cycle-{cycle:02d}-exact24-cold-audit-r1/audit.json",
            cases,
        )
        for cycle, cases in ((2, 6), (3, 5), (4, 2), (5, 2), (6, 2), (7, 1), (8, 1), (9, 1))
    ],
]

CLOSURE_STAGES = [
    ("initial", "full1419-refinement-r2", 1419, 6, 3),
    ("cycle-02", "cycle-02-full1425-r1", 1425, 5, 1),
    ("cycle-03", "cycle-03-full1430-r1", 1430, 2, 3),
    ("cycle-04", "cycle-04-full1432-r1", 1432, 2, 0),
    ("cycle-05", "cycle-05-full1434-r1", 1434, 2, 0),
    ("cycle-06", "cycle-06-full1436-r1", 1436, 1, 1),
    ("cycle-07", "cycle-07-full1437-r1", 1437, 1, 0),
    ("cycle-08", "cycle-08-full1438-r1", 1438, 1, 0),
    ("cycle-09", "cycle-09-full1439-r1", 1439, 1, 0),
]

TOOLS = [
    "tools/run_paired_raw1410_fresh_exact24.py",
    "tools/audit_paired_raw1410_fresh_exact24.py",
    "tools/prepare_paired_raw1410_exact24_refinement.py",
    "tools/run_paired_raw1410_exact24_refinement.py",
    "tools/audit_paired_raw1410_exact24_refinement.py",
    "tools/run_paired_fresh_exact24_cycle.py",
    "tools/audit_paired_fresh_exact24_cycle.py",
    "tools/prepare_paired_exact24_cycle_refinement.py",
    "tools/run_paired_exact24_cycle_refinement.py",
    "tools/audit_paired_exact24_cycle_refinement.py",
    "tools/mine_paired_exact24_alternative_cores.py",
    "tools/audit_paired_exact24_alternative_cores.py",
    "tools/mine_paired_exact24_alternative_cores_v2.py",
    "tools/mine_paired_exact24_alternative_cores_v3.py",
    "tools/audit_paired_exact24_alternative_cores_v2.py",
    "tools/seal_paired_raw1410_exact24_iteration.py",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path):
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return json.loads(raw), hashlib.sha256(path.read_bytes()).hexdigest()


def publish(path: Path, raw: bytes) -> str:
    """Publish a new path only after a complete fsynced temporary write."""
    temporary = path.with_name(f"{path.name}.partial-{os.getpid()}-{time_ns()}")
    with temporary.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.link(temporary, path)
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(exist_ok=False)
    objects = output / "objects"
    objects.mkdir()

    exact_rows = []
    total_cases = total_states = total_deletions = total_tampers = 0
    for name, summary_name, audit_name, expected_cases in EXACT_STAGES:
        summary_path, audit_path = BASE / summary_name, BASE / audit_name
        summary, summary_sha = load(summary_path)
        audit, audit_sha = load(audit_path)
        if summary["cases"] != expected_cases or summary["status_counts"] != {
            "exact24_unsafe": expected_cases
        }:
            raise ValueError(f"{name}: exact status/count differs")
        if (
            not audit["verified"]
            or audit["run_summary_sha256"] != summary_sha
            or audit["cases"] != expected_cases
            or audit["status_counts"] != {"exact24_unsafe": expected_cases}
            or any(not row["minimality_complete"] for row in summary["rows"])
        ):
            raise ValueError(f"{name}: exact audit binding differs")
        tamper_count = sum(int(value) for value in audit["tamper_rejections"].values())
        if tamper_count != 4 * expected_cases:
            raise ValueError(f"{name}: tamper count differs")
        exact_rows.append(
            {
                "stage": name,
                "cases": expected_cases,
                "core_sizes": [row["core_targets"] for row in summary["rows"]],
                "attack_states": audit["attack_states"],
                "single_deletion_defenses": audit["minimality_defenses_replayed"],
                "tamper_rejections": tamper_count,
                "summary": str(summary_path.relative_to(ROOT)),
                "summary_sha256": summary_sha,
                "audit": str(audit_path.relative_to(ROOT)),
                "audit_sha256": audit_sha,
            }
        )
        total_cases += expected_cases
        total_states += audit["attack_states"]
        total_deletions += audit["minimality_defenses_replayed"]
        total_tampers += tamper_count

    closure_rows = []
    for name, directory_name, type_count, expected_sat, expected_unsat in CLOSURE_STAGES:
        directory = BASE / directory_name
        paths = {
            "library": directory / "exact24-library.json.gz",
            "job": directory / "job.json.gz",
            "summary": directory / "run-local-r1" / "summary.json",
            "audit": directory / "cold-audit-r1" / "audit.json",
        }
        values = {key: load(path) for key, path in paths.items()}
        job, job_sha = values["job"]
        summary, summary_sha = values["summary"]
        audit, audit_sha = values["audit"]
        counts = dict(summary["status_counts"])
        if expected_unsat == 0:
            expected_counts = {"incremental_sat": expected_sat}
        else:
            expected_counts = {
                "incremental_sat": expected_sat,
                "incremental_unsat": expected_unsat,
            }
        if (
            counts != expected_counts
            or len(job["types"]) != type_count
            or not audit["verified"]
            or audit["job_sha256"] != job_sha
            or audit["run_summary_sha256"] != summary_sha
        ):
            raise ValueError(f"{name}: closure status or binding differs")
        closure_rows.append(
            {
                "stage": name,
                "type_count": type_count,
                "sat": expected_sat,
                "unsat": expected_unsat,
                "survivor_shapes": [
                    row["shape_class"]
                    for row in summary["rows"]
                    if row["status"] == "incremental_sat"
                ],
                **{
                    key: str(paths[key].relative_to(ROOT))
                    for key in ("library", "job", "summary", "audit")
                },
                **{
                    f"{key}_sha256": values[key][1]
                    for key in ("library", "job", "summary", "audit")
                },
            }
        )

    final_job, final_job_sha = load(BASE / "cycle-09-full1439-r1/job.json.gz")
    new_types = final_job["types"][1410:]
    signatures = {tuple(row["atom_counts"]) for row in new_types}
    prior_signatures = {tuple(row["atom_counts"]) for row in final_job["types"][:1410]}
    if (
        total_cases != 29
        or len(new_types) != 29
        or len(signatures) != 29
        or signatures & prior_signatures
    ):
        raise ValueError("cumulative exact24 type uniqueness differs")
    task = final_job["tasks"][0]
    model_stats = task["full_union_model"]["stats"]
    if (
        task["baseline_case"]["shape_class"] != 864
        or model_stats["targets"] != 38
        or model_stats["minimal_target_count"] != 26
    ):
        raise ValueError("final survivor identity differs")

    alternative_summary, alternative_summary_sha = load(
        BASE / "cycle-09-alternative-cores-r1/summary.json"
    )
    alternative_audit, alternative_audit_sha = load(
        BASE / "cycle-09-alternative-cores-cold-audit-r1/audit.json"
    )
    if (
        not alternative_audit["verified"]
        or alternative_audit["run_summary_sha256"] != alternative_summary_sha
        or alternative_audit["orders"] != 12
        or alternative_audit["unique_types"] != 1
    ):
        raise ValueError("alternative-order audit differs")

    checkpoint_path = BASE / "cycle-09-alternative-cores-v3-r1/seed-000-raw.json.gz"
    checkpoint, checkpoint_sha = load(checkpoint_path)
    checkpoint_statuses = {}
    for row in checkpoint["deletion_checks"]:
        checkpoint_statuses[row["status"]] = checkpoint_statuses.get(row["status"], 0) + 1
    if len(checkpoint["core_targets"]) != 20 or not checkpoint_statuses.get("unknown_limit"):
        raise ValueError("incomplete alternative checkpoint differs")

    selected_files = {
        path
        for path in BASE.rglob("*")
        if path.is_file()
        and not path.is_relative_to(output)
        and ".partial-" not in path.name
    }
    selected_files.update(ROOT / name for name in TOOLS)
    selected_files.add(ROOT / "docs/DEFENSE_PAIRED_RAW1410_EXACT24_ITERATION_V1.md")
    entries = []
    for path in sorted(selected_files):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        destination = objects / digest
        if not destination.exists():
            publish(destination, raw)
        elif destination.read_bytes() != raw:
            raise ValueError("content-addressed object differs")
        entries.append(
            {
                "path": str(path.relative_to(ROOT)),
                "sha256": digest,
                "bytes": len(raw),
            }
        )

    resume = {
        "cycle10_exact": [
            "taskset", "-c", "5", "nice", "-n", "19", ".venv/bin/python", "-m",
            "tools.run_paired_fresh_exact24_cycle",
            str((BASE / "cycle-09-full1439-r1/job.json.gz").relative_to(ROOT)),
            str((BASE / "cycle-09-full1439-r1/run-local-r1").relative_to(ROOT)),
            str((BASE / "cycle-09-full1439-r1/cold-audit-r1").relative_to(ROOT)),
            str((BASE / "cycle-10-exact24-r1").relative_to(ROOT)),
            "--source-job-sha256", final_job_sha,
            "--native", str((BASE / "build-control-r1/local-game-residual").relative_to(ROOT)),
            "--max-states", "1000000", "--process-seconds", "10",
        ],
        "cycle10_exact_audit": [
            "taskset", "-c", "5", "nice", "-n", "19", ".venv/bin/python", "-m",
            "tools.audit_paired_fresh_exact24_cycle",
            str((BASE / "cycle-10-exact24-r1").relative_to(ROOT)),
            str((BASE / "cycle-10-exact24-cold-audit-r1").relative_to(ROOT)),
        ],
        "then": [
            "tools.prepare_paired_exact24_cycle_refinement --cycle 10 (substitute the audited cycle-10 exact hashes)",
            "tools.run_paired_exact24_cycle_refinement (substitute the new job hash)",
            "tools.audit_paired_exact24_cycle_refinement (substitute the same job hash)",
        ],
    }
    result = {
        "schema": "connectplay-paired-raw1410-exact24-iteration-sealed-collection-v1",
        "files": entries,
        "file_count": len(entries),
        "total_bytes": sum(row["bytes"] for row in entries),
        "publication": "fsynced exclusive temporary write + hard-link publication; no deletion",
        "base1410": {
            "job_sha256": "4f6bad89f80ba0f79b5594ac7991c4758a18c730108a96aa104ea321277cbb08",
            "summary_sha256": "5da5e2e95d1c425ae2fae1630a674bd5ebda93052b1cf45cd67ef6b39249f88d",
            "audit_sha256": "63f72d50334ed4f8bd05dc797ae2388f8b090d62ae02162f174dd976f63970e7",
            "sat": 9,
        },
        "exact_rounds": exact_rows,
        "exact_totals": {
            "fresh_models": total_cases,
            "status_counts": {"exact24_unsafe": total_cases},
            "distinct_new_incidence_types": len(signatures),
            "attack_states": total_states,
            "single_deletion_defenses": total_deletions,
            "tamper_rejections": total_tampers,
            "unknown": 0,
            "exact24_safe": 0,
        },
        "closures": closure_rows,
        "checkpoint": {
            "library_types": 1439,
            "original_nine_excluded": 8,
            "remaining_sat": 1,
            "shape_class": 864,
            "hnf": [4, 0, 3],
            "pairing": "axis-1",
            "model_targets": model_stats["targets"],
            "minimal_model_targets": model_stats["minimal_target_count"],
            "latest_attack_core_targets": exact_rows[-1]["core_sizes"][0],
            "job_sha256": final_job_sha,
            "summary_sha256": closure_rows[-1]["summary_sha256"],
            "audit_sha256": closure_rows[-1]["audit_sha256"],
        },
        "alternative_orders": {
            "orders": alternative_audit["orders"],
            "unique_types": alternative_audit["unique_types"],
            "summary_sha256": alternative_summary_sha,
            "audit_sha256": alternative_audit_sha,
        },
        "incomplete_branches": [
            {
                "path": str(checkpoint_path.relative_to(ROOT)),
                "sha256": checkpoint_sha,
                "core_targets": len(checkpoint["core_targets"]),
                "deletion_status_counts": checkpoint_statuses,
                "contributes_type": False,
                "reason": "unknown_limit deletion result and no completed minimality certificate",
            },
            {
                "path": str((BASE / "cycle-09-alternative-cores-v2-r1").relative_to(ROOT)),
                "contributes_type": False,
                "reason": "empty stopped factorial-canonicalization branch",
            },
            {
                "path": str((BASE / "full1419-refinement-r1").relative_to(ROOT)),
                "contributes_type": False,
                "reason": "preserved partial retry with incorrect relative source path",
            },
        ],
        "execution": {
            "host": "local",
            "amax77_deployed": False,
            "nice": 19,
            "exact_solver_sha256": sha256(BASE / "build-control-r1/local-game-residual"),
            "exact_solver_source_sha256": sha256(ROOT / "tools/local_game_residual.cpp"),
        },
        "resume": resume,
        "boundary": (
            "SAT means structural-library avoidance, not exact LocalGame safety; "
            "the inherited new404 full-cold-audit dependency remains separate; UNKNOWN is inconclusive."
        ),
    }
    raw = (json.dumps(result, indent=2) + "\n").encode()
    manifest_sha = publish(output / "manifest.json", raw)
    print(
        {
            "manifest_sha256": manifest_sha,
            "files": len(entries),
            "bytes": result["total_bytes"],
            "fresh_models": total_cases,
            "attack_states": total_states,
            "single_deletion_defenses": total_deletions,
            "final_sat": 1,
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
