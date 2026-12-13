"""Freeze the four-batch forcing-library cold audit for guarded amax77 use."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REMOTE_SOURCE = "/home/amax/xzq/connectplay-four-batch-library-audit-v1-20260906-r1"
REMOTE_RUN = "/home/amax/xzq/connectplay-four-batch-library-audit-v1-20260906-run-r1"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict:
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return json.loads(raw)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proofs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new deployment directory is required")

    proofs = args.proofs.resolve(strict=True)
    manifest = read_json(proofs / "manifest.json")
    if (
        manifest.get("schema") != "connectplay-four-batch-minimal-forcing-library-manifest-v1"
        or manifest.get("input_types") != 731
        or manifest.get("forcing_types") != 518
    ):
        raise ValueError("forcing-library identity differs")

    relatives: set[Path] = set()

    def add(relative: str | Path) -> Path:
        relative = Path(relative)
        absolute = (ROOT / relative).resolve(strict=True)
        if not absolute.is_relative_to(ROOT) or not absolute.is_file():
            raise ValueError(f"source path escaped project or is not a file: {relative}")
        relatives.add(absolute.relative_to(ROOT))
        return absolute

    for path in sorted((ROOT / "src/connectplay").glob("*.py")):
        add(path.relative_to(ROOT))
    add("tools/audit_four_batch_forcing_library.py")
    for path in sorted(proofs.rglob("*")):
        if path.is_file():
            add(path.relative_to(ROOT))

    add(manifest["deployment"])
    add(manifest["deployment_audit"])
    add(manifest["combined_results_audit"])
    add(manifest["source_batch_audit"])
    add("certificates/defense-four-batch-forcing-v1/exploration-v1/canonical-types.json.gz")
    for row in manifest["results"]:
        result_path = add(row["result"])
        result = read_json(result_path)
        add(result["task"]["representative"]["result"])
    catalog = read_json(proofs / manifest["types_file"])
    for bundle in catalog["existing_type_bundles"]:
        add(bundle["manifest"])
        add(bundle["audit"])
        add(bundle["catalog"])

    vendor = ROOT / ".venv/lib/python3.12/site-packages/z3"
    for path in sorted(vendor.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            relatives.add(Path("vendor") / path.relative_to(vendor.parent))

    file_hashes = {}
    for relative in sorted(relatives):
        source = (
            ROOT / ".venv/lib/python3.12/site-packages" / relative.relative_to("vendor")
            if relative.parts[0] == "vendor"
            else ROOT / relative
        )
        file_hashes[str(relative)] = digest(source)

    args.output.mkdir(parents=True)
    source_manifest_raw = (json.dumps(file_hashes, indent=2) + "\n").encode()
    source_manifest_sha = hashlib.sha256(source_manifest_raw).hexdigest()
    archive = args.output / "source.tar.gz"
    with (
        archive.open("xb") as raw_stream,
        gzip.GzipFile(
            filename="", mode="wb", compresslevel=9, mtime=0, fileobj=raw_stream
        ) as compressed_stream,
        tarfile.open(fileobj=compressed_stream, mode="w") as stream,
    ):
        for relative in sorted(relatives):
            source = (
                ROOT / ".venv/lib/python3.12/site-packages" / relative.relative_to("vendor")
                if relative.parts[0] == "vendor"
                else ROOT / relative
            )
            info = stream.gettarinfo(str(source), arcname=f"source/{relative}")
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            info.mtime = 0
            with source.open("rb") as handle:
                stream.addfile(info, handle)
        info = tarfile.TarInfo("source/source-manifest.json")
        info.size = len(source_manifest_raw)
        info.mode = 0o644
        info.mtime = info.uid = info.gid = 0
        stream.addfile(info, io.BytesIO(source_manifest_raw))

    deployment_record = {
        "schema": "connectplay-four-batch-library-audit-deployment-v1",
        "authorized_host": "amax77",
        "authorized_boot_id": "e54ff058-bbb3-49d4-baa4-a5be866519f4",
        "authorized_uid": 1000,
        "remote_source": REMOTE_SOURCE,
        "remote_run": REMOTE_RUN,
        "proof_manifest_sha256": digest(proofs / "manifest.json"),
        "types_file_sha256": manifest["types_file_sha256"],
        "forcing_types": manifest["forcing_types"],
        "workers": 4,
        "nice": 19,
        "allowed_logical_cpus": [2, 6, 7, 9],
        "physical_siblings_to_check": [34, 38, 39, 41],
        "maximum_sampled_busy_fraction": 0.20,
        "memory_floor_bytes": 256 * 1024**3,
        "disk_floor_bytes": 100 * 1024**3,
        "soft_stop_utc": "2026-09-06T13:59:00Z",
        "hard_stop_utc": "2026-09-06T14:00:00Z",
        "checkpoint_policy": "one immutable record after each verified type",
        "source_manifest_sha256": source_manifest_sha,
        "archive": archive.name,
        "archive_sha256": digest(archive),
        "archive_bytes": archive.stat().st_size,
        "runner": "source/tools/audit_four_batch_forcing_library.py",
        "no_delete_operations": True,
    }
    deployment_path = args.output / "deployment.json"
    deployment_path.write_text(json.dumps(deployment_record, indent=2) + "\n")
    print(
        json.dumps(
            {
                "files": len(file_hashes),
                "source_manifest_sha256": source_manifest_sha,
                "archive_sha256": deployment_record["archive_sha256"],
                "archive_bytes": deployment_record["archive_bytes"],
                "deployment_sha256": digest(deployment_path),
            }
        )
    )


if __name__ == "__main__":
    main()
