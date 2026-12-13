"""Periodically preserve small read-only metadata from authorized amax77 runs."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import signal
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

PROJECT_ROOT = Path("/home/xzq/projects/connectplay")
ALLOWED_OUTPUT_BASE = PROJECT_ROOT / "certificates/defense-goal-runtime-v1"
REMOTE_HOST = "amax77"
REMOTE_BASE = PurePosixPath("/home/amax/xzq")
LATEST_DEADLINE = datetime.fromisoformat("2026-09-06T22:20:00+00:00")

# These names were taken from a read-only process/cwd inventory on amax77.  New
# four-batch generations are admitted only under the two controller-owned name
# prefixes.  No caller can extend this list from the command line.
ALLOWED_DIRECTORY_NAMES = frozenset(
    {
        "connectplay-four-batch-incremental-autocontroller-v3-20260906-r9",
        "connectplay-four-batch-incremental-autocontroller-v3-20260906-r10",
        "connectplay-novel-full-audit-controller-v1-20260906-state-r1",
        "connectplay-novel-full-audit-resume-v3-20260906-run-r7",
        "connectplay-paired-large-forcing-survivors-v1-20260906-controller-r4",
        "connectplay-paired-large-forcing-survivors-v1-20260906-run-r3",
        "connectplay-strip-corner-pairing-v1-20260906-r5",
        "connectplay-strip-corner-pairing-v1-20260906-r6",
        "connectplay-strip-corner-pairing-v1-20260906-r7",
        "connectplay-strip-corner-pairing-v1-20260906-run-r5",
        "connectplay-strip-corner-pairing-v1-20260906-run-r6",
        "connectplay-strip-corner-pairing-v1-20260906-run-r7",
        *{
            f"connectplay-strip-diagonal-compact-v1-20260906-r{index}"
            for index in range(25, 31)
        },
        *{
            f"connectplay-strip-diagonal-compact-v1-20260906-run-r{index}"
            for index in range(25, 31)
        },
        *{
            f"connectplay-strip-diagonal-compact-handoff-r{index}-v1"
            for index in range(25, 31)
        },
    }
)
ALLOWED_DIRECTORY_PREFIXES = (
    "connectplay-four-batch-incremental-autoresume-v1-r9-",
    "connectplay-four-batch-incremental-autoresume-v1-r10-",
)
ALLOWED_TOP_FILE_NAMES = frozenset(
    {
        "connectplay-four-batch-incremental-autocontroller-v3-20260906-r9.log",
        "connectplay-four-batch-incremental-autocontroller-v3-20260906-r10.log",
        "connectplay-novel-full-audit-controller-v1-20260906-supervisor.log",
        "connectplay-novel-full-audit-resume-v3-20260906-r7-supervisor.log",
        "connectplay-strip-diagonal-compact-final-horizon-handoff-deployment-v1.json",
        "connectplay-strip-diagonal-compact-final-horizon-r25-r30-plan-v1.json",
        *{
            f"connectplay-strip-diagonal-compact-handoff-r{index}-supervisor.stdout"
            for index in range(25, 31)
        },
        *{
            f"connectplay-strip-diagonal-compact-handoff-r{index}-supervisor.stderr"
            for index in range(25, 31)
        },
        *{
            f"connectplay-strip-corner-pairing-v1-20260906-r{index}-launcher.pid"
            for index in range(5, 8)
        },
        *{
            f"connectplay-strip-corner-pairing-v1-20260906-r{index}-launcher.stdout"
            for index in range(5, 8)
        },
        *{
            f"connectplay-strip-corner-pairing-v1-20260906-r{index}-launcher.stderr"
            for index in range(5, 8)
        },
    }
)

REMOTE_PROGRAM = r'''
import base64
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

config = json.loads(base64.b64decode(sys.argv[1]))
previous = json.load(sys.stdin)
base = config["base"]
exact_dirs = set(config["exact_dirs"])
prefix_dirs = tuple(config["prefix_dirs"])
top_files = set(config["top_files"])
excluded_dirs = {
    ".git", ".venv", "__pycache__", "artifacts", "certificates", "native",
    "native-output", "native_output", "proofs", "results", "source", "tools", "vendor",
}
exact_names = {
    "acceptance.json", "audit.json", "completion.json", "controller.json",
    "deployment.json", "events.jsonl", "final-manifest.json", "manifest.json",
    "progress.json", "result.json", "result.json.gz", "rolling-checkpoint.json",
    "run.json", "state.json", "status.json", "summary.json", "verification.json",
}
tokens = (
    "acceptance", "audit", "completion", "deployment", "event", "final",
    "manifest", "progress", "result", "state", "status", "summary",
)
text_suffixes = (".log", ".stdout", ".stderr", ".pid")
structured_suffixes = (".json", ".json.gz", ".jsonl")
max_structured = config["max_structured_bytes"]
max_text_tail = config["max_text_tail_bytes"]
max_items = config["max_items"]
transfer_budget = config["transfer_budget_bytes"]

def admitted_dir(name):
    return name in exact_dirs or any(name.startswith(prefix) for prefix in prefix_dirs)

def admitted_name(name):
    lower = name.lower()
    if lower in exact_names or lower.endswith(text_suffixes):
        return True
    return lower.endswith(structured_suffixes) and any(token in lower for token in tokens)

def priority(name):
    lower = name.lower()
    terminal = (
        "acceptance.json", "summary.json", "audit.json", "result.json",
        "result.json.gz",
    )
    if lower in exact_names or lower.endswith(terminal):
        return 0
    if lower.endswith(("events.jsonl", ".log", ".stdout", ".stderr")):
        return 1
    return 2

roots = []
candidates = []
skipped = {
    "symlink": 0,
    "oversize_structured": 0,
    "item_limit": 0,
    "transfer_budget": 0,
    "read_race": 0,
}
for entry in os.scandir(base):
    if entry.is_symlink():
        continue
    if entry.is_dir(follow_symlinks=False) and admitted_dir(entry.name):
        roots.append(entry.name)
        for current, dirs, files in os.walk(entry.path, followlinks=False):
            dirs[:] = [
                d for d in dirs
                if d not in excluded_dirs
                and not os.path.islink(os.path.join(current, d))
            ]
            for name in files:
                if not admitted_name(name):
                    continue
                path = os.path.join(current, name)
                try:
                    if os.path.islink(path) or not os.path.isfile(path):
                        skipped["symlink"] += 1
                        continue
                    stat = os.stat(path, follow_symlinks=False)
                except OSError:
                    skipped["read_race"] += 1
                    continue
                rel = os.path.relpath(path, base)
                lower = name.lower()
                is_text = lower.endswith(text_suffixes) or lower.endswith(".jsonl")
                if is_text:
                    length = min(stat.st_size, max_text_tail)
                    offset = stat.st_size - length
                    mode = "full" if offset == 0 else "tail"
                elif stat.st_size <= max_structured:
                    length = stat.st_size
                    offset = 0
                    mode = "full"
                else:
                    skipped["oversize_structured"] += 1
                    continue
                candidates.append({
                    "path": rel,
                    "root": entry.name,
                    "size": stat.st_size,
                    "mtime_ns": stat.st_mtime_ns,
                    "mode": mode,
                    "offset": offset,
                    "transfer_size": length,
                    "priority": priority(name),
                })
    elif entry.is_file(follow_symlinks=False) and entry.name in top_files:
        stat = entry.stat(follow_symlinks=False)
        is_text = entry.name.lower().endswith(text_suffixes)
        if is_text:
            length = min(stat.st_size, max_text_tail)
            offset = stat.st_size - length
            mode = "full" if offset == 0 else "tail"
        elif stat.st_size <= max_structured:
            length = stat.st_size
            offset = 0
            mode = "full"
        else:
            skipped["oversize_structured"] += 1
            continue
        candidates.append({
            "path": entry.name,
            "root": ".",
            "size": stat.st_size,
            "mtime_ns": stat.st_mtime_ns,
            "mode": mode,
            "offset": offset,
            "transfer_size": length,
            "priority": priority(entry.name),
        })

candidates.sort(key=lambda row: (row["priority"], -row["mtime_ns"], row["path"]))
if len(candidates) > max_items:
    skipped["item_limit"] = len(candidates) - max_items
    candidates = candidates[:max_items]

changed = []
budget = transfer_budget
for row in candidates:
    signature = [row["size"], row["mtime_ns"], row["mode"], row["offset"]]
    if previous.get(row["path"]) == signature:
        continue
    if row["transfer_size"] > budget:
        skipped["transfer_budget"] += 1
        continue
    budget -= row["transfer_size"]
    changed.append(row)

print(json.dumps({
    "kind": "inventory",
    "observed_at": datetime.now(timezone.utc).isoformat(),
    "base": base,
    "roots": sorted(roots),
    "items": candidates,
    "changed_selected": len(changed),
    "skipped": skipped,
}, sort_keys=True), flush=True)

for row in changed:
    path = os.path.join(base, row["path"])
    try:
        before = os.stat(path, follow_symlinks=False)
        if os.path.islink(path) or not os.path.isfile(path):
            raise OSError("not a regular non-symlink file")
        with open(path, "rb") as handle:
            handle.seek(row["offset"])
            data = handle.read(row["transfer_size"])
        after = os.stat(path, follow_symlinks=False)
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise OSError("file changed during read")
        if len(data) != row["transfer_size"]:
            raise OSError("short read")
        print(json.dumps({
            "kind": "file",
            "path": row["path"],
            "size": row["size"],
            "mtime_ns": row["mtime_ns"],
            "mode": row["mode"],
            "offset": row["offset"],
            "sha256": hashlib.sha256(data).hexdigest(),
            "data": base64.b64encode(data).decode("ascii"),
        }, sort_keys=True), flush=True)
    except OSError as error:
        print(json.dumps({
            "kind": "read_error",
            "path": row["path"],
            "error": str(error),
        }, sort_keys=True), flush=True)
'''

STOP_REQUESTED = False


def utc_now() -> datetime:
    return datetime.now(UTC)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_bytes(record: object) -> bytes:
    return (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()


def write_exclusive(path: Path, data: bytes) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    return sha256(data)


def validate_relative_remote_path(text: str) -> PurePosixPath:
    path = PurePosixPath(text)
    if path.is_absolute() or not path.parts or any(part in ("", ".", "..") for part in path.parts):
        raise ValueError(f"unsafe remote relative path: {text!r}")
    first = path.parts[0]
    if first in ALLOWED_TOP_FILE_NAMES and len(path.parts) == 1:
        return path
    if first in ALLOWED_DIRECTORY_NAMES or any(
        first.startswith(prefix) for prefix in ALLOWED_DIRECTORY_PREFIXES
    ):
        return path
    raise ValueError(f"remote path leaves whitelist: {text!r}")


def remote_config() -> dict:
    return {
        "base": str(REMOTE_BASE),
        "exact_dirs": sorted(ALLOWED_DIRECTORY_NAMES),
        "prefix_dirs": list(ALLOWED_DIRECTORY_PREFIXES),
        "top_files": sorted(ALLOWED_TOP_FILE_NAMES),
        "max_structured_bytes": 8 * 1024 * 1024,
        "max_text_tail_bytes": 512 * 1024,
        "max_items": 1000,
        "transfer_budget_bytes": 48 * 1024 * 1024,
    }


def poll_remote(previous: dict[str, list]) -> tuple[dict, list[dict], list[dict]]:
    program = base64.b64encode(REMOTE_PROGRAM.encode()).decode("ascii")
    config = base64.b64encode(json.dumps(remote_config(), sort_keys=True).encode()).decode("ascii")
    remote_command = (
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
            remote_command,
        ],
        input=json.dumps(previous, sort_keys=True).encode(),
        capture_output=True,
        timeout=70,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"ssh returned {completed.returncode}: "
            + completed.stderr.decode(errors="replace")[-4000:]
        )
    if len(completed.stdout) > 80 * 1024 * 1024:
        raise RuntimeError("remote metadata response exceeded 80 MiB")
    inventory = None
    files = []
    errors = []
    for raw in completed.stdout.splitlines():
        row = json.loads(raw)
        kind = row.get("kind")
        if kind == "inventory" and inventory is None:
            inventory = row
        elif kind == "file":
            validate_relative_remote_path(row["path"])
            files.append(row)
        elif kind == "read_error":
            validate_relative_remote_path(row["path"])
            errors.append(row)
        else:
            raise ValueError(f"unexpected remote protocol row: {kind!r}")
    if inventory is None or inventory.get("base") != str(REMOTE_BASE):
        raise ValueError("remote inventory header missing or outside authorized base")
    for row in inventory["items"]:
        validate_relative_remote_path(row["path"])
    return inventory, files, errors


def preserve_blob(blobs: Path, digest: str, data: bytes) -> Path:
    if sha256(data) != digest or len(digest) != 64:
        raise ValueError("remote blob digest mismatch")
    target = blobs / digest[:2] / digest
    if target.exists():
        if not target.is_file() or sha256(target.read_bytes()) != digest:
            raise ValueError("existing content-addressed blob differs")
    else:
        write_exclusive(target, data)
    return target


def one_snapshot(output: Path, counter: int, state: dict[str, dict]) -> tuple[dict, str]:
    previous = {
        path: [row["size"], row["mtime_ns"], row["mode"], row["offset"]]
        for path, row in state.items()
    }
    inventory, frames, read_errors = poll_remote(previous)
    frame_by_path = {row["path"]: row for row in frames}
    current = {}
    fetched = []
    for item in inventory["items"]:
        path = item["path"]
        signature = (item["size"], item["mtime_ns"], item["mode"], item["offset"])
        old = state.get(path)
        if old is not None and signature == (
            old["size"], old["mtime_ns"], old["mode"], old["offset"]
        ):
            current[path] = old
            continue
        frame = frame_by_path.get(path)
        if frame is None:
            current[path] = {**item, "blob_sha256": None, "fetch_pending": True}
            continue
        data = base64.b64decode(frame.pop("data"), validate=True)
        if (
            frame["size"] != item["size"]
            or frame["mtime_ns"] != item["mtime_ns"]
            or frame["mode"] != item["mode"]
            or frame["offset"] != item["offset"]
        ):
            raise ValueError("remote frame identity differs from inventory")
        blob = preserve_blob(output / "blobs", frame["sha256"], data)
        current[path] = {
            **item,
            "blob_sha256": frame["sha256"],
            "blob": str(blob.relative_to(output)),
            "fetch_pending": False,
        }
        fetched.append({"path": path, "sha256": frame["sha256"], "bytes": len(data)})
    state.clear()
    state.update(current)
    observed = datetime.fromisoformat(inventory["observed_at"]).strftime(
        "%Y%m%dT%H%M%S.%fZ"
    )
    snapshot_path = output / "snapshots" / f"snapshot-{counter:04d}-{observed}.json"
    snapshot = {
        "schema": "connectplay-amax77-readonly-metadata-snapshot-v1",
        "remote_host": REMOTE_HOST,
        "remote_base": str(REMOTE_BASE),
        "observed_at": inventory["observed_at"],
        "discovered_whitelisted_roots": inventory["roots"],
        "inventory_items": len(inventory["items"]),
        "fetched": fetched,
        "fetch_read_errors": read_errors,
        "remote_skipped": inventory["skipped"],
        "current": [state[path] for path in sorted(state)],
    }
    snapshot_sha = write_exclusive(snapshot_path, canonical_bytes(snapshot))
    return {
        "path": str(snapshot_path.relative_to(output)),
        "sha256": snapshot_sha,
        "observed_at": inventory["observed_at"],
        "items": len(state),
        "fetched": len(fetched),
    }, snapshot_sha


def handle_stop(_signum, _frame) -> None:
    global STOP_REQUESTED
    STOP_REQUESTED = True


def validate_local_arguments(args, deadline: datetime) -> None:
    output = args.output.resolve()
    if not output.is_relative_to(ALLOWED_OUTPUT_BASE.resolve()):
        raise ValueError("output must remain under the local project certificate root")
    if output.exists():
        raise ValueError("output must be a new path")
    if deadline.tzinfo is None or deadline > LATEST_DEADLINE or deadline <= utc_now():
        raise ValueError("deadline is naive, expired, or later than authorization")
    if not 60 <= args.interval_seconds <= 900:
        raise ValueError("interval must be 60..900 seconds")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--deadline", default="2026-09-06T22:20:00+00:00")
    parser.add_argument("--interval-seconds", type=int, default=180)
    parser.add_argument("--acceptance", type=Path)
    parser.add_argument("--acceptance-sha256")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    parsed_deadline = datetime.fromisoformat(args.deadline)
    if parsed_deadline.tzinfo is None:
        raise ValueError("deadline must include an explicit timezone")
    deadline = parsed_deadline.astimezone(UTC)
    validate_local_arguments(args, deadline)
    if bool(args.acceptance) != bool(args.acceptance_sha256):
        parser.error("acceptance path and hash must be supplied together")
    acceptance_binding = None
    if args.acceptance:
        raw = args.acceptance.resolve(strict=True).read_bytes()
        if sha256(raw) != args.acceptance_sha256:
            raise ValueError("acceptance digest differs")
        acceptance_binding = {
            "path": str(args.acceptance.resolve().relative_to(PROJECT_ROOT)),
            "sha256": args.acceptance_sha256,
        }
    args.output.mkdir(parents=True)
    signal.signal(signal.SIGTERM, handle_stop)
    signal.signal(signal.SIGINT, handle_stop)
    started_at = utc_now().isoformat()
    state = {}
    snapshots = []
    poll_errors = []
    counter = 0
    while not STOP_REQUESTED:
        now = utc_now()
        if not args.once and (deadline - now).total_seconds() <= 90:
            break
        counter += 1
        try:
            row, _ = one_snapshot(args.output, counter, state)
            snapshots.append(row)
            print(json.dumps({"snapshot": row}, sort_keys=True), flush=True)
        except Exception as error:
            error_row = {
                "at": utc_now().isoformat(),
                "type": type(error).__name__,
                "error": str(error),
            }
            poll_errors.append(error_row)
            print(json.dumps({"poll_error": error_row}, sort_keys=True), flush=True)
        if args.once:
            break
        remaining = (deadline - utc_now()).total_seconds() - 90
        if remaining <= 0:
            break
        time.sleep(min(args.interval_seconds, remaining))
    final = {
        "schema": "connectplay-amax77-readonly-metadata-final-manifest-v1",
        "remote_host": REMOTE_HOST,
        "remote_base": str(REMOTE_BASE),
        "started_at": started_at,
        "finished_at": utc_now().isoformat(),
        "deadline": deadline.isoformat(),
        "stop_requested": STOP_REQUESTED,
        "interval_seconds": args.interval_seconds,
        "acceptance": acceptance_binding,
        "snapshots": snapshots,
        "snapshot_count": len(snapshots),
        "poll_errors": poll_errors,
        "final_current_items": len(state),
        "read_only_remote_contract": True,
        "no_remote_write_or_delete": True,
        "local_snapshots_exclusive": True,
        "script_sha256": sha256(Path(__file__).read_bytes()),
    }
    final_sha = write_exclusive(args.output / "final-manifest.json", canonical_bytes(final))
    print(json.dumps({"final_manifest_sha256": final_sha, **final}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
