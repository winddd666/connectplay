"""Read-only verification of the additive network-interruption evidence archive."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "certificates/defense-goal-runtime-v1/network-interruption-handoff-v1/manifest.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def local_path(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError(f"invalid relative path: {name}")
    resolved = (ROOT / name).resolve(strict=True)
    if not resolved.is_relative_to(ROOT):
        raise ValueError(f"path escapes workspace: {name}")
    return resolved


def main():
    raw = MANIFEST.read_bytes()
    manifest = json.loads(raw)
    assert manifest["schema"] == "connectplay-network-interruption-handoff-archive-v1"
    expected = {entry["path"]: entry for entry in manifest["files"]}
    assert len(expected) == len(manifest["files"]) == manifest["file_count"]
    for entry in [*expected.values(), *manifest["parents"]]:
        data = local_path(entry["path"]).read_bytes()
        assert digest(data) == entry["sha256"], entry["path"]
        if "size_bytes" in entry:
            assert len(data) == entry["size_bytes"], entry["path"]
    archive = manifest["archive"]
    data = local_path(archive["path"]).read_bytes()
    assert len(data) == archive["size_bytes"]
    assert digest(data) == archive["sha256"]
    seen = set()
    with tarfile.open(local_path(archive["path"]), "r:gz") as tar:
        for member in tar:
            assert member.isfile() and member.name in expected and member.name not in seen
            entry = expected[member.name]
            assert member.size == entry["size_bytes"]
            stream = tar.extractfile(member)
            assert stream is not None
            assert digest(stream.read()) == entry["sha256"], member.name
            seen.add(member.name)
    assert seen == set(expected)
    print(json.dumps({"verified": True, "files": len(seen),
        "manifest_sha256": digest(raw), "archive_sha256": archive["sha256"],
        "remote_backup": manifest["remote_backup"], "g7_resolved": False}))


if __name__ == "__main__":
    main()
