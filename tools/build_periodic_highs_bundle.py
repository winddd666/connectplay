"""Freeze new declared-policy columns and exact LP checks in an isolated bundle."""

import argparse
import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path

from connectplay.declared_policy_release import (
    check_release_binding,
    linked_release_sources,
    target_family,
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--remote-root", required=True)
    parser.add_argument("--release-list", type=Path, required=True)
    parser.add_argument("--ability-superset", type=Path, action="append", default=[])
    parser.add_argument("--logic", choices=("highs", "highs-min-weight"), default="highs")
    parser.add_argument("--geometries", type=int, nargs="+", default=list(range(48)))
    parser.add_argument("--column-generation", action="store_true")
    parser.add_argument("--max-seconds", type=int,
                        help="Whole guarded batch limit; defaults to 900 (1800 for columns)")
    args = parser.parse_args()
    batch_seconds = args.max_seconds if args.max_seconds is not None else (
        1800 if args.column_generation else 900)
    if not 1 <= batch_seconds <= 1800:
        parser.error("whole guarded batch limit must be between 1 and 1800 seconds")
    if args.column_generation and len(args.geometries) != 1:
        parser.error("column generation needs exactly one explicit geometry")
    project = Path(__file__).resolve().parents[1]
    remote = Path(args.remote_root)
    if not remote.is_relative_to("/home/amax/xzq") or remote == Path("/home/amax/xzq"):
        parser.error("new remote batch must be below the authorized xzq directory")
    base = project / "certificates/defense-periodic-highs-v1/deployment-v1"
    files = {}
    for path in (base / "source").rglob("*"):
        name = str(path.relative_to(base / "source"))
        if path.is_file() and (
            name.startswith("src/")
            or name.startswith("tools/")
            or name.startswith("tests/")
            or name.startswith("inputs/capacity/")
            or name == "guard.py"
        ):
            files[name] = path.read_bytes()
    for name in (
        "src/connectplay/periodic_capacity.py",
        "src/connectplay/periodic_capacity_highs.py",
        "src/connectplay/periodic_projection.py",
        "src/connectplay/declared_policy_release.py",
        "tools/check_capacity89_periodic_bound.py",
        "tools/run_periodic_bound_batch.py",
        "tools/run_periodic_highs_batch.py",
        "tools/build_periodic_highs_bundle.py",
        "tests/test_declared_policy_release.py",
    ):
        files[name] = (project / name).read_bytes()
    if args.column_generation:
        for name in (
            "src/connectplay/static_pairing_pricing.py",
            "tools/run_pairing_column_generation.py",
            "tests/test_pairing_column_generation.py",
            "tests/test_static_pairing_pricing.py",
        ):
            files[name] = (project / name).read_bytes()
        for kind in range(2):
            files[f"inputs/static-control-kind-{kind}.json"] = (
                project
                / "certificates/defense-static-pairing-pricing-v1/controls-v1"
                / f"kind-{kind}-result.json"
            ).read_bytes()
    release_paths = json.loads(args.release_list.read_text())
    if not isinstance(release_paths, list) or not release_paths:
        raise ValueError("explicit ordered nonempty release list required")
    releases, bindings = [], []
    for index, source in enumerate(release_paths):
        path = Path(source)
        raw = path.read_bytes()
        release = json.loads(raw)
        name = f"inputs/release-{index:03d}.json"
        files[name] = raw
        releases.append(name)
        linked_bytes = {}
        for attachment, record in linked_release_sources(release).items():
            linked_bytes[attachment] = Path(record["path"]).read_bytes()
            if sha(linked_bytes[attachment]) != record["sha256"]:
                raise ValueError("source attachment changed before freezing")
            files[name + ".attachments/" + attachment] = linked_bytes[attachment]
        bindings.append(
            {
                "source_path": str(path),
                "sha256": sha(raw),
                "basis": check_release_binding(release, linked_bytes),
            }
        )
    supersets, extra_count = [], 0
    for index, path in enumerate(args.ability_superset):
        raw = path.read_bytes()
        value = json.loads(gzip.decompress(raw) if path.name.endswith(".gz") else raw)
        if value["size"] != 24 or not value["policies"]:
            raise ValueError("expected explicit 24-label ability superset")
        for row in value["policies"]:
            target_family(row["targets"])
        name = f"inputs/ability-superset-{index:03d}.json" + (
            ".gz" if path.name.endswith(".gz") else ""
        )
        files[name] = raw
        supersets.append(name)
        extra_count += len(value["policies"])
    matrix = {
        "workers": 4,
        "geometries": args.geometries,
        "case_wall_seconds": 60,
        "solver_ms": 5000,
        "logic": args.logic,
        "releases": releases,
        "policy_count": 280 + len(releases) + extra_count,
        "verified_source_policy_count": 280 + len(releases),
        "unverified_literal_ability_count": extra_count,
        "ability_supersets": supersets,
    }
    config = {
        "root": str(remote),
        "name": remote.name,
        "max_seconds": batch_seconds,
        "cpu_count": 4,
        "virtual_memory_gib": 16,
        "environment": {
            "PYTHONPATH": f"{remote}:{remote}/src:/home/amax/xzq/connectplay-round10-20260905"
        },
        "command": [
            "/home/amax/xzq/time-series/.venv/bin/python",
            str(remote / "tools/run_periodic_highs_batch.py"),
        ],
    }
    if args.column_generation:
        matrix["column_generation"] = {
            "geometry_index": args.geometries[0],
            "max_rounds": 64,
            "wall_seconds": 1200,
            "solver_ms": 3000,
            "price_wall_seconds": 20,
        }
        config["command"][-1] = str(remote / "tools/run_pairing_column_generation.py")
    for name, value in (
        ("matrix.json", matrix),
        ("launch-config.json", config),
        ("release-bindings.json", bindings),
    ):
        files[name] = (json.dumps(value, indent=2) + "\n").encode()
    manifest = {
        "files": {
            name: {"sha256": sha(data), "bytes": len(data)} for name, data in sorted(files.items())
        },
        "scope": "Explicit declared abilities, exact transport provenance, "
        "floating LP proposals accepted only by exact Fraction replay",
    }
    files["source-manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    args.output.mkdir(parents=True)
    for name, data in files.items():
        path = args.output / "source" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    archive = args.output / "source.tar.gz"
    with tarfile.open(archive, "x:gz", compresslevel=1) as tar:
        for name, data in sorted(files.items()):
            item = tarfile.TarInfo(name)
            item.size, item.mode = len(data), 0o644
            tar.addfile(item, io.BytesIO(data))
    archive_sha = sha(archive.read_bytes())
    original = json.loads((base / "prepared.json").read_text())
    bootstrap = (
        (base / "bootstrap.py")
        .read_text()
        .replace(original["root"], str(remote))
        .replace(original["archive_sha256"], archive_sha)
    )
    bootstrap = bootstrap.replace("time.time()+900", f"time.time()+{batch_seconds}")
    with (args.output / "bootstrap.py").open("x") as stream:
        stream.write(bootstrap)
    result = {
        "root": str(remote),
        "archive_sha256": archive_sha,
        "archive_bytes": archive.stat().st_size,
        "files": len(files),
        "source_manifest_sha256": sha(files["source-manifest.json"]),
        "policy_count": matrix["policy_count"],
        "matrix": matrix,
        "config": config,
        "unverified_literal_ability_count": extra_count,
        "source_release_paths": release_paths,
        "explicit_release_bindings": bindings,
    }
    with (args.output / "prepared.json").open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(
        json.dumps(
            {
                key: result[key]
                for key in (
                    "root",
                    "archive_sha256",
                    "archive_bytes",
                    "files",
                    "policy_count",
                    "source_manifest_sha256",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
