"""Freeze the accepted static swap proposer and bounded eight-case guard."""

import argparse
import io
import json
import tarfile
from pathlib import Path

from connectplay.swap_transport import sha


def encode(row):
    return (json.dumps(row, indent=2) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("control", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--remote-root", required=True)
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[1]
    remote = Path(args.remote_root)
    if not remote.is_relative_to("/home/amax/xzq"):
        raise ValueError("remote root must be a fresh xzq child")
    args.output.mkdir(parents=True)
    matrix_raw = (args.prepared / "matrix.json").read_bytes()
    matrix = json.loads(matrix_raw)
    if len(matrix["cases"]) != 8 or matrix["workers"] != 4:
        raise ValueError("expected eight frozen cases and four bounded workers")
    files = {"matrix.json": matrix_raw}
    for name, record in matrix["input_files"].items():
        raw = (args.prepared / name).read_bytes()
        if sha(raw) != record["sha256"]:
            raise ValueError("frozen input changed")
        files[name] = raw
    modules = (
        "__init__.py",
        "game.py",
        "block_search.py",
        "block_grouped.py",
        "block_residual.py",
        "block_proof_cache.py",
        "label_transport.py",
        "policy_capacity.py",
        "declared_policy_release.py",
        "swap_transport.py",
    )
    names = ["src/connectplay/" + name for name in modules]
    names += [
        "tools/" + name
        for name in (
            "run_guarded_research.py",
            "run_arbitrary_label_pricing.py",
            "prepare_arbitrary_label_pricing.py",
            "build_arbitrary_label_bundle.py",
            "price_label_swaps.cpp",
        )
    ]
    names.append("tests/test_arbitrary_label_pricing.py")
    for name in names:
        files[name] = (project / name).read_bytes()
    if (
        files["tools/price_label_swaps.cpp"]
        != (args.control / "price_label_swaps.cpp").read_bytes()
    ):
        raise ValueError("native source differs from the exercised static binary")
    files["native"] = (args.control / "price-label-swaps").read_bytes()
    for name in (
        "junit-static.xml",
        "junit-ubsan.xml",
        "raw-champion-control.json",
        "acceptance.json",
    ):
        files["acceptance/" + name] = (args.control / name).read_bytes()
    files["guard.py"] = (
        project / "certificates/defense-guard-v1/source/guard_research_jobs.py"
    ).read_bytes()
    python = "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
    files["launch-config.json"] = encode(
        {
            "root": str(remote),
            "name": remote.name,
            "max_seconds": 600,
            "cpu_count": 4,
            "virtual_memory_gib": 16,
            "environment": {
                "PYTHONPATH": f"{remote}:{remote}/src:/home/amax/xzq/connectplay-round10-20260905"
            },
            "command": [python, str(remote / "tools/run_arbitrary_label_pricing.py")],
        }
    )
    manifest = {
        "files": {
            name: {"sha256": sha(raw), "bytes": len(raw)} for name, raw in sorted(files.items())
        },
        "scope": "Each proposed full label bijection inherits one fully verified source; "
        "every saved native proposal is independently checked using true physical lines",
    }
    files["source-manifest.json"] = encode(manifest)
    for name, raw in files.items():
        path = args.output / "source" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
        if name == "native":
            path.chmod(0o755)
    archive = args.output / "source.tar.gz"
    with tarfile.open(archive, "x:gz", compresslevel=1) as tar:
        for name, raw in sorted(files.items()):
            item = tarfile.TarInfo(name)
            item.size, item.mode = len(raw), 0o755 if name == "native" else 0o644
            tar.addfile(item, io.BytesIO(raw))
    previous = project / "certificates/defense-static-pairing-lp-v1/deployment-v2"
    old = json.loads((previous / "prepared.json").read_bytes())
    archive_sha = sha(archive.read_bytes())
    bootstrap = (
        (previous / "bootstrap.py")
        .read_text()
        .replace(old["root"], str(remote))
        .replace(old["archive_sha256"], archive_sha)
        .replace("time.time()+900", "time.time()+600")
    )
    # The shared bootstrap deliberately extracts regular bytes with xb; mark
    # this one frozen, hash-verified ELF executable before entering the guard.
    bootstrap = bootstrap.replace(
        "for n in ['tmp'", "(root/'native').chmod(0o755)\nfor n in ['tmp'"
    )
    with (args.output / "bootstrap.py").open("x") as stream:
        stream.write(bootstrap)
    prepared = {
        "root": str(remote),
        "archive_sha256": archive_sha,
        "archive_bytes": archive.stat().st_size,
        "files": len(files),
        "source_manifest_sha256": sha(files["source-manifest.json"]),
        "native_sha256": sha(files["native"]),
        "native_source_sha256": sha(files["tools/price_label_swaps.cpp"]),
    }
    with (args.output / "prepared.json").open("x") as stream:
        json.dump(prepared, stream, indent=2)
        stream.write("\n")
    print(json.dumps(prepared))


if __name__ == "__main__":
    main()
