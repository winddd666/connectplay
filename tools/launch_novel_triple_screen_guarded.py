"""Guarded amax77 launcher for the frozen novel triple structural screen."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import signal
import socket
import subprocess
import sys
import time
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

AUTHORIZED_HOST = "amax77"
AUTHORIZED_HOSTNAME = "amax"
AUTHORIZED_ROOT = Path("/home/amax/xzq")
STOP_UTC = "2026-09-06T11:59:00+00:00"
DEADLINE_UTC = "2026-09-06T12:00:00+00:00"
EXCLUDED_CPUS = {0, 1, 2, 3, 4, 5, 7, 8, 9, 11, 14, 15, 16, 17, 18, 19}


class LaunchSignal(BaseException):
    pass


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timestamp(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def memory_available():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


def disk_available(path):
    stat = os.statvfs(path)
    return stat.f_bavail * stat.f_frsize


def cpu_counters():
    result = {}
    for line in Path("/proc/stat").read_text().splitlines():
        fields = line.split()
        if fields[0].startswith("cpu") and fields[0][3:].isdigit():
            values = list(map(int, fields[1:]))
            result[int(fields[0][3:])] = (sum(values[:8]), values[3] + values[4])
    return result


def select_idle_cpus(count):
    before = cpu_counters()
    time.sleep(1)
    after = cpu_counters()
    eligible_affinity = os.sched_getaffinity(0) - EXCLUDED_CPUS
    busy = {
        cpu: 1
        - (after[cpu][1] - before[cpu][1])
        / max(1, after[cpu][0] - before[cpu][0])
        for cpu in eligible_affinity
        if cpu in before and cpu in after
    }
    eligible = sorted(
        (cpu for cpu, fraction in busy.items() if fraction <= 0.20),
        key=lambda cpu: (busy[cpu], cpu),
    )
    if len(eligible) < count:
        raise ValueError("fewer than eight nonexcluded CPUs are at most 20% busy")
    selected = eligible[:count]
    return selected, {str(cpu): busy[cpu] for cpu in selected}


def verify_source(source, deployment):
    manifest_path = source / "source-manifest.json"
    if digest(manifest_path) != deployment["source_manifest_sha256"]:
        raise ValueError("frozen source manifest digest differs")
    files = json.loads(manifest_path.read_text())
    for relative, expected in files.items():
        path = source / relative
        if not path.is_file() or digest(path) != expected:
            raise ValueError(f"frozen source file differs: {relative}")


def terminate_owned_session(guard_module, session, run_root):
    for signum in (signal.SIGTERM, signal.SIGKILL):
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            descriptor = None
            try:
                info = guard_module.identity(int(entry.name))
                if (
                    info.session != session
                    or info.uid != os.geteuid()
                    or not Path(info.cwd).is_relative_to(run_root)
                ):
                    continue
                descriptor = guard_module.pidfd_open(info.pid)
                current = guard_module.identity(info.pid)
                if current.token == info.token and guard_module.live_fd(descriptor):
                    guard_module.pidfd_signal(descriptor, signum)
            except (OSError, ValueError):
                pass
            finally:
                if descriptor is not None:
                    os.close(descriptor)
        if signum == signal.SIGTERM:
            time.sleep(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deployment", type=Path, required=True)
    args = parser.parse_args()
    deployment_path = args.deployment.resolve(strict=True)
    deployment = json.loads(deployment_path.read_text())
    run_root = Path.cwd().resolve(strict=True)
    source = run_root / "source"
    if (
        deployment.get("schema")
        != "connectplay-novel-triple-screen-deployment-v1"
        or socket.gethostname().split(".")[0] != AUTHORIZED_HOSTNAME
        or deployment.get("authorized_host") != AUTHORIZED_HOST
        or deployment.get("authorized_hostname") != AUTHORIZED_HOSTNAME
        or os.geteuid() != deployment.get("authorized_uid")
        or run_root == AUTHORIZED_ROOT
        or not run_root.is_relative_to(AUTHORIZED_ROOT)
        or deployment_path.parent != run_root
        or not source.is_dir()
    ):
        raise ValueError("deployment host, UID, or /home/amax/xzq run root differs")
    boot_id = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    if boot_id != deployment["authorized_boot_id"]:
        raise ValueError("amax77 boot identity differs")
    if (
        deployment["workers"] != 8
        or deployment["nice"] != 19
        or deployment["busy_cpu_ceiling"] != 0.20
        or deployment["excluded_cpus"] != sorted(EXCLUDED_CPUS)
        or deployment["memory_floor_bytes"] != 256 * 1024**3
        or deployment["disk_floor_bytes"] != 100 * 1024**3
        or deployment["address_limit_bytes_per_child"] != 8 * 1024**3
        or deployment["authorized_stop_utc"] != STOP_UTC
        or deployment["authorized_deadline_utc"] != DEADLINE_UTC
    ):
        raise ValueError("frozen amax77 resource policy differs")
    if time.time() >= timestamp(STOP_UTC):
        raise ValueError("the authorized amax77 computation window has closed")
    verify_source(source, deployment)
    memory = memory_available()
    disk = disk_available(run_root)
    if memory < deployment["memory_floor_bytes"] or disk < deployment["disk_floor_bytes"]:
        raise ValueError("amax77 memory or disk floor is not met")
    output = run_root / deployment["output"]
    if output.exists():
        raise ValueError("remote output must be new")
    cpus, busy = select_idle_cpus(deployment["workers"])
    os.setpriority(os.PRIO_PROCESS, os.getpid(), 19)
    os.sched_setaffinity(0, set(cpus))

    spec = importlib.util.spec_from_file_location(
        "frozen_novel_guard", source / "tools/guard_research_jobs.py"
    )
    guard_module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = guard_module
    spec.loader.exec_module(guard_module)
    guard_module.HARD_DEADLINE = DEADLINE_UTC
    environment = dict(os.environ)
    environment.update(
        {
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
            "PYTHONPATH": os.pathsep.join(
                [str(source / "src"), str(source), str(source / "vendor")]
            ),
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
        }
    )
    command = [
        sys.executable,
        str(source / deployment["runner"]),
        "--job",
        str(source / deployment["job_file"]),
        "--output",
        str(output),
        "--workers",
        "8",
        "--address-limit-bytes",
        str(deployment["address_limit_bytes_per_child"]),
    ]
    barrier = (
        "import os,signal,sys; os.kill(os.getpid(),signal.SIGSTOP); "
        "os.execvpe(sys.argv[1],sys.argv[1:],os.environ)"
    )
    child = subprocess.Popen(
        [sys.executable, "-c", barrier, *command],
        cwd=run_root,
        env=environment,
        stdin=subprocess.DEVNULL,
        stdout=(run_root / "worker.stdout").open("x"),
        stderr=(run_root / "worker.stderr").open("x"),
        start_new_session=True,
    )
    handshake = time.monotonic() + 5
    while guard_module.identity(child.pid).state != "T":
        if time.monotonic() >= handshake:
            raise RuntimeError("screen child did not enter the registration barrier")
        time.sleep(0.01)
    guard_config = {
        "schema": guard_module.SCHEMA,
        "boot_id": boot_id,
        "xzq_root": str(AUTHORIZED_ROOT),
        "allowed_roots": [str(run_root)],
        "log": str(run_root / "guard-events.jsonl"),
        "jobs": [
            {
                "name": "novel-triple-structural-screen",
                "identity": asdict(guard_module.identity(child.pid)),
            }
        ],
        "stop_at_utc": STOP_UTC,
        "deadline_utc": DEADLINE_UTC,
        "grace_seconds": 5,
        "poll_seconds": 2,
        "memory_floor_bytes": deployment["memory_floor_bytes"],
        "disk_floor_bytes": deployment["disk_floor_bytes"],
    }
    with (run_root / "guard-config.json").open("x") as stream:
        stream.write(json.dumps(guard_config, indent=2) + "\n")
    (run_root / "preflight.json").open("x").write(
        json.dumps(
            {
                "time_utc": datetime.now(UTC).isoformat(),
                "memory_available": memory,
                "disk_available": disk,
                "selected_cpus": cpus,
                "selected_cpu_busy_fraction": busy,
                "excluded_cpus": sorted(EXCLUDED_CPUS),
            },
            indent=2,
        )
        + "\n"
    )

    def on_signal(signum, _frame):
        raise LaunchSignal(f"launcher received signal {signum}")

    for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, on_signal)
    guard = None
    try:
        guard = guard_module.Guard(guard_config)
        guard.tick()
        member = guard.members[child.pid]
        if guard.reason is None and not guard.send(member, signal.SIGCONT):
            raise RuntimeError("registered screen child could not be resumed")
        guard.run()
    except BaseException:
        terminate_owned_session(guard_module, child.pid, run_root)
        try:
            child.wait(timeout=7)
        except subprocess.TimeoutExpired:
            terminate_owned_session(guard_module, child.pid, run_root)
        raise
    returncode = child.wait(timeout=2)
    exit_record = {
        "schema": "connectplay-novel-triple-screen-exit-v1",
        "returncode": returncode,
        "guard_reason": guard.reason,
        "successful": returncode == 0 and guard.reason is None,
        "mathematical_conclusion": returncode == 0 and guard.reason is None,
    }
    (run_root / "exit.json").open("x").write(
        json.dumps(exit_record, indent=2) + "\n"
    )
    print(json.dumps(exit_record), flush=True)
    return 0 if exit_record["successful"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
