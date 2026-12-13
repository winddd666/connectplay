"""Read completed CUDA research artifacts over SSH without writing on the server."""

import argparse
import hashlib
import json
import shlex
import subprocess
import tarfile
from pathlib import Path

REMOTE_READER = r'''
import hashlib, io, json, pathlib, sys, tarfile, time
root = pathlib.Path(sys.argv[1]).resolve(strict=True)
assert root.is_relative_to('/home/amax/xzq')
exit_record = json.loads((root / 'exit.json').read_text())
session = exit_record['session']
members = []
for p in pathlib.Path('/proc').iterdir():
    if not p.name.isdigit():
        continue
    try:
        stat = (p / 'stat').read_text().rsplit(')', 1)[1].split()
        if int(stat[3]) == session and stat[0] != 'Z':
            members.append({'pid': int(p.name), 'state': stat[0]})
    except (OSError, ValueError):
        pass
assert not members, members
files = {}
for p in root.iterdir():
    if (p.is_file() and p.name != 'source.tar.gz'
            and p.suffix in ('.json', '.jsonl', '.log', '.stdout', '.stderr', '.gz')):
        files[str(p.relative_to(root))] = p.read_bytes()
    elif p.is_dir() and (p.name.startswith(('results', 'partition-control'))
                        or p.name in ('logs', 'cuda-control', 'replays', 'original-lifecycle')):
        for f in p.rglob('*'):
            if f.is_file():
                files[str(f.relative_to(root))] = f.read_bytes()
for name in ('inputs/case-matrix.json', 'inputs/continuation-plan.json'):
    if (root / name).exists():
        files[name] = (root / name).read_bytes()
manifest = {'root': str(root), 'utc_epoch': time.time(), 'exit': exit_record,
            'active_session_members': members,
            'files': {k: {'bytes': len(v), 'sha256': hashlib.sha256(v).hexdigest()}
                      for k, v in sorted(files.items())}}
files['_download-manifest.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
with tarfile.open(fileobj=sys.stdout.buffer, mode='w|gz') as archive:
    for name, data in sorted(files.items()):
        info = tarfile.TarInfo(name)
        info.size, info.mode, info.mtime = len(data), 0o644, 0
        archive.addfile(info, io.BytesIO(data))
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remote", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    archive_path = args.output / "final-artifacts.tar.gz"
    python = "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
    command = "cd /home/amax/xzq && " + shlex.join([
        python, "-c", REMOTE_READER, args.remote])
    with archive_path.open("xb") as stream:
        subprocess.run(["ssh", "amax77", command], stdout=stream, check=True)
    destination = args.output / "downloaded"
    destination.mkdir(exist_ok=True)
    with tarfile.open(archive_path) as archive:
        for member in archive.getmembers():
            if not member.isfile() or not (destination / member.name).resolve().is_relative_to(
                    destination.resolve()):
                raise ValueError("unexpected archive entry")
            path = destination / member.name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(archive.extractfile(member).read())
    manifest = json.loads((destination / "_download-manifest.json").read_text())
    for name, entry in manifest["files"].items():
        if hashlib.sha256((destination / name).read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"download changed: {name}")
    print(json.dumps({"archive": str(archive_path), "files_checked": len(manifest["files"]),
                      "sha256": hashlib.sha256(archive_path.read_bytes()).hexdigest(),
                      "active_session_members": manifest["active_session_members"]}))


if __name__ == "__main__":
    main()
