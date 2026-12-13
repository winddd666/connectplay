"""Roll a checkpointed novel-forcing audit to 01:00 on idle amax77 CPUs."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import signal
import socket
import subprocess
import time
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path

AMAX_ROOT = Path("/home/amax/xzq")
BOOT_ID = "e54ff058-bbb3-49d4-baa4-a5be866519f4"
PYTHON = Path(
    "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
)
ASSEMBLED_SHA256 = "66637e5b7eca5af0ad8c10aa03cba5556aaeee420b1408c89a260d8ab6b625ec"
AUDITOR_SHA256 = "ed09a6056a7491f88a8bb80c3f625e8a9ba0567a1ebddbe52e77f62723fa1594"
WORKERS = 8
ADDRESS_LIMIT = 8 * 1024**3
MEMORY_FLOOR = 128 * 1024**3
DISK_FLOOR = 100 * 1024**3
SOFT_STOP = datetime(2026, 9, 6, 16, 59, tzinfo=UTC).timestamp()
HARD_DEADLINE = datetime(2026, 9, 6, 17, 0, tzinfo=UTC).timestamp()

# One SMT sibling from each candidate physical core.  This excludes r9's
# physical cores 0, 2, 3, 4 and the physical cores occupied by the six
# pre-existing training workers at freeze time.
ALLOWED_CPUS = frozenset(
    (39, 42, 43, 44, 45, 59, 60, 63)
)
SMT_SIBLINGS = {cpu: cpu - 32 for cpu in ALLOWED_CPUS}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def available_memory() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


def free_bytes(path: Path) -> int:
    value = os.statvfs(path)
    return value.f_bavail * value.f_frsize


def cpu_counters() -> dict[int, tuple[int, int]]:
    result = {}
    for line in Path("/proc/stat").read_text().splitlines():
        fields = line.split()
        if fields[0].startswith("cpu") and fields[0][3:].isdigit():
            values = list(map(int, fields[1:]))
            result[int(fields[0][3:])] = (sum(values[:8]), values[3] + values[4])
    return result


def select_idle_cpus() -> tuple[list[int], dict[str, float]]:
    before = cpu_counters()
    time.sleep(2)
    after = cpu_counters()
    counters = {
        cpu: 1 - (after[cpu][1] - before[cpu][1]) / max(1, after[cpu][0] - before[cpu][0])
        for cpu in set(ALLOWED_CPUS) | set(SMT_SIBLINGS.values())
        if cpu in before and cpu in after
    }
    affinity = os.sched_getaffinity(0)
    eligible = sorted(
        (
            cpu for cpu in ALLOWED_CPUS
            if cpu in affinity
            and counters.get(cpu, 1.0) <= 0.20
            and counters.get(SMT_SIBLINGS[cpu], 1.0) <= 0.20
        ),
        key=lambda cpu: (counters[cpu], counters[SMT_SIBLINGS[cpu]], cpu),
    )
    if len(eligible) < WORKERS:
        raise RuntimeError("a dedicated physical core or its SMT sibling exceeds 20% busy")
    selected = eligible[:WORKERS]
    return (
        selected,
        {str(cpu): counters[cpu] for cpu in selected},
        {str(SMT_SIBLINGS[cpu]): counters[SMT_SIBLINGS[cpu]] for cpu in selected},
    )


def terminate_group(process: subprocess.Popen, grace: float) -> int:
    if process.poll() is not None:
        return process.returncode
    with suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGTERM)
    try:
        return process.wait(timeout=max(0.1, grace))
    except subprocess.TimeoutExpired:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        return process.wait(timeout=2)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_root", type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1]
    run_root = args.run_root.resolve()
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    if (
        os.getuid() != 1000
        or socket.gethostname().split(".")[0] != "amax"
        or boot != BOOT_ID
        or not PYTHON.is_file()
        or not source.is_relative_to(AMAX_ROOT)
        or not run_root.is_relative_to(AMAX_ROOT)
        or run_root.exists()
        or not run_root.parent.is_dir()
        or available_memory() < MEMORY_FLOOR
        or free_bytes(run_root.parent) < DISK_FLOOR
        or time.time() >= SOFT_STOP
    ):
        raise RuntimeError("amax77 full cold-audit identity, output, or resources differ")
    manifest_path = source / "source-manifest.json"
    source_manifest = json.loads(manifest_path.read_text())
    for relative, expected in source_manifest.items():
        path = (source / relative).resolve(strict=True)
        if not path.is_relative_to(source) or digest(path) != expected:
            raise ValueError(f"frozen cold-audit source differs: {relative}")
    assembled = source / "certificates/defense-novel-structural-forcing-v1/assembled-complete-r1"
    auditor = source / "tools/audit_novel_structural_forcing_rolling_resume.py"
    checkpoint = source / "checkpoint-evidence/rolling-checkpoint.json"
    if (
        digest(assembled / "manifest.json") != ASSEMBLED_SHA256
        or digest(auditor) != AUDITOR_SHA256
        or "checkpoint-evidence/rolling-checkpoint.json" not in source_manifest
        or digest(checkpoint) != source_manifest["checkpoint-evidence/rolling-checkpoint.json"]
    ):
        raise ValueError("assembled proof set or independent auditor differs")
    cpus, busy, sibling_busy = select_idle_cpus()
    run_root.mkdir()
    output = run_root / "rolling-audit-v1"
    preflight = {
        "schema": "connectplay-novel-full-audit-rolling-preflight-v1",
        "time_utc": datetime.now(UTC).isoformat(),
        "boot_id": boot,
        "selected_cpus": cpus,
        "selected_cpu_busy_fraction": busy,
        "excluded_smt_sibling_busy_fraction": sibling_busy,
        "allowed_cpus": sorted(ALLOWED_CPUS),
        "excluded_smt_siblings": sorted(SMT_SIBLINGS.values()),
        "memory_available": available_memory(),
        "disk_available": free_bytes(run_root),
    }
    (run_root / "preflight.json").write_text(json.dumps(preflight, indent=2) + "\n")
    environment = dict(os.environ)
    environment.update({
        "PYTHONPATH": os.pathsep.join([str(source / "src"), str(source), str(source / "vendor")]),
        "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1",
        "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
    })

    def limits() -> None:
        os.setpriority(os.PRIO_PROCESS, 0, 19)
        os.sched_setaffinity(0, set(cpus))
        resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_LIMIT, ADDRESS_LIMIT))

    command = [
        str(PYTHON), str(auditor), str(assembled), str(checkpoint), str(output),
        "--workers", str(WORKERS),
    ]
    stdout = (run_root / "auditor.stdout").open("x")
    stderr = (run_root / "auditor.stderr").open("x")
    try:
        process = subprocess.Popen(
            command, cwd=source, env=environment, stdin=subprocess.DEVNULL,
            stdout=stdout, stderr=stderr, preexec_fn=limits, start_new_session=True,
        )
    finally:
        stdout.close(); stderr.close()
    stop_reason = None

    def on_signal(_signum, _frame) -> None:
        nonlocal stop_reason
        if stop_reason is None:
            stop_reason = "signal"

    for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, on_signal)
    while process.poll() is None:
        now = time.time()
        if stop_reason is None and now >= SOFT_STOP:
            stop_reason = "soft_stop"
        if stop_reason is None and (available_memory() < MEMORY_FLOOR or free_bytes(run_root) < DISK_FLOOR):
            stop_reason = "resource_floor"
        if stop_reason is not None:
            terminate_group(process, min(30, max(0.1, HARD_DEADLINE - now)))
            break
        time.sleep(2)
    returncode = process.wait(timeout=2)
    audit_path = output / "audit.json"
    source_unchanged = all(digest(source / relative) == expected for relative, expected in source_manifest.items())
    summary = {
        "schema": "connectplay-novel-full-audit-rolling-run-v1", "returncode": returncode,
        "stop_reason": stop_reason, "direct_child_reaped": True, "workers": WORKERS,
        "nice": 19, "address_limit_bytes_per_process": ADDRESS_LIMIT,
        "memory_floor_bytes": MEMORY_FLOOR, "disk_floor_bytes": DISK_FLOOR,
        "soft_stop_utc": "2026-09-06T16:59:00Z", "hard_deadline_utc": "2026-09-06T17:00:00Z",
        "selected_cpus": cpus, "selected_cpu_busy_fraction": busy,
        "excluded_smt_sibling_busy_fraction": sibling_busy,
        "allowed_cpus": sorted(ALLOWED_CPUS),
        "excluded_smt_siblings": sorted(SMT_SIBLINGS.values()),
        "assembled_manifest_sha256": digest(assembled / "manifest.json"),
        "auditor_sha256": digest(auditor), "checkpoint_sha256": digest(checkpoint),
        "audit_sha256": digest(audit_path) if audit_path.is_file() else None,
        "source_manifest_sha256": digest(manifest_path), "source_unchanged": source_unchanged,
        "successful": returncode == 0 and stop_reason is None and source_unchanged,
    }
    (run_root / "run-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary), flush=True)
    return 0 if summary["successful"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
