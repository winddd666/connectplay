"""Read-only, bounded ECP11 result preservation from two exact amax77 roots."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from connectplay.immutable_records import read_record

PROJECT_ROOT = Path("/home/xzq/projects/connectplay")
REMOTE_HOST = "amax77"
REMOTE_ROOTS = (
    PurePosixPath("/home/amax/xzq/connectplay-ecp11-pairing128-r2"),
    PurePosixPath("/home/amax/xzq/connectplay-ecp11-pairing128-run-r2"),
)
OUTPUT_BASE = PROJECT_ROOT / (
    "certificates/defense-strip-edge-coupled-v1/amax77-readonly-watcher-v3"
)
LATEST_DEADLINE = datetime.fromisoformat("2026-09-06T22:15:00+00:00")
MAX_STRUCTURED_BYTES = 256 * 1024**2
MAX_TEXT_TAIL_BYTES = 2 * 1024**2
TRANSFER_BUDGET_BYTES = 384 * 1024**2
MAX_ITEMS = 64

REMOTE_PROGRAM = r'''
import base64
import hashlib
import json
import os
import re
import stat
import sys
from datetime import datetime, timezone

config = json.loads(base64.b64decode(sys.argv[1]))
previous = json.load(sys.stdin)
roots = config["roots"]
deployment_names = {"config.json", "manifest.json"}
run_names = {
    "controller-heartbeats.jsonl", "events.jsonl", "guardian-events.jsonl",
    "guardian-final.json", "guardian-ready.json", "guardian-stop-latch.json",
    "preflight.json", "summary.json",
}
lane_pattern = re.compile(
    r"lane-(?:[0-9]{2}\.registration\.json|"
    r"[0-9]{2}-seed-[0-9]{20}\.(?:lifecycle\.json|native\.json|stderr))\Z"
)
items = []
skipped = {"missing_roots": [], "symlink": 0, "oversize": 0,
           "item_limit": 0, "transfer_budget": 0, "read_race": 0}
for root_index, root in enumerate(roots):
    try:
        entries = list(os.scandir(root))
    except FileNotFoundError:
        skipped["missing_roots"].append(root)
        continue
    for entry in entries:
        name = entry.name
        admitted = name in deployment_names if root_index == 0 else (
            name in run_names or lane_pattern.fullmatch(name) is not None
        )
        if not admitted:
            continue
        try:
            if entry.is_symlink() or not entry.is_file(follow_symlinks=False):
                skipped["symlink"] += 1
                continue
            metadata = entry.stat(follow_symlinks=False)
        except OSError:
            skipped["read_race"] += 1
            continue
        text_tail = name.endswith((".jsonl", ".stderr"))
        if text_tail:
            length = min(metadata.st_size, config["max_text_tail_bytes"])
            offset = metadata.st_size - length
            mode = "full" if offset == 0 else "tail"
        elif metadata.st_size <= config["max_structured_bytes"]:
            length = metadata.st_size
            offset = 0
            mode = "full"
        else:
            skipped["oversize"] += 1
            continue
        items.append({"root_index": root_index, "name": name,
                      "size": metadata.st_size, "mtime_ns": metadata.st_mtime_ns,
                      "device": metadata.st_dev, "inode": metadata.st_ino,
                      "offset": offset,
                      "transfer_size": length, "mode": mode})
items.sort(key=lambda row: (row["root_index"], row["name"]))
if len(items) > config["max_items"]:
    skipped["item_limit"] = len(items) - config["max_items"]
    items = items[:config["max_items"]]
changed = []
budget = config["transfer_budget_bytes"]
for row in items:
    key = f'{row["root_index"]}:{row["name"]}'
    signature = [row[field] for field in (
        "device", "inode", "size", "mtime_ns", "mode", "offset"
    )]
    if previous.get(key) == signature:
        continue
    if row["transfer_size"] > budget:
        skipped["transfer_budget"] += 1
        continue
    budget -= row["transfer_size"]
    changed.append(row)
print(json.dumps({"kind": "inventory", "observed_at":
    datetime.now(timezone.utc).isoformat(), "roots": roots, "items": items,
    "skipped": skipped}, sort_keys=True), flush=True)
for row in changed:
    path = os.path.join(roots[row["root_index"]], row["name"])
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(descriptor, "rb") as handle:
            before = os.fstat(handle.fileno())
            if (before.st_dev, before.st_ino) != (row["device"], row["inode"]):
                raise OSError("file identity changed before read")
            if not stat.S_ISREG(before.st_mode):
                raise OSError("not a regular file")
            handle.seek(row["offset"])
            data = handle.read(row["transfer_size"])
            after = os.fstat(handle.fileno())
            if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns
            ):
                raise OSError("file changed during read")
        if len(data) != row["transfer_size"]:
            raise OSError("short read")
        print(json.dumps({"kind": "file", **row,
            "sha256": hashlib.sha256(data).hexdigest(),
            "data": base64.b64encode(data).decode("ascii")}, sort_keys=True), flush=True)
    except OSError as error:
        print(json.dumps({"kind": "read_error", "root_index": row["root_index"],
            "name": row["name"], "error": str(error)}, sort_keys=True), flush=True)
'''


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: object) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def write_exclusive(path: Path, data: bytes) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    return digest(data)


def remote_config() -> dict:
    return {
        "roots": [str(path) for path in REMOTE_ROOTS],
        "max_structured_bytes": MAX_STRUCTURED_BYTES,
        "max_text_tail_bytes": MAX_TEXT_TAIL_BYTES,
        "transfer_budget_bytes": TRANSFER_BUDGET_BYTES,
        "max_items": MAX_ITEMS,
    }


def poll(previous: dict[str, list]) -> tuple[dict, list[dict], list[dict]]:
    program = base64.b64encode(REMOTE_PROGRAM.encode()).decode()
    config = base64.b64encode(canonical(remote_config())).decode()
    command = (
        "python3 -c \"import base64;exec(base64.b64decode('"
        + program
        + "'))\" '"
        + config
        + "'"
    )
    completed = subprocess.run(
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=10",
            REMOTE_HOST,
            command,
        ],
        input=json.dumps(previous, sort_keys=True).encode(),
        capture_output=True,
        timeout=90,
        check=False,
    )
    if completed.returncode:
        raise RuntimeError(
            f"read-only SSH failed {completed.returncode}: "
            + completed.stderr.decode(errors="replace")[-1000:]
        )
    if len(completed.stdout) > 520 * 1024**2:
        raise RuntimeError("bounded remote response exceeded 520 MiB")
    inventory = None
    frames = []
    errors = []
    for raw in completed.stdout.splitlines():
        row = json.loads(raw)
        if row.get("kind") == "inventory" and inventory is None:
            inventory = row
        elif row.get("kind") == "file":
            frames.append(row)
        elif row.get("kind") == "read_error":
            errors.append(row)
        else:
            raise ValueError("unexpected ECP watcher protocol row")
    if inventory is None or inventory.get("roots") != remote_config()["roots"]:
        raise ValueError("ECP watcher inventory identity differs")
    return inventory, frames, errors


def preserve_blob(output: Path, expected: str, data: bytes) -> str:
    if digest(data) != expected or re.fullmatch(r"[0-9a-f]{64}", expected) is None:
        raise ValueError("ECP watcher blob hash differs")
    path = output / "objects" / expected[:2] / expected
    if path.exists():
        if digest(path.read_bytes()) != expected:
            raise ValueError("existing ECP watcher object differs")
    else:
        write_exclusive(path, data)
    return str(path.relative_to(output))


def one_snapshot(output: Path, counter: int, state: dict[str, dict]) -> dict:
    previous = {
        key: [
            row[field]
            for field in ("device", "inode", "size", "mtime_ns", "mode", "offset")
        ]
        for key, row in state.items()
    }
    inventory, frames, errors = poll(previous)
    selected = {(row["root_index"], row["name"]): row for row in frames}
    current = {}
    for item in inventory["items"]:
        key = f'{item["root_index"]}:{item["name"]}'
        old = state.get(key)
        signature = tuple(
            item[field]
            for field in ("device", "inode", "size", "mtime_ns", "mode", "offset")
        )
        if old and signature == tuple(
            old[field]
            for field in ("device", "inode", "size", "mtime_ns", "mode", "offset")
        ):
            current[key] = old
            continue
        frame = selected.get((item["root_index"], item["name"]))
        if frame is None:
            current[key] = {**item, "pending": True}
            continue
        data = base64.b64decode(frame.pop("data"), validate=True)
        current[key] = {
            **item,
            "sha256": frame["sha256"],
            "object": preserve_blob(output, frame["sha256"], data),
            "pending": False,
        }
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S.%fZ")
    record = {
        "schema": "connectplay-ecp11-amax77-readonly-snapshot-v3",
        "counter": counter,
        "inventory": inventory,
        "files": current,
        "read_errors": errors,
    }
    path = output / "snapshots" / f"snapshot-{counter:04d}-{stamp}.json"
    write_exclusive(path, canonical(record))
    return current


def seal(output: Path, watcher_sha: str, reason: str) -> str:
    files = {}
    for path in sorted(output.rglob("*")):
        if path.is_file() and path.name != "manifest.json":
            files[str(path.relative_to(output))] = digest(path.read_bytes())
    record = {
        "schema": "connectplay-ecp11-amax77-readonly-final-manifest-v3",
        "sealed_at": datetime.now(UTC).isoformat(),
        "reason": reason,
        "watcher_sha256": watcher_sha,
        "remote_host": REMOTE_HOST,
        "remote_roots": [str(path) for path in REMOTE_ROOTS],
        "files": files,
    }
    return write_exclusive(output / "manifest.json", canonical(record))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--deadline", type=datetime.fromisoformat, required=True)
    parser.add_argument("--interval-seconds", type=int, default=60)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--acceptance", type=Path, required=True)
    parser.add_argument("--acceptance-sha256", required=True)
    args = parser.parse_args()
    deadline = args.deadline.astimezone(UTC)
    if (
        args.output.resolve().parent != OUTPUT_BASE
        or args.output.exists()
        or not 10 <= args.interval_seconds <= 300
        or deadline > LATEST_DEADLINE
        or (not args.once and deadline <= datetime.now(UTC))
    ):
        parser.error("ECP watcher output, interval, or deadline guard failed")
    acceptance, _ = read_record(args.acceptance, args.acceptance_sha256)
    watcher_sha = digest(Path(__file__).read_bytes())
    if (
        acceptance.get("accepted") is not True
        or acceptance.get("watcher_sha256") != watcher_sha
        or acceptance.get("remote_roots") != [str(path) for path in REMOTE_ROOTS]
    ):
        raise ValueError("ECP watcher acceptance identity differs")
    args.output.mkdir(parents=True)
    state = {}
    counter = 0
    reason = "once"
    try:
        while True:
            if counter and datetime.now(UTC) >= deadline:
                reason = "deadline"
                break
            counter += 1
            state = one_snapshot(args.output, counter, state)
            if args.once:
                break
            remaining = deadline.timestamp() - time.time()
            if remaining <= 0:
                reason = "deadline"
                break
            time.sleep(min(args.interval_seconds, remaining))
    except Exception as error:
        reason = f"error:{type(error).__name__}:{error}"
        raise
    finally:
        seal(args.output, watcher_sha, reason)


if __name__ == "__main__":
    main()

