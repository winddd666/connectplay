"""Cold-audit the frozen 731-case four-batch forcing deployment."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.short_forcing import find_forcing_tree, verify_forcing_tree

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DEPLOYMENT = ROOT / (
    "certificates/defense-four-batch-forcing-v1/deployment-v2"
)
DEFAULT_REPRODUCTION = ROOT / (
    "certificates/defense-four-batch-forcing-v1/deployment-v2-reproduction"
)
DEFAULT_SMOKE = ROOT / (
    "certificates/defense-four-batch-forcing-v1/local-smoke-v1/"
    "forcing-0001-t4.json.gz"
)
DEFAULT_FROZEN_SMOKE = ROOT / (
    "certificates/defense-four-batch-forcing-v1/cold-validation-v2/result/"
    "forcing-0001-t4.json.gz"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--deployment", type=Path, default=DEFAULT_DEPLOYMENT)
    parser.add_argument("--reproduction", type=Path, default=DEFAULT_REPRODUCTION)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error("output must be a new file below an existing directory")
    deployment_root = args.deployment.resolve(strict=True)
    reproduction_root = args.reproduction.resolve(strict=True)
    deployment_path = deployment_root / "deployment.json"
    reproduction_path = reproduction_root / "deployment.json"
    deployment, deployment_sha = read_record(deployment_path)
    reproduction, reproduction_sha = read_record(reproduction_path)
    if (
        deployment.get("schema")
        != "connectplay-four-batch-forcing-deployment-v1"
        or deployment != reproduction
        or deployment_sha != reproduction_sha
        or deployment.get("authorized_host") != "amax77"
        or deployment.get("remote_source_must_be_below") != "/home/amax/xzq"
        or deployment.get("remote_run_must_be_below") != "/home/amax/xzq"
        or deployment.get("cases") != 731
        or deployment.get("workers") != 8
        or deployment.get("lanes") != 8
        or deployment.get("nice") != 19
        or deployment.get("cpus_per_child") != 1
        or deployment.get("address_limit_bytes_per_child") != 1024**3
        or deployment.get("memory_floor_bytes") != 256 * 1024**3
        or deployment.get("disk_floor_bytes") != 100 * 1024**3
        or deployment.get("no_delete_operations") is not True
    ):
        raise ValueError("forcing deployment policy or reproduction differs")
    archive_path = deployment_root / deployment["archive"]
    reproduction_archive = reproduction_root / reproduction["archive"]
    archive_sha = digest(archive_path)
    if (
        archive_sha != deployment["archive_sha256"]
        or digest(reproduction_archive) != archive_sha
    ):
        raise ValueError("forcing deployment archive is not reproducible")
    source = deployment_root / "source"
    source_manifest_path = source / "source-manifest.json"
    if digest(source_manifest_path) != deployment["source_manifest_sha256"]:
        raise ValueError("forcing source manifest digest differs")
    source_manifest = json.loads(source_manifest_path.read_text())
    for relative, expected in source_manifest.items():
        path = source / relative
        if not path.is_file() or digest(path) != expected:
            raise ValueError(f"frozen source differs: {relative}")
    prepared_path = source / "prepared/manifest.json"
    prepared, prepared_sha = read_record(prepared_path)
    cases = prepared["cases"]
    if (
        prepared_sha != deployment["prepared_manifest_sha256"]
        or prepared.get("schema")
        != "connectplay-four-batch-forcing-task-manifest-v1"
        or prepared.get("batch_audit_sha256")
        != deployment["batch_audit_sha256"]
        or prepared.get("exploration_sha256")
        != deployment["exploration_sha256"]
        or len(cases) != 731
        or [row["sequence"] for row in cases] != list(range(1, 732))
        or Counter(row["target_count"] for row in cases)
        != {4: 1, 5: 16, 6: 98, 7: 241, 8: 375}
    ):
        raise ValueError("forcing prepared manifest identity differs")
    for row in cases:
        if digest(source / "prepared" / row["task"]) != row["task_sha256"]:
            raise ValueError(f"forcing task digest differs: {row['name']}")
    smoke, smoke_sha = read_record(DEFAULT_SMOKE)
    frozen_smoke, frozen_smoke_sha = read_record(DEFAULT_FROZEN_SMOKE)
    if (
        smoke != frozen_smoke
        or smoke_sha != frozen_smoke_sha
        or smoke.get("schema") != "connectplay-four-batch-forcing-result-v1"
        or smoke.get("status") != "proved"
        or smoke.get("task_sha256") != cases[0]["task_sha256"]
        or smoke.get("target_count") != 3
    ):
        raise ValueError("local and frozen forcing smoke results differ")
    targets = tuple(smoke["abstract_targets"])
    nodes = [
        verify_forcing_tree(size, targets, smoke["maker_moves"], smoke["forcing_tree"])
        for size in (24, 36, 48)
    ]
    if len(set(nodes)) != 1 or nodes[0] != smoke["forcing_tree_nodes"]:
        raise ValueError("forcing smoke tree replay differs")
    if any(
        any(
            find_forcing_tree(
                24,
                tuple(item for item in targets if item != target),
                depth,
            )
            is not None
            for depth in range(1, 9)
        )
        for target in targets
    ):
        raise ValueError("forcing smoke result is not inclusion-minimal")
    audit = {
        "schema": "connectplay-four-batch-forcing-deployment-audit-v1",
        "verified": True,
        "deployment": str(deployment_path.relative_to(ROOT)),
        "deployment_sha256": deployment_sha,
        "reproduction": str(reproduction_path.relative_to(ROOT)),
        "reproduction_sha256": reproduction_sha,
        "source_manifest_sha256": deployment["source_manifest_sha256"],
        "archive_sha256": archive_sha,
        "archive_bytes": archive_path.stat().st_size,
        "prepared_manifest_sha256": prepared_sha,
        "cases": len(cases),
        "input_type_counts": prepared["input_type_counts"],
        "smoke_result_sha256": smoke_sha,
        "smoke_final_target_count": smoke["target_count"],
        "smoke_maker_moves": smoke["maker_moves"],
        "smoke_tree_nodes": smoke["forcing_tree_nodes"],
        "current_auditor_sha256": hashlib.sha256(
            Path(__file__).read_bytes()
        ).hexdigest(),
        "boundary": "This audit validates task enumeration, frozen-source "
        "reproduction, resource policy, and one cold worker result. Every remote "
        "result still requires an independent full-batch audit.",
    }
    audit_sha = write_record(args.output, audit)
    print(
        json.dumps(
            {
                "verified": True,
                "cases": len(cases),
                "archive_sha256": archive_sha,
                "audit_sha256": audit_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
