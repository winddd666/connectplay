"""Preserve bounded read-only /proc progress for four exact ECP11 lanes."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

from connectplay.immutable_records import read_record

PROJECT_ROOT = Path("/home/xzq/projects/connectplay")
OUTPUT_BASE = PROJECT_ROOT / (
    "certificates/defense-strip-edge-coupled-v1/amax77-proc-progress-v1"
)
REMOTE_HOST = "amax77"
REMOTE_PYTHON = (
    "/home/amax/.local/share/uv/python/"
    "cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
)
REMOTE_ROOT = "/home/amax/xzq/connectplay-ecp11-pairing128-r2"
REMOTE_RUN_ROOT = "/home/amax/xzq/connectplay-ecp11-pairing128-run-r2"
BINARY = REMOTE_ROOT + "/pairing-dfpn128-static"
LANES = (
    (0, 2607557, 141932353, 2),
    (1, 2607558, 141932354, 3),
    (2, 2607559, 141932354, 4),
    (3, 2607560, 141932354, 15),
)
LATEST_DEADLINE = datetime.fromisoformat("2026-09-06T22:15:00+00:00")
MAX_RESPONSE_BYTES = 64 * 1024
SSH_TIMEOUT_SECONDS = 20

REMOTE_PROGRAM = r'''
import json
import os
import pathlib
import sys
from datetime import datetime, timezone

config = json.loads(sys.stdin.read())
rows = []
for lane, pid, expected_ticks, cpu in config["lanes"]:
    proc = pathlib.Path(f"/proc/{pid}")
    if not proc.is_dir():
        rows.append({"lane": lane, "pid": pid, "expected_start_ticks": expected_ticks,
                     "state": "absent"})
        continue
    fields = (proc / "stat").read_text().split()
    status = {}
    for line in (proc / "status").read_text().splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            status[key] = value.strip()
    statm = list(map(int, (proc / "statm").read_text().split()))
    rows.append({
        "lane": lane, "pid": pid, "expected_start_ticks": expected_ticks,
        "start_ticks": int(fields[21]), "ppid": int(fields[3]),
        "pgrp": int(fields[4]), "nice": int(fields[18]),
        "state": fields[2], "cpu_ticks": int(fields[13]) + int(fields[14]),
        "rss_bytes": statm[1] * os.sysconf("SC_PAGE_SIZE"),
        "vmsize_bytes": statm[0] * os.sysconf("SC_PAGE_SIZE"),
        "affinity": status["Cpus_allowed_list"],
        "cwd": str((proc / "cwd").resolve()),
        "exe": str((proc / "exe").resolve()),
        "cmdline": [part.decode() for part in
                    (proc / "cmdline").read_bytes().rstrip(b"\0").split(b"\0")],
    })
files = {}
run_root = pathlib.Path(config["run_root"])
for lane, pid, expected_ticks, cpu in config["lanes"]:
    seed = config["seeds"][lane]
    stem = f"lane-{lane:02d}-seed-{seed:020d}"
    for suffix in ("native.json", "stderr", "lifecycle.json"):
        path = run_root / f"{stem}.{suffix}"
        try:
            metadata = path.stat(follow_symlinks=False)
            files[path.name] = {"size": metadata.st_size,
                                "mtime_ns": metadata.st_mtime_ns,
                                "regular": path.is_file() and not path.is_symlink()}
        except FileNotFoundError:
            files[path.name] = None
heartbeat = run_root / "controller-heartbeats.jsonl"
heartbeat_age = None
if heartbeat.is_file() and not heartbeat.is_symlink():
    heartbeat_age = max(0.0, datetime.now(timezone.utc).timestamp() -
                        heartbeat.stat(follow_symlinks=False).st_mtime)
print(json.dumps({"schema": "connectplay-ecp11-proc-progress-frame-v1",
    "observed_utc": datetime.now(timezone.utc).isoformat(),
    "remote_root": config["root"], "remote_run_root": config["run_root"],
    "lanes": rows, "files": files, "controller_heartbeat_age_seconds": heartbeat_age},
    sort_keys=True))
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
        "root": REMOTE_ROOT,
        "run_root": REMOTE_RUN_ROOT,
        "lanes": [list(row) for row in LANES],
        "seeds": [0, 1, 8, 2**64 - 1],
    }


def validate_remote(frame: dict) -> None:
    if (
        frame.get("schema") != "connectplay-ecp11-proc-progress-frame-v1"
        or frame.get("remote_root") != REMOTE_ROOT
        or frame.get("remote_run_root") != REMOTE_RUN_ROOT
        or not isinstance(frame.get("files"), dict)
        or not isinstance(frame.get("lanes"), list)
        or len(frame["lanes"]) != 4
    ):
        raise ValueError("ECP proc frame root identity differs")
    for expected, row in zip(LANES, frame["lanes"], strict=True):
        lane, pid, ticks, cpu = expected
        if row.get("state") == "absent":
            if row != {
                "lane": lane,
                "pid": pid,
                "expected_start_ticks": ticks,
                "state": "absent",
            }:
                raise ValueError("ECP absent lane identity differs")
            continue
        if (
            row.get("lane") != lane
            or row.get("pid") != pid
            or row.get("expected_start_ticks") != ticks
            or row.get("start_ticks") != ticks
            or row.get("nice") != 19
            or row.get("affinity") != str(cpu)
            or row.get("cwd") != REMOTE_ROOT
            or row.get("exe") != BINARY
            or row.get("cmdline") != [BINARY]
            or type(row.get("rss_bytes")) is not int
            or row["rss_bytes"] < 0
            or type(row.get("vmsize_bytes")) is not int
            or row["vmsize_bytes"] < 0
            or type(row.get("cpu_ticks")) is not int
            or row["cpu_ticks"] < 0
        ):
            raise ValueError("ECP live lane identity or counter differs")
    for name, metadata in frame["files"].items():
        if (
            "/" in name
            or not name.startswith("lane-")
            or (
                metadata is not None
                and (
                    metadata.get("regular") is not True
                    or type(metadata.get("size")) is not int
                    or metadata["size"] < 0
                )
            )
        ):
            raise ValueError("ECP output metadata differs")


def poll_remote() -> dict:
    program = base64.b64encode(REMOTE_PROGRAM.encode()).decode()
    command = (
        REMOTE_PYTHON
        + " -c \"import base64;exec(base64.b64decode('"
        + program
        + "'))\""
    )
    completed = subprocess.run(
        [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=8",
            REMOTE_HOST,
            command,
        ],
        input=canonical(remote_config()),
        capture_output=True,
        timeout=SSH_TIMEOUT_SECONDS,
        check=False,
    )
    if completed.returncode:
        raise RuntimeError(
            f"read-only proc SSH failed {completed.returncode}: "
            + completed.stderr.decode(errors="replace")[-1000:]
        )
    if len(completed.stdout) > MAX_RESPONSE_BYTES:
        raise RuntimeError("proc SSH response exceeded 64 KiB")
    frame = json.loads(completed.stdout)
    validate_remote(frame)
    return frame


def seal(output: Path, watcher_sha: str, reason: str) -> str:
    files = {
        str(path.relative_to(output)): digest(path.read_bytes())
        for path in sorted(output.rglob("*"))
        if path.is_file() and path.name != "manifest.json"
    }
    record = {
        "schema": "connectplay-ecp11-proc-progress-final-manifest-v1",
        "sealed_at": datetime.now(UTC).isoformat(),
        "reason": reason,
        "watcher_sha256": watcher_sha,
        "remote_host": REMOTE_HOST,
        "remote_root": REMOTE_ROOT,
        "remote_run_root": REMOTE_RUN_ROOT,
        "lanes": [list(row) for row in LANES],
        "files": files,
    }
    return write_exclusive(output / "manifest.json", canonical(record))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--deadline", type=datetime.fromisoformat, required=True)
    parser.add_argument("--interval-seconds", type=int, default=120)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--acceptance", type=Path, required=True)
    parser.add_argument("--acceptance-sha256", required=True)
    args = parser.parse_args()
    deadline = args.deadline.astimezone(UTC)
    if (
        args.output.resolve().parent != OUTPUT_BASE
        or args.output.exists()
        or not 60 <= args.interval_seconds <= 300
        or deadline > LATEST_DEADLINE
        or (not args.once and deadline <= datetime.now(UTC))
    ):
        parser.error("proc watcher output, interval, or deadline guard failed")
    acceptance, _ = read_record(args.acceptance, args.acceptance_sha256)
    watcher_sha = digest(Path(__file__).read_bytes())
    if (
        acceptance.get("accepted") is not True
        or acceptance.get("watcher_sha256") != watcher_sha
        or acceptance.get("lanes") != [list(row) for row in LANES]
    ):
        raise ValueError("proc watcher acceptance identity differs")
    args.output.mkdir(parents=True)
    counter = 0
    reason = "once"
    try:
        while True:
            if counter and datetime.now(UTC) >= deadline:
                reason = "deadline"
                break
            counter += 1
            frame = poll_remote()
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S.%fZ")
            write_exclusive(
                args.output / "snapshots" / f"snapshot-{counter:04d}-{stamp}.json",
                canonical(frame),
            )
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
