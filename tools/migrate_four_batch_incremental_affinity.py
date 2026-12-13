"""Move two persistent screen workers away from newly occupied SMT siblings."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

CANDIDATES = (14, 15, 20, 21, 22, 25, 28)


def cpu_counters() -> dict[int, tuple[int, int]]:
    answer = {}
    for line in Path("/proc/stat").read_text().splitlines():
        fields = line.split()
        if fields[0].startswith("cpu") and fields[0][3:].isdigit():
            values = list(map(int, fields[1:]))
            answer[int(fields[0][3:])] = (sum(values), values[3] + values[4])
    return answer


def parse_cpu_list(value: str) -> set[int]:
    answer = set()
    for part in value.split(","):
        ends = [int(item) for item in part.split("-")]
        answer.update(range(ends[0], ends[-1] + 1))
    return answer


def blocked_by_restricted_tasks(watched: set[int], ignored: set[int]) -> tuple[set[int], list]:
    available = set(os.sched_getaffinity(0))
    blocked = set()
    conflicts = []
    for status in Path("/proc").glob("[0-9]*/status"):
        try:
            pid = int(status.parent.name)
            rows = {
                line.split(":", 1)[0]: line.split(":", 1)[1].strip()
                for line in status.read_text().splitlines()
                if ":" in line
            }
            allowed = parse_cpu_list(rows["Cpus_allowed_list"])
            if int(rows["Uid"].split()[1]) != 1000 or pid in ignored:
                continue
        except (FileNotFoundError, KeyError, PermissionError, ValueError):
            continue
        if allowed != available and allowed & watched:
            blocked.update(allowed)
            conflicts.append(
                {"pid": pid, "name": rows.get("Name"), "allowed": rows["Cpus_allowed_list"]}
            )
    return blocked, conflicts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--pids", type=int, nargs=2, required=True)
    args = parser.parse_args()
    run = args.run.resolve(strict=True)
    output = run / "affinity-migration-v1.json"
    if output.exists() or not run.is_relative_to(Path("/home/amax/xzq")):
        parser.error("a new record in an amax77 xzq run is required")
    old = {pid: sorted(os.sched_getaffinity(pid)) for pid in args.pids}
    if any(value != [1, 5, 6, 9] for value in old.values()):
        raise RuntimeError(f"screen worker affinity changed before migration: {old}")
    watched = set(CANDIDATES) | {cpu + 32 for cpu in CANDIDATES}
    before = cpu_counters()
    time.sleep(5)
    after = cpu_counters()
    busy = {}
    for cpu in sorted(watched):
        total = after[cpu][0] - before[cpu][0]
        idle = after[cpu][1] - before[cpu][1]
        busy[cpu] = 1 - idle / max(1, total)
    blocked, conflicts = blocked_by_restricted_tasks(watched, set(args.pids))
    selected = [
        cpu
        for cpu in CANDIDATES
        if cpu not in blocked
        and cpu + 32 not in blocked
        and busy[cpu] <= 0.20
        and busy[cpu + 32] <= 0.20
    ][:2]
    if len(selected) != 2:
        raise RuntimeError(f"two idle migration targets are unavailable: {busy}, {conflicts}")
    for pid, cpu in zip(args.pids, selected, strict=True):
        os.sched_setaffinity(pid, {cpu})
    current = {pid: sorted(os.sched_getaffinity(pid)) for pid in args.pids}
    if current != {pid: [cpu] for pid, cpu in zip(args.pids, selected, strict=True)}:
        raise RuntimeError("post-migration affinity verification failed")
    record = {
        "schema": "connectplay-four-batch-incremental-affinity-migration-v1",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        "reason": "later novel-audit workers occupied SMT siblings 38 and 41",
        "pids": list(args.pids),
        "old_affinity": {str(key): value for key, value in old.items()},
        "new_affinity": {str(key): value for key, value in current.items()},
        "sampled_busy_fraction": {str(key): value for key, value in busy.items()},
        "restricted_affinity_conflicts": conflicts,
        "no_delete_operations": True,
        "current_tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    raw = (json.dumps(record, indent=2) + "\n").encode()
    with output.open("xb") as stream:
        stream.write(raw)
    print(json.dumps({"record_sha256": hashlib.sha256(raw).hexdigest(), **record}))


if __name__ == "__main__":
    main()
