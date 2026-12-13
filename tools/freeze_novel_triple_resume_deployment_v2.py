"""Freeze the 136-case resumable novel-triple deployment for amax77."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import shutil
import tarfile
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / "certificates/defense-structural-forcing-depth7-v1/proofs-v1"
PARENT_AUDIT = (
    ROOT
    / "certificates/defense-structural-forcing-depth7-v1/independent-audit-v1/audit.json"
)
LIBRARY = ROOT / "certificates/defense-novel-structural-forcing-v1/proofs-v1"
LIBRARY_AUDIT = (
    ROOT
    / "certificates/defense-novel-structural-forcing-v1/independent-audit-v1/audit.json"
)
VENDOR = ROOT / "certificates/defense-twelve-cell-frontier-v1/deployment-v4/source/vendor"
TOOLS = (
    "tools/guard_research_jobs.py",
    "tools/launch_novel_triple_resume_guarded_v2.py",
    "tools/run_novel_triple_resume_v2.py",
    "tools/run_novel_triple_case_v2.py",
    "tools/prove_novel_structural_forcing_screen.py",
    "tools/explore_triple_structural_forcing.py",
    "tools/prove_paired_structural_forcing.py",
    "tools/screen_paired_tile_defenses.py",
    "tools/screen_paired_tile_diagonal_coset.py",
    "tools/screen_triple_tile_defenses.py",
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_file(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def add_archive_file(archive, path, arcname):
    info = archive.gettarinfo(str(path), arcname=arcname)
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    info.mtime = 0
    with path.open("rb") as stream:
        archive.addfile(info, stream)


def write_archive(source, destination):
    with (
        destination.open("xb") as raw,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as zipped,
        tarfile.open(fileobj=zipped, mode="w", format=tarfile.GNU_FORMAT) as archive,
    ):
        for path in sorted(item for item in source.rglob("*") if item.is_file()):
            add_archive_file(archive, path, f"source/{path.relative_to(source)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--partial", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    partial = args.partial.resolve(strict=True)
    output = args.output.resolve()
    if output.exists():
        parser.error("deployment output must be new")

    parent, parent_sha = read_record(PARENT / "manifest.json")
    parent_audit, parent_audit_sha = read_record(PARENT_AUDIT)
    library, library_sha = read_record(LIBRARY / "manifest.json")
    library_audit, library_audit_sha = read_record(LIBRARY_AUDIT)
    types_path = LIBRARY / library["types_file"]
    catalog, types_sha = read_record(types_path, library["types_file_sha256"])
    if (
        parent.get("domain_status_counts")
        != {"paired": {"depth7_sat": 61}, "triple": {"depth7_sat": 174}}
        or parent_audit.get("verified") is not True
        or parent_audit.get("proof_manifest_sha256") != parent_sha
        or library.get("forcing_types") != 267
        or library_audit.get("verified") is not True
        or library_audit.get("proof_manifest_sha256") != library_sha
        or len(catalog.get("types", [])) != 267
    ):
        raise ValueError("novel parent or forcing library identity differs")
    parent_cases = {case["name"]: case for case in parent["cases"]}
    paired_parents = {
        name: case for name, case in parent_cases.items() if case["domain"] == "paired"
    }
    triple_parents = {
        name: case for name, case in parent_cases.items() if case["domain"] == "triple"
    }
    if len(paired_parents) != 61 or len(triple_parents) != 174:
        raise ValueError("novel depth-seven parent partition differs")

    completed = []
    completed_names = set()
    for path in sorted(partial.glob("*.json.gz")):
        proof, proof_sha = read_record(path)
        parent_case = parent_cases.get(proof.get("parent_name"))
        if (
            proof.get("schema") != "connectplay-novel-structural-forcing-proof-v1"
            or proof.get("domain") not in ("paired", "triple")
            or proof.get("status") not in ("novel_unsat", "novel_sat")
            or parent_case is None
            or proof["domain"] != parent_case["domain"]
            or proof["parent_proof_file_sha256"] != parent_case["proof_file_sha256"]
            or proof["parent_name"] in completed_names
        ):
            raise ValueError("partial novel proof identity differs")
        completed_names.add(proof["parent_name"])
        completed.append(
            {
                "parent_name": proof["parent_name"],
                "domain": proof["domain"],
                "status": proof["status"],
                "proof_file": path.name,
                "proof_file_sha256": proof_sha,
            }
        )
    completed_paired = {row["parent_name"] for row in completed if row["domain"] == "paired"}
    completed_triple = {row["parent_name"] for row in completed if row["domain"] == "triple"}
    if completed_paired != set(paired_parents) or not completed_triple <= set(triple_parents):
        raise ValueError("partial input must contain every paired survivor exactly once")

    t6_path = ROOT / parent["triple_parent_manifest"]
    t6, t6_sha = read_record(t6_path, parent["triple_parent_manifest_sha256"])
    triple_base, _ = read_record(ROOT / t6["parent_screen"], t6["parent_screen_sha256"])
    source_screen_path = ROOT / triple_base["screen"]
    source_screen, source_screen_sha = read_record(
        source_screen_path, triple_base["screen_sha256"]
    )
    source_rows = [
        row
        for row in source_screen["rows"]
        if row["skeleton"]["status"] == "pair_skeleton_sat"
    ]
    triple_order = [case for case in parent["cases"] if case["domain"] == "triple"]
    remaining = [case for case in triple_order if case["name"] not in completed_triple]
    if len(remaining) + len(completed_triple) != 174:
        raise ValueError("remaining novel triple partition differs")
    if len(completed_triple) != 38 or len(remaining) != 136:
        raise ValueError("resumable novel triple scope must be 38 completed plus 136")

    output.mkdir(parents=True)
    source = output / "source"
    source.mkdir()
    for path in sorted((ROOT / "src/connectplay").rglob("*.py")):
        if "__pycache__" not in path.parts:
            copy_file(path, source / path.relative_to(ROOT))
    for relative in TOOLS:
        copy_file(ROOT / relative, source / relative)
    for path in sorted(VENDOR.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
            copy_file(path, source / "vendor" / path.relative_to(VENDOR))

    evidence = (
        PARENT / "manifest.json",
        PARENT_AUDIT,
        t6_path,
        ROOT / parent["triple_parent_audit"],
        LIBRARY / "manifest.json",
        LIBRARY_AUDIT,
        types_path,
        source_screen_path,
    )
    for path in evidence:
        copy_file(path, source / path.relative_to(ROOT))
    for case in remaining:
        d7_path = PARENT / case["proof_file"]
        d7, d7_sha = read_record(d7_path, case["proof_file_sha256"])
        t6_proof_path = t6_path.parent / d7["parent_proof_file"]
        t6_proof, t6_proof_sha = read_record(
            t6_proof_path, d7["parent_proof_file_sha256"]
        )
        if (
            d7_sha != case["proof_file_sha256"]
            or d7["status"] != "depth7_sat"
            or t6_proof_sha != d7["parent_proof_file_sha256"]
            or t6_proof["status"] != "depth6_sat"
        ):
            raise ValueError("remaining triple proof chain differs")
        copy_file(d7_path, source / d7_path.relative_to(ROOT))
        copy_file(t6_proof_path, source / t6_proof_path.relative_to(ROOT))

    local_root = source / "local-completed"
    for row in completed:
        copy_file(partial / row["proof_file"], local_root / row["proof_file"])
    local_index = {
        "schema": "connectplay-novel-structural-local-completed-v1",
        "parent_manifest_sha256": parent_sha,
        "library_manifest_sha256": library_sha,
        "types_file_sha256": types_sha,
        "cases": completed,
        "domain_status_counts": {
            domain: dict(
                sorted(
                    Counter(
                        row["status"] for row in completed if row["domain"] == domain
                    ).items()
                )
            )
            for domain in ("paired", "triple")
        },
    }
    local_index_path = source / "local-completed-index.json"
    local_index_path.write_text(json.dumps(local_index, indent=2) + "\n")

    relative_types = types_path.relative_to(ROOT)
    job = {
        "schema": "connectplay-novel-triple-remote-job-v2",
        "parent_manifest": str((PARENT / "manifest.json").relative_to(ROOT)),
        "parent_manifest_sha256": parent_sha,
        "parent_audit_sha256": parent_audit_sha,
        "depth6_manifest_sha256": t6_sha,
        "library_manifest_sha256": library_sha,
        "library_audit_sha256": library_audit_sha,
        "types_file": str(relative_types),
        "types_file_sha256": types_sha,
        "source_screen_sha256": source_screen_sha,
        "local_completed_index_sha256": digest(local_index_path),
        "local_completed_paired_cases": 61,
        "local_completed_triple_cases": len(completed_triple),
        "remaining_triple_cases": len(remaining),
        "lanes": 4,
        "cpus_per_child": 1,
        "address_limit_bytes_per_child": 8 * 1024**3,
        "child_timeout_seconds": 1800,
        "memory_floor_bytes": 256 * 1024**3,
        "disk_floor_bytes": 100 * 1024**3,
        "authorized_stop_utc": "2026-09-06T11:59:00+00:00",
        "authorized_deadline_utc": "2026-09-06T12:00:00+00:00",
        "depth7_proof_root": str(PARENT.relative_to(ROOT)),
        "depth6_proof_root": str(t6_path.parent.relative_to(ROOT)),
        "tasks": [
            {
                "sequence": 61 + index,
                "case": case,
                "source_row": source_rows[case["parent_sequence"] - 1],
            }
            for index, case in enumerate(triple_order, 1)
            if case["name"] not in completed_triple
        ],
        "unknown_semantics": "Missing, interrupted, or failed cases remain UNKNOWN.",
    }
    job_path = source / "job.json"
    job_path.write_text(json.dumps(job, indent=2) + "\n")

    files = sorted(path for path in source.rglob("*") if path.is_file())
    source_manifest = {str(path.relative_to(source)): digest(path) for path in files}
    source_manifest_path = source / "source-manifest.json"
    source_manifest_path.write_text(
        json.dumps(source_manifest, indent=2, sort_keys=True) + "\n"
    )
    if any(
        digest(source / relative) != expected
        for relative, expected in source_manifest.items()
    ):
        raise ValueError("frozen source differs immediately after creation")
    archive = output / "source.tar.gz"
    write_archive(source, archive)
    deployment = {
        "schema": "connectplay-novel-triple-resume-deployment-v2",
        "authorized_host": "amax77",
        "authorized_hostname": "amax",
        "authorized_boot_id": "e54ff058-bbb3-49d4-baa4-a5be866519f4",
        "authorized_uid": 1000,
        "authorized_root": "/home/amax/xzq",
        "authorized_stop_utc": "2026-09-06T11:59:00+00:00",
        "authorized_deadline_utc": "2026-09-06T12:00:00+00:00",
        "lanes": 4,
        "cpus_per_child": 1,
        "nice": 19,
        "busy_cpu_ceiling": 0.20,
        "excluded_cpus": [0, 1, 2, 3, 4, 5, 7, 8, 9, 11, 14, 15, 16, 17, 18, 19],
        "address_limit_bytes_per_child": 8 * 1024**3,
        "child_timeout_seconds": 1800,
        "memory_floor_bytes": 256 * 1024**3,
        "disk_floor_bytes": 100 * 1024**3,
        "local_completed_paired_cases": 61,
        "local_completed_triple_cases": len(completed_triple),
        "remaining_triple_cases": len(remaining),
        "local_completed_index_sha256": digest(local_index_path),
        "job_file": "job.json",
        "job_file_sha256": digest(job_path),
        "source_manifest_sha256": digest(source_manifest_path),
        "archive": archive.name,
        "archive_sha256": digest(archive),
        "archive_bytes": archive.stat().st_size,
        "launcher": "tools/launch_novel_triple_resume_guarded_v2.py",
        "runner": "tools/run_novel_triple_resume_v2.py",
        "case_worker": "tools/run_novel_triple_case_v2.py",
        "output": "results-v2",
        "no_delete_operations": True,
        "resumability": "Each successful or failed case is immutably published; reruns validate and skip published cases.",
        "unknown_semantics": "Only audited UNSAT is exclusion; all failures remain UNKNOWN.",
    }
    deployment_path = output / "deployment.json"
    deployment_path.write_text(json.dumps(deployment, indent=2) + "\n")
    print(
        json.dumps(
            {
                "local_status_counts": local_index["domain_status_counts"],
                "remaining_triple_cases": len(remaining),
                "source_files": len(source_manifest),
                "source_manifest_sha256": deployment["source_manifest_sha256"],
                "archive_sha256": deployment["archive_sha256"],
                "deployment_sha256": digest(deployment_path),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
