"""Launch a supervised incremental screen window on idle amax77 CPUs."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import subprocess
import time
from datetime import datetime
from pathlib import Path

AMAX_ROOT = Path("/home/amax/xzq")
SOURCE = Path(__file__).resolve().parents[1]
PYTHON = Path(
    "/home/amax/.local/share/uv/python/"
    "cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
)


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


def restricted_affinity_conflicts(watched: set[int]) -> list[dict]:
    available = set(range(os.cpu_count() or 0))
    ignored = {os.getpid(), os.getppid()}
    conflicts = []
    for status in Path("/proc").glob("[0-9]*/status"):
        try:
            if int(status.parent.name) in ignored:
                continue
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


def select_idle_pairs(candidate_pairs) -> tuple[tuple[int, ...], tuple[int, ...], dict, list]:
    watched = {cpu for pair in candidate_pairs for cpu in pair}
    before = cpu_counters()
    time.sleep(5)
    after = cpu_counters()
    busy = {}
    for cpu in sorted(watched):
        total = after[cpu][0] - before[cpu][0]
        idle = after[cpu][1] - before[cpu][1]
        busy[cpu] = 1 - idle / max(1, total)
    conflicts = restricted_affinity_conflicts(watched)
    blocked = set()
    for row in conflicts:
        blocked.update(parse_cpu_list(row["allowed"]))
    selected = [
        pair
        for pair in candidate_pairs
        if not (set(pair) & blocked) and all(busy[cpu] <= 0.20 for cpu in pair)
    ][:8]
    if not selected:
        raise RuntimeError(f"an idle physical core is unavailable: {busy}, {conflicts}")
    return (
        tuple(pair[0] for pair in selected),
        tuple(pair[1] for pair in selected),
        busy,
        conflicts,
    )


def source_verified(expected_manifest_sha: str) -> int:
    path = SOURCE / "source-manifest.json"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_manifest_sha:
        raise ValueError("frozen screen source manifest differs")
    manifest = json.loads(raw)
    for relative, expected in manifest.items():
        candidate = (SOURCE / relative).resolve(strict=True)
        if not candidate.is_relative_to(SOURCE) or hashlib.sha256(
            candidate.read_bytes()
        ).hexdigest() != expected:
            raise ValueError(f"frozen screen source differs: {relative}")
    return len(manifest)


def process_start_ticks(pid: int) -> int:
    fields = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()
    return int(fields[19])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest-sha256", required=True)
    args = parser.parse_args()
    spec = json.loads((SOURCE / "prepared/launch-spec.json").read_text())
    if spec.get("schema") != "connectplay-four-batch-incremental-launch-spec-v1":
        raise ValueError("frozen launch specification differs")
    run = Path(spec["remote_run"])
    candidate_cores = tuple(spec["candidate_physical_cores"])
    candidate_pairs = tuple((cpu, cpu + 32) for cpu in candidate_cores)
    soft_stop = datetime.fromisoformat(
        spec["soft_stop_utc"].replace("Z", "+00:00")
    ).timestamp()
    if (
        os.getuid() != 1000
        or spec.get("authorized_host") != "amax77"
        or str(SOURCE) != spec.get("remote_source")
        or SOURCE.parent != AMAX_ROOT
        or run.parent != AMAX_ROOT
        or not set(candidate_cores) <= {1, 5, 6, 8, 9, 14}
        or len(candidate_cores) != len(set(candidate_cores))
        or Path("/proc/sys/kernel/random/boot_id").read_text().strip() != spec["boot_id"]
        or not SOURCE.is_dir()
        or not PYTHON.is_file()
        or run.exists()
        or available_memory() < spec["memory_floor_bytes"]
        or free_bytes(AMAX_ROOT) < spec["disk_floor_bytes"]
        or time.time() >= soft_stop
        or spec.get("nice") != 19
        or spec.get("no_delete_operations") is not True
    ):
        raise RuntimeError("amax77 screen identity, output, resources, or time differ")
    files = source_verified(args.source_manifest_sha256)
    job = SOURCE / "prepared/job.json.gz"
    if hashlib.sha256(job.read_bytes()).hexdigest() != spec["job_sha256"]:
        raise ValueError("frozen incremental job differs")
    cpus, siblings, busy, conflicts = select_idle_pairs(candidate_pairs)

    run.mkdir()
    environment = dict(os.environ)
    environment.update(
        {
            "PYTHONPATH": os.pathsep.join(
                (str(SOURCE / "src"), str(SOURCE / "vendor"), str(SOURCE))
            ),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
        }
    )
    command = [
        "nice",
        "-n",
        "19",
        "taskset",
        "-c",
        ",".join(map(str, cpus)),
        str(PYTHON),
        str(SOURCE / "tools/supervise_four_batch_forcing_incremental_window.py"),
        "--job",
        str(job),
        "--output",
        str(run / "screen-v1"),
        "--job-sha256",
        spec["job_sha256"],
        "--workers",
        str(len(cpus)),
        "--python",
        str(PYTHON),
        "--source",
        str(SOURCE),
        "--soft-stop-epoch",
        str(soft_stop),
        "--watched-siblings",
        ",".join(map(str, siblings)),
        "--memory-floor-bytes",
        str(spec["memory_floor_bytes"]),
        "--disk-floor-bytes",
        str(spec["disk_floor_bytes"]),
        "--exit-record",
        str(run / "window-exit.json"),
    ]

    def limit_address_space() -> None:
        limit = spec["address_limit_bytes"]
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))

    log = (run / "supervisor.log").open("xb")
    process = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        env=environment,
        preexec_fn=limit_address_space,
    )
    time.sleep(2)
    early_returncode = process.poll()
    start_ticks = process_start_ticks(process.pid) if early_returncode is None else None
    launch = {
        "schema": "connectplay-four-batch-incremental-launch-v1",
        "pid": process.pid,
        "pid_start_ticks": start_ticks,
        "command": command,
        "cpus": list(cpus),
        "physical_siblings_checked": list(siblings),
        "sampled_busy_fraction": {str(key): value for key, value in busy.items()},
        "restricted_affinity_conflicts": conflicts,
        "nice": 19,
        "address_limit_bytes": spec["address_limit_bytes"],
        "memory_available_bytes": available_memory(),
        "disk_free_bytes": free_bytes(AMAX_ROOT),
        "source_files_verified": files,
        "source_manifest_sha256": args.source_manifest_sha256,
        "job_sha256": spec["job_sha256"],
        "launch_spec_sha256": hashlib.sha256(
            (SOURCE / "prepared/launch-spec.json").read_bytes()
        ).hexdigest(),
        "soft_stop_utc": spec["soft_stop_utc"],
        "hard_stop_utc": spec["hard_stop_utc"],
        "early_returncode_after_2s": early_returncode,
    }
    (run / "launch.json").write_text(json.dumps(launch, indent=2) + "\n")
    if early_returncode is not None:
        raise RuntimeError(f"incremental worker exited during startup: {early_returncode}")
    print(json.dumps(launch))


if __name__ == "__main__":
    main()
