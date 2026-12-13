"""Launch the frozen four-batch library cold audit on four idle amax77 CPUs."""

from __future__ import annotations

import hashlib
import json
import os
import resource
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

AMAX_ROOT = Path("/home/amax/xzq")
SOURCE = AMAX_ROOT / "connectplay-four-batch-library-audit-v1-20260906-r1"
RUN = AMAX_ROOT / "connectplay-four-batch-library-audit-v1-20260906-run-r1"
PYTHON = Path(
    "/home/amax/.local/share/uv/python/"
    "cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
)
BOOT_ID = "e54ff058-bbb3-49d4-baa4-a5be866519f4"
CPUS = (2, 6, 7, 9)
SIBLINGS = (34, 38, 39, 41)
MEMORY_FLOOR = 256 * 1024**3
DISK_FLOOR = 100 * 1024**3
ADDRESS_LIMIT = 4 * 1024**3
SOFT_STOP = datetime(2026, 9, 6, 13, 59, tzinfo=UTC).timestamp()


def available_memory() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


def free_bytes(path: Path) -> int:
    stat = os.statvfs(path)
    return stat.f_bavail * stat.f_frsize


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


def restricted_affinity_conflicts() -> list[dict]:
    available = set(os.sched_getaffinity(0))
    watched = set(CPUS + SIBLINGS)
    conflicts = []
    for status in Path("/proc").glob("[0-9]*/status"):
        try:
            rows = {
                line.split(":", 1)[0]: line.split(":", 1)[1].strip()
                for line in status.read_text().splitlines()
                if ":" in line
            }
            if int(rows["Uid"].split()[1]) != 1000:
                continue
            allowed = parse_cpu_list(rows["Cpus_allowed_list"])
        except (FileNotFoundError, KeyError, PermissionError, ValueError):
            continue
        if allowed != available and allowed & watched:
            conflicts.append(
                {
                    "pid": int(status.parent.name),
                    "name": rows.get("Name"),
                    "allowed": rows["Cpus_allowed_list"],
                }
            )
    return conflicts


def source_verified() -> tuple[int, str]:
    path = SOURCE / "source-manifest.json"
    raw = path.read_bytes()
    manifest = json.loads(raw)
    for relative, expected in manifest.items():
        candidate = (SOURCE / relative).resolve(strict=True)
        if not candidate.is_relative_to(SOURCE) or hashlib.sha256(
            candidate.read_bytes()
        ).hexdigest() != expected:
            raise ValueError(f"frozen source differs: {relative}")
    return len(manifest), hashlib.sha256(raw).hexdigest()


def main() -> None:
    if (
        os.getuid() != 1000
        or Path("/proc/sys/kernel/random/boot_id").read_text().strip() != BOOT_ID
        or not SOURCE.is_dir()
        or not PYTHON.is_file()
        or RUN.exists()
        or available_memory() < MEMORY_FLOOR
        or free_bytes(AMAX_ROOT) < DISK_FLOOR
        or time.time() >= SOFT_STOP
    ):
        raise RuntimeError("amax77 audit identity, output, resources, or time differ")
    files, source_manifest_sha = source_verified()
    before = cpu_counters()
    time.sleep(5)
    after = cpu_counters()
    busy = {}
    for cpu in CPUS + SIBLINGS:
        total = after[cpu][0] - before[cpu][0]
        idle = after[cpu][1] - before[cpu][1]
        busy[cpu] = 1 - idle / max(1, total)
    conflicts = restricted_affinity_conflicts()
    if any(value > 0.20 for value in busy.values()) or conflicts:
        raise RuntimeError(
            f"selected CPUs or physical siblings are not idle: {busy}, {conflicts}"
        )

    RUN.mkdir()
    environment = dict(os.environ)
    environment.update(
        {
            "PYTHONPATH": os.pathsep.join(
                (str(SOURCE / "src"), str(SOURCE / "vendor"))
            ),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
        }
    )
    seconds = max(1, int(SOFT_STOP - time.time()))
    command = [
        "nice",
        "-n",
        "19",
        "timeout",
        "--signal=TERM",
        "--kill-after=60s",
        f"{seconds}s",
        "taskset",
        "-c",
        ",".join(map(str, CPUS)),
        str(PYTHON),
        str(SOURCE / "tools/audit_four_batch_forcing_library.py"),
        str(
            SOURCE
            / "certificates/defense-four-batch-forcing-v1/proofs-pre-paired-v1"
        ),
        str(RUN / "independent-audit-v1"),
        "--workers",
        "4",
    ]

    def limit_address_space() -> None:
        resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_LIMIT, ADDRESS_LIMIT))

    log = (RUN / "run.log").open("xb")
    process = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        env=environment,
        preexec_fn=limit_address_space,
    )
    launch = {
        "schema": "connectplay-four-batch-library-audit-launch-v1",
        "pid": process.pid,
        "command": command,
        "cpus": list(CPUS),
        "physical_siblings_checked": list(SIBLINGS),
        "sampled_busy_fraction": {str(key): value for key, value in busy.items()},
        "restricted_affinity_conflicts": conflicts,
        "nice": 19,
        "address_limit_bytes": ADDRESS_LIMIT,
        "memory_available_bytes": available_memory(),
        "disk_free_bytes": free_bytes(AMAX_ROOT),
        "source_files_verified": files,
        "source_manifest_sha256": source_manifest_sha,
        "soft_stop_utc": "2026-09-06T13:59:00Z",
        "hard_stop_utc": "2026-09-06T14:00:00Z",
    }
    (RUN / "launch.json").write_text(json.dumps(launch, indent=2) + "\n")
    print(json.dumps(launch))


if __name__ == "__main__":
    main()
