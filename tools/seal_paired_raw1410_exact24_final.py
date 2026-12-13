"""Seal and verify the final 1447-type paired raw1410 exact24 closure."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
from time import time_ns


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "certificates/defense-paired-safe-transport-v1/raw1410-fresh-exact24-v1"

EXACT = [("initial", "run-local-r2", "cold-audit-r1", 9)] + [
    (f"cycle-{cycle:02d}", f"cycle-{cycle:02d}-exact24-r1",
     f"cycle-{cycle:02d}-exact24-cold-audit-r1", cases)
    for cycle, cases in (
        (2, 6), (3, 5), (4, 2), (5, 2), (6, 2),
        (7, 1), (8, 1), (9, 1), (10, 1), (11, 1), (12, 1),
        (13, 1), (14, 1), (15, 1), (16, 1), (17, 1)
    )
]

CLOSURES = [
    ("initial", "full1419-refinement-r2", 1419, 6, 3),
    ("cycle-02", "cycle-02-full1425-r1", 1425, 5, 1),
    ("cycle-03", "cycle-03-full1430-r1", 1430, 2, 3),
    ("cycle-04", "cycle-04-full1432-r1", 1432, 2, 0),
    ("cycle-05", "cycle-05-full1434-r1", 1434, 2, 0),
    ("cycle-06", "cycle-06-full1436-r1", 1436, 1, 1),
    ("cycle-07", "cycle-07-full1437-r1", 1437, 1, 0),
    ("cycle-08", "cycle-08-full1438-r1", 1438, 1, 0),
    ("cycle-09", "cycle-09-full1439-r1", 1439, 1, 0),
] + [
    (f"cycle-{cycle:02d}", f"cycle-{cycle:02d}-full{1430 + cycle}-r1",
     1430 + cycle, 0 if cycle == 17 else 1, 1 if cycle == 17 else 0)
    for cycle in range(10, 18)
]


def load(path: Path):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return json.loads(raw), digest


def publish(path: Path, raw: bytes) -> str:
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
    totals = {"fresh_models": 0, "attack_states": 0,
              "single_deletion_defenses": 0, "tamper_rejections": 0}
    for stage, run_name, audit_name, cases in EXACT:
        summary_path = BASE / run_name / "summary.json"
        audit_path = BASE / audit_name / "audit.json"
        summary, summary_sha = load(summary_path)
        audit, audit_sha = load(audit_path)
        tampers = sum(int(value) for value in audit["tamper_rejections"].values())
        if (
            summary["cases"] != cases
            or summary["status_counts"] != {"exact24_unsafe": cases}
            or any(not row["minimality_complete"] for row in summary["rows"])
            or not audit["verified"]
            or audit["run_summary_sha256"] != summary_sha
            or audit["status_counts"] != {"exact24_unsafe": cases}
            or audit["minimality_defenses_replayed"]
            != sum(row["core_targets"] for row in summary["rows"])
            or tampers != 4 * cases
        ):
            raise ValueError(f"{stage}: exact record differs")
        row = {
            "stage": stage,
            "cases": cases,
            "core_sizes": [item["core_targets"] for item in summary["rows"]],
            "attack_states": audit["attack_states"],
            "single_deletion_defenses": audit["minimality_defenses_replayed"],
            "tamper_rejections": tampers,
            "summary": str(summary_path.relative_to(ROOT)),
            "summary_sha256": summary_sha,
            "audit": str(audit_path.relative_to(ROOT)),
            "audit_sha256": audit_sha,
        }
        exact_rows.append(row)
        totals["fresh_models"] += cases
        totals["attack_states"] += row["attack_states"]
        totals["single_deletion_defenses"] += row["single_deletion_defenses"]
        totals["tamper_rejections"] += tampers

    closure_rows = []
    newly_excluded = []
    for stage, directory_name, types, sat, unsat in CLOSURES:
        directory = BASE / directory_name
        paths = {
            "library": directory / "exact24-library.json.gz",
            "job": directory / "job.json.gz",
            "summary": directory / "run-local-r1/summary.json",
            "audit": directory / "cold-audit-r1/audit.json",
        }
        values = {name: load(path) for name, path in paths.items()}
        job, job_sha = values["job"]
        summary, summary_sha = values["summary"]
        audit, audit_sha = values["audit"]
        expected = {}
        if sat:
            expected["incremental_sat"] = sat
        if unsat:
            expected["incremental_unsat"] = unsat
        if (
            len(job["types"]) != types
            or summary["status_counts"] != expected
            or not audit["verified"]
            or audit["job_sha256"] != job_sha
            or audit["run_summary_sha256"] != summary_sha
        ):
            raise ValueError(f"{stage}: closure record differs")
        for result in summary["rows"]:
            if result["status"] == "incremental_unsat":
                newly_excluded.append(
                    {
                        "stage": stage,
                        "shape_class": result["shape_class"],
                        "uses_new404": result["clauses_by_library"].get("new404", 0) > 0,
                    }
                )
        closure_rows.append(
            {
                "stage": stage, "type_count": types, "sat": sat, "unsat": unsat,
                **{name: str(path.relative_to(ROOT)) for name, path in paths.items()},
                **{f"{name}_sha256": values[name][1] for name in paths},
            }
        )

    final_job, final_job_sha = load(BASE / "cycle-17-full1447-r1/job.json.gz")
    suffix = final_job["types"][1410:]
    suffix_signatures = {tuple(row["atom_counts"]) for row in suffix}
    prior_signatures = {tuple(row["atom_counts"]) for row in final_job["types"][:1410]}
    if (
        totals != {"fresh_models": 37, "attack_states": 4078,
                   "single_deletion_defenses": 337, "tamper_rejections": 148}
        or len(suffix) != 37
        or len(suffix_signatures) != 37
        or suffix_signatures & prior_signatures
        or len(newly_excluded) != 9
        or sum(row["uses_new404"] for row in newly_excluded) != 8
    ):
        raise ValueError("final aggregate or uniqueness differs")

    files = {
        path
        for path in BASE.rglob("*")
        if path.is_file()
        and not any(part.startswith("sealed-collection-") for part in path.parts)
        and ".partial-" not in path.name
    }
    files.update(ROOT.glob("tools/*paired*exact24*.py"))
    files.update(
        {
            ROOT / "tools/local_game_residual.cpp",
            ROOT / "tools/seal_paired_raw1410_exact24_iteration.py",
            ROOT / "tools/seal_paired_raw1410_exact24_final.py",
            ROOT / "docs/DEFENSE_PAIRED_RAW1410_EXACT24_ITERATION_V1.md",
            ROOT / "docs/DEFENSE_PAIRED_RAW1410_EXACT24_FINAL_V1.md",
            BASE / "sealed-collection-cycle09-r1/manifest.json",
        }
    )
    entries = []
    for path in sorted(files):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        destination = objects / digest
        if not destination.exists():
            publish(destination, raw)
        elif destination.read_bytes() != raw:
            raise ValueError("content-addressed object differs")
        entries.append({"path": str(path.relative_to(ROOT)), "sha256": digest,
                        "bytes": len(raw)})

    result = {
        "schema": "connectplay-paired-raw1410-exact24-final1447-sealed-collection-v1",
        "files": entries,
        "file_count": len(entries),
        "total_bytes": sum(row["bytes"] for row in entries),
        "publication": "fsynced exclusive temporary write + hard-link publication; no deletion",
        "base_frontier": {"types": 1410, "sat": 9, "unsat": 52},
        "exact_rounds": exact_rows,
        "exact_totals": {
            **totals,
            "status_counts": {"exact24_unsafe": 37},
            "distinct_new_incidence_types": 37,
            "unknown": 0,
            "exact24_safe": 0,
        },
        "closures": closure_rows,
        "final": {
            "type_count": 1447,
            "sat": 0,
            "unsat": 9,
            "library_sha256": closure_rows[-1]["library_sha256"],
            "job_sha256": final_job_sha,
            "summary_sha256": closure_rows[-1]["summary_sha256"],
            "audit_sha256": closure_rows[-1]["audit_sha256"],
            "last_shape_class": 864,
            "last_hnf": [4, 0, 3],
            "last_pairing": "axis-1",
            "last_unsat_clauses": 38,
        },
        "paired_61_frontier": {
            "sat": 0,
            "unsat": 61,
            "without_new404_clause": 33,
            "with_new404_clause_conditional": 28,
        },
        "newly_excluded": newly_excluded,
        "execution": {
            "host": "local", "amax77_deployed": False, "nice": 19,
            "exact_solver_sha256": hashlib.sha256(
                (BASE / "build-control-r1/local-game-residual").read_bytes()
            ).hexdigest(),
            "exact_solver_source_sha256": hashlib.sha256(
                (ROOT / "tools/local_game_residual.cpp").read_bytes()
            ).hexdigest(),
        },
        "stop_reason": "audited full1447 closure has zero SAT tasks; do not start cycle 18",
        "boundary": (
            "The nine raw1410 survivors are closed. The 28 paired conclusions using "
            "new404 clauses remain conditional on its separate full cold-audit acceptance."
        ),
    }
    raw = (json.dumps(result, indent=2) + "\n").encode()
    manifest_sha = publish(output / "manifest.json", raw)
    print({"manifest_sha256": manifest_sha, "files": len(entries),
           "bytes": result["total_bytes"], "exact_totals": result["exact_totals"],
           "paired_61_frontier": result["paired_61_frontier"]}, flush=True)


if __name__ == "__main__":
    main()
