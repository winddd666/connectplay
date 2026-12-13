"""Create a minimal immutable paired-tile deployment for amax77."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NATIVE = (
    ROOT
    / "certificates/defense-local-capacity96-v1/deployment-amax77/"
    "terminal-evidence/native/local_game_residual"
)
VENDOR = (
    ROOT
    / "certificates/defense-twelve-cell-frontier-v1/deployment-v4/source/vendor"
)
TOOLS = (
    "tools/screen_paired_tile_defenses.py",
    "tools/probe_paired_tile_defenses.py",
    "tools/run_paired_tile_case.py",
    "tools/verify_paired_tile_case.py",
    "tools/run_paired_tile_manifest_batch.py",
    "tools/run_paired_tile_retry_manifest.py",
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_file(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepared = args.prepared.resolve(strict=True)
    output = args.output.resolve()
    if output.exists() or not (prepared / "manifest.json").is_file():
        parser.error("prepared input must exist and output must be new")
    output.mkdir(parents=True)
    sources = [
        path
        for path in (ROOT / "src/connectplay").rglob("*.py")
        if "__pycache__" not in path.parts
    ]
    sources.extend(ROOT / name for name in TOOLS)
    for source in sources:
        copy_file(source, output / source.relative_to(ROOT))
    for source in sorted(prepared.rglob("*")):
        if source.is_file():
            copy_file(source, output / "prepared" / source.relative_to(prepared))
    copy_file(NATIVE, output / "native/local_game_residual")
    for source in sorted(VENDOR.rglob("*")):
        if (
            source.is_file()
            and "__pycache__" not in source.parts
            and source.suffix != ".pyc"
        ):
            copy_file(source, output / "vendor" / source.relative_to(VENDOR))
    files = sorted(path for path in output.rglob("*") if path.is_file())
    manifest = {str(path.relative_to(output)): digest(path) for path in files}
    manifest_path = output / "source-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    if any(digest(output / name) != expected for name, expected in manifest.items()):
        raise ValueError("frozen paired deployment differs immediately after creation")
    print(
        json.dumps(
            {
                "files": len(manifest),
                "bytes": sum(path.stat().st_size for path in files),
                "manifest_sha256": digest(manifest_path),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
