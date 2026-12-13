"""Assemble the frozen partial and resumable novel-structural screen results."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PARENT = ROOT / "certificates/defense-structural-forcing-depth7-v1/proofs-v1"
DEFAULT_PARENT_AUDIT = ROOT / (
    "certificates/defense-structural-forcing-depth7-v1/"
    "independent-audit-v1/audit.json"
)
DEFAULT_LIBRARY = ROOT / "certificates/defense-novel-structural-forcing-v1/proofs-v1"
DEFAULT_LIBRARY_AUDIT = ROOT / (
    "certificates/defense-novel-structural-forcing-v1/"
    "independent-audit-v1/audit.json"
)
DEFAULT_PARTIAL = ROOT / (
    "certificates/defense-novel-structural-forcing-v1/partial-r2-combined"
)
DEFAULT_RESUME_DEPLOYMENT = ROOT / (
    "certificates/defense-novel-structural-forcing-v1/"
    "deployment-triple-remaining-r6-resumable"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def publish(source: Path, destination: Path) -> str:
    """Publish an immutable byte-identical file without replacing anything."""
    actual = digest(source)
    if destination.exists():
        raise FileExistsError(f"assembly destination already exists: {destination}")
    try:
        os.link(source, destination)
    except OSError:
        with source.open("rb") as source_handle, destination.open("xb") as target:
            while chunk := source_handle.read(1024 * 1024):
                target.write(chunk)
    if digest(destination) != actual:
        raise ValueError(f"published proof differs: {destination}")
    return actual


def make_row(name: str, proof: dict, proof_sha: str, parent_case: dict) -> dict:
    domain = proof.get("domain")
    if (
        proof.get("schema") != "connectplay-novel-structural-forcing-proof-v1"
        or domain not in ("paired", "triple")
        or proof.get("parent_name") != parent_case["name"]
        or proof.get("parent_proof_file") != parent_case["proof_file"]
        or proof.get("parent_proof_file_sha256")
        != parent_case["proof_file_sha256"]
        or proof.get("shape_class") != parent_case["shape_class"]
        or proof.get("source_lattice") != parent_case["source_lattice"]
        or proof.get("status") not in ("novel_sat", "novel_unsat")
        or not isinstance(proof.get("novel_clauses"), list)
        or not isinstance(proof.get("novel_clauses_by_type"), dict)
        or not isinstance(proof.get("separation_rounds"), int)
    ):
        raise ValueError(f"novel proof identity or conclusive status differs: {name}")
    status = proof["status"]
    core = proof.get("unsat_core")
    model = proof.get("model_targets")
    if (status == "novel_unsat" and (not core or model is not None)) or (
        status == "novel_sat" and (core is not None or model is None)
    ):
        raise ValueError(f"novel proof conclusion fields differ: {name}")
    row = {
        "name": name,
        "domain": domain,
        "parent_name": parent_case["name"],
        "shape_class": parent_case["shape_class"],
        "source_lattice": parent_case["source_lattice"],
        "status": status,
        "novel_clauses": len(proof["novel_clauses"]),
        "novel_clauses_by_type": proof["novel_clauses_by_type"],
        "separation_rounds": proof["separation_rounds"],
        "unsat_core_clauses": None if core is None else len(core),
        "proof_file": f"{name}.json.gz",
        "proof_file_sha256": proof_sha,
    }
    if domain == "paired":
        if proof.get("pairing") != parent_case.get("pairing"):
            raise ValueError(f"novel paired identity differs: {name}")
        row["screen_schema"] = parent_case["screen_schema"]
        row["pairing"] = parent_case["pairing"]
    else:
        for key in (
            "parent_sequence",
            "triple_subgroup",
            "triple_subgroup_mod3_kernel",
        ):
            if proof.get(key) != parent_case.get(key):
                raise ValueError(f"novel triple identity differs: {name}")
            row[key] = parent_case[key]
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resume_results", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--partial", type=Path, default=DEFAULT_PARTIAL)
    parser.add_argument("--resume-deployment", type=Path, default=DEFAULT_RESUME_DEPLOYMENT)
    parser.add_argument("--parent", type=Path, default=DEFAULT_PARENT)
    parser.add_argument("--parent-audit", type=Path, default=DEFAULT_PARENT_AUDIT)
    parser.add_argument("--library", type=Path, default=DEFAULT_LIBRARY)
    parser.add_argument("--library-audit", type=Path, default=DEFAULT_LIBRARY_AUDIT)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("output must be a new directory below an existing directory")

    partial = args.partial.resolve(strict=True)
    resume = args.resume_results.resolve(strict=True)
    resume_deployment_root = args.resume_deployment.resolve(strict=True)
    parent_root = args.parent.resolve(strict=True)
    parent_path = parent_root / "manifest.json"
    parent, parent_sha = read_record(parent_path)
    parent_audit_path = args.parent_audit.resolve(strict=True)
    parent_audit, parent_audit_sha = read_record(parent_audit_path)
    library_root = args.library.resolve(strict=True)
    library_path = library_root / "manifest.json"
    library, library_sha = read_record(library_path)
    library_audit_path = args.library_audit.resolve(strict=True)
    library_audit, library_audit_sha = read_record(library_audit_path)
    catalog_path = library_root / library["types_file"]
    catalog, catalog_sha = read_record(catalog_path, library["types_file_sha256"])
    if (
        parent.get("domain_status_counts")
        != {"paired": {"depth7_sat": 61}, "triple": {"depth7_sat": 174}}
        or parent_audit.get("verified") is not True
        or parent_audit.get("proof_manifest_sha256") != parent_sha
        or library.get("forcing_types") != 267
        or library_audit.get("verified") is not True
        or library_audit.get("proof_manifest_sha256") != library_sha
        or len(catalog.get("types", [])) != 267
        or catalog_sha != library["types_file_sha256"]
    ):
        raise ValueError("parent or novel forcing library identity differs")

    deployment, deployment_sha = read_record(
        resume_deployment_root / "deployment.json"
    )
    job_path = resume_deployment_root / "source/job.json"
    job, job_sha = read_record(job_path, deployment["job_file_sha256"])
    binding, binding_sha = read_record(resume / "job-binding.json")
    remote_manifest, remote_manifest_sha = read_record(resume / "manifest.json")
    remote_rows = {row["name"]: row for row in remote_manifest.get("cases", [])}
    if (
        deployment.get("schema") != "connectplay-novel-triple-resume-deployment-v2"
        or job.get("schema") != "connectplay-novel-triple-remote-job-v2"
        or job_sha != deployment["job_file_sha256"]
        or job.get("remaining_triple_cases") != 136
        or len(job.get("tasks", [])) != 136
        or binding
        != {
            "schema": "connectplay-novel-triple-resume-binding-v1",
            "job_file_sha256": job_sha,
            "expected_cases": 136,
        }
        or remote_manifest.get("schema")
        != "connectplay-novel-triple-remote-batch-v2"
        or remote_manifest.get("job_file_sha256") != job_sha
        or remote_manifest.get("expected_cases") != 136
        or remote_manifest.get("completed_cases") != 136
        or len(remote_rows) != 136
        or set(remote_manifest.get("status_counts", {}))
        - {"novel_sat", "novel_unsat"}
    ):
        raise ValueError("resumable deployment, job, binding, or manifest differs")

    parent_cases = list(parent["cases"])
    paired = [case for case in parent_cases if case["domain"] == "paired"]
    triple = [case for case in parent_cases if case["domain"] == "triple"]
    if len(paired) != 61 or len(triple) != 174:
        raise ValueError("parent survivor partition differs")
    expected = [
        (index, "paired", case) for index, case in enumerate(paired, 1)
    ] + [
        (61 + index, "triple", case) for index, case in enumerate(triple, 1)
    ]
    task_names = {
        f"novel-{task['sequence']:03d}-triple-{task['case']['name']}"
        for task in job["tasks"]
    }
    if task_names != set(remote_rows):
        raise ValueError("remote result names differ from frozen remaining job")

    args.output.mkdir()
    completed = []
    partial_names = set()
    remote_names = set()
    for sequence, domain, parent_case in expected:
        name = f"novel-{sequence:03d}-{domain}-{parent_case['name']}"
        if sequence <= 99:
            source = partial / f"{name}.json.gz"
            partial_names.add(name)
        else:
            source_row = remote_rows.get(name)
            if source_row is None or source_row.get("status") not in (
                "novel_sat",
                "novel_unsat",
            ):
                raise ValueError(f"remote case is absent or inconclusive: {name}")
            source = resume / source_row["proof_file"]
            if digest(source) != source_row.get("proof_file_sha256"):
                raise ValueError(f"remote proof digest differs: {name}")
            remote_names.add(name)
        proof, proof_sha = read_record(source)
        row = make_row(name, proof, proof_sha, parent_case)
        published_sha = publish(source, args.output / row["proof_file"])
        if published_sha != proof_sha:
            raise ValueError(f"published proof digest differs: {name}")
        completed.append(row)

    actual_partial_names = {
        path.name[:-8] for path in partial.glob("novel-*.json.gz")
    }
    if partial_names != actual_partial_names or remote_names != set(remote_rows):
        raise ValueError("partial or remote proof inventory has gaps or extras")
    completed.sort(key=lambda row: row["name"])
    domain_counts = {
        domain: dict(
            sorted(
                Counter(
                    row["status"] for row in completed if row["domain"] == domain
                ).items()
            )
        )
        for domain in ("paired", "triple")
    }
    manifest = {
        "schema": "connectplay-novel-structural-forcing-manifest-v1",
        "scope": "all 61 paired and 174 triple old-seven-type survivors",
        "parent_manifest": str(parent_path.relative_to(ROOT)),
        "parent_manifest_sha256": parent_sha,
        "parent_audit": str(parent_audit_path.relative_to(ROOT)),
        "parent_audit_sha256": parent_audit_sha,
        "library_manifest": str(library_path.relative_to(ROOT)),
        "library_manifest_sha256": library_sha,
        "library_audit": str(library_audit_path.relative_to(ROOT)),
        "library_audit_sha256": library_audit_sha,
        "types_file": str(catalog_path.relative_to(ROOT)),
        "types_file_sha256": catalog_sha,
        "input_cases": len(completed),
        "domain_input_counts": {"paired": 61, "triple": 174},
        "domain_status_counts": domain_counts,
        "novel_clauses": sum(row["novel_clauses"] for row in completed),
        "cases": completed,
        "assembly": {
            "partial_directory": str(partial.relative_to(ROOT)),
            "partial_cases": len(partial_names),
            "resume_results": str(resume.relative_to(ROOT)),
            "resume_cases": len(remote_names),
            "resume_manifest_sha256": remote_manifest_sha,
            "resume_binding_sha256": binding_sha,
            "resume_deployment": str(resume_deployment_root.relative_to(ROOT)),
            "resume_deployment_sha256": deployment_sha,
            "resume_job_sha256": job_sha,
        },
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "boundary": "UNSAT is a strict exclusion. SAT is only a structural "
        "survivor and is distinct from an exact LocalGame UNKNOWN result.",
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "domain_status_counts": domain_counts,
                "novel_clauses": manifest["novel_clauses"],
                "partial_cases": len(partial_names),
                "resume_cases": len(remote_names),
                "manifest_sha256": manifest_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
