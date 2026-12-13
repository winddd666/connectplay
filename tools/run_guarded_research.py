"""Launch one isolated research session under the frozen pidfd guard.

CPU/GPU work and monitoring finish before the user's absolute cutoff. Only an
explicitly selected idle GPU may be used, with all temporary files inside xzq.
"""

import argparse
import importlib.util
import json
import os
import resource
import signal
import subprocess
import sys
import time
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

HARD_STOP = datetime(2026, 9, 6, 0, 59, tzinfo=UTC).timestamp()
HARD_DEADLINE = datetime(2026, 9, 6, 1, tzinfo=UTC).timestamp()


def write_new(path, value):
    with path.open("x") as stream:
        stream.write(json.dumps(value, indent=2) + "\n")


def gpu_state(uuid):
    output = subprocess.run([
        "nvidia-smi", "--id=" + uuid,
        "--query-gpu=uuid,name,memory.free,memory.total,utilization.gpu",
        "--format=csv,noheader,nounits"], check=True, capture_output=True,
        text=True, timeout=5).stdout.strip().splitlines()
    if len(output) != 1:
        raise ValueError("selected GPU did not resolve uniquely")
    fields = [item.strip() for item in output[0].split(",")]
    if fields[0] != uuid:
        raise ValueError("GPU UUID differs from the explicitly selected device")
    applications = subprocess.run([
        "nvidia-smi", "--query-compute-apps=gpu_uuid,pid,used_gpu_memory",
        "--format=csv,noheader,nounits"], check=True, capture_output=True,
        text=True, timeout=5).stdout.splitlines()
    pids = []
    for line in applications:
        values = [item.strip() for item in line.split(",")]
        if values and values[0] == uuid:
            pids.append(int(values[1]))
    return {"uuid": uuid, "name": fields[1], "free_bytes": int(fields[2]) * 1024**2,
            "total_bytes": int(fields[3]) * 1024**2, "utilization": int(fields[4]),
            "processes": pids}


def cpu_counters():
    values = {}
    for line in Path("/proc/stat").read_text().splitlines():
        parts = line.split()
        if parts[0].startswith("cpu") and parts[0][3:].isdigit():
            counts = list(map(int, parts[1:]))
            values[int(parts[0][3:])] = (sum(counts[:8]), counts[3] + counts[4])
    return values


def select_cpus(count):
    before = cpu_counters()
    time.sleep(0.25)
    after = cpu_counters()
    available = os.sched_getaffinity(0)
    busy = {cpu: 1 - (after[cpu][1] - before[cpu][1]) /
            max(1, after[cpu][0] - before[cpu][0]) for cpu in available}
    eligible = sorted((cpu for cpu in available if busy[cpu] <= 0.2),
                      key=lambda cpu: (busy[cpu], cpu))
    if len(eligible) < count:
        raise ValueError("insufficient currently idle CPUs for this batch")
    return eligible[:count], {str(cpu): busy[cpu] for cpu in eligible[:count]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    root = Path(config["root"]).resolve(strict=True)
    if root != Path.cwd() or not root.is_relative_to("/home/amax/xzq"):
        raise ValueError("research launcher must run in its own xzq directory")
    duration = float(config["max_seconds"])
    if duration <= 15 or time.time() >= HARD_STOP - 15:
        raise ValueError("insufficient authorized runtime")
    spec = importlib.util.spec_from_file_location("frozen_research_guard", root / "guard.py")
    guard_module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = guard_module
    spec.loader.exec_module(guard_module)
    initial_memory = guard_module.available_memory()
    initial_disk = guard_module.available_disk(root)
    if initial_memory < 64 * 1024**3 or initial_disk < 8 * 1024**3:
        raise ValueError("insufficient spare memory or disk space")
    uuid = config.get("gpu_uuid")
    initial_gpu = gpu_state(uuid) if uuid else None
    gpu_floor = int(config.get("gpu_free_floor_gib", 64) * 1024**3)
    if initial_gpu and (initial_gpu["processes"] or initial_gpu["utilization"] > 5
                        or initial_gpu["free_bytes"] < gpu_floor):
        raise ValueError("selected GPU is occupied or has insufficient spare memory")
    os.nice(19)
    cpus, busy = select_cpus(int(config.get("cpu_count", 1)))
    os.sched_setaffinity(0, set(cpus))
    if config.get("virtual_memory_gib") is not None:
        limit = int(config["virtual_memory_gib"] * 1024**3)
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    for name in ("tmp", "cache", "torch-cache", "cuda-cache", "triton-cache", "logs"):
        (root / name).mkdir(exist_ok=True)
    env = dict(os.environ)
    env.update(config.get("environment", {}))
    env.update({"CUDA_VISIBLE_DEVICES": uuid or "", "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONNOUSERSITE": "1", "TMPDIR": str(root / "tmp"),
                "TMP": str(root / "tmp"), "TEMP": str(root / "tmp"),
                "XDG_CACHE_HOME": str(root / "cache"), "TORCH_HOME": str(root / "torch-cache"),
                "CUDA_CACHE_PATH": str(root / "cuda-cache"),
                "TRITON_CACHE_DIR": str(root / "triton-cache"),
                "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                "NUMEXPR_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1"})
    started_wall = time.time()
    started = time.monotonic()
    stop_at = min(HARD_STOP, started_wall + duration - 10)
    deadline = min(HARD_DEADLINE, started_wall + duration)
    write_new(root / "preflight.json", {
        "utc": datetime.now(UTC).isoformat(), "memory_available": initial_memory,
        "disk_available": initial_disk, "gpu": initial_gpu, "cpu_affinity": cpus,
        "cpu_busy_fraction": busy, "stop_at": stop_at, "deadline": deadline})
    with ((root / "logs/worker.stdout").open("x") as stdout,
          (root / "logs/worker.stderr").open("x") as stderr):
        barrier = ("import os,signal,sys; os.kill(os.getpid(),signal.SIGSTOP); "
                   "os.execvpe(sys.argv[1],sys.argv[1:],os.environ)")
        child = subprocess.Popen([sys.executable, "-c", barrier, *config["command"]],
                                 cwd=root, env=env,
                                 stdout=stdout, stderr=stderr, stdin=subprocess.DEVNULL,
                                 start_new_session=True)
    handshake = time.monotonic() + 5
    while guard_module.identity(child.pid).state != "T":
        if time.monotonic() >= handshake:
            raise RuntimeError("research child did not enter its registration barrier")
        time.sleep(0.01)
    guard_config = {"schema": guard_module.SCHEMA, "boot_id": guard_module.boot_id(),
                    "xzq_root": "/home/amax/xzq", "allowed_roots": [str(root)],
                    "log": str(root / "guard-events.jsonl"),
                    "jobs": [{"name": config["name"],
                              "identity": asdict(guard_module.identity(child.pid))}],
                    "stop_at_utc": datetime.fromtimestamp(stop_at, UTC).isoformat(),
                    "deadline_utc": datetime.fromtimestamp(deadline, UTC).isoformat(),
                    "grace_seconds": 5, "poll_seconds": 2,
                    "memory_floor_bytes": 64 * 1024**3, "disk_floor_bytes": 8 * 1024**3}
    write_new(root / "guard-config.json", guard_config)

    class ResourceGuard(guard_module.Guard):
        def tick(self):
            if uuid and self.reason is None:
                self.discover()
                try:
                    state = gpu_state(uuid)
                    foreign = [pid for pid in state["processes"] if pid not in self.members]
                    if foreign or state["free_bytes"] < gpu_floor:
                        self.reason = "gpu_resource_stop"
                        self.kill_at = min(self.deadline, time.time() + self.grace)
                        self.emit("gpu_stop_requested", gpu=state, foreign_pids=foreign,
                                  mathematical_conclusion=False)
                except (OSError, ValueError, subprocess.SubprocessError) as error:
                    self.reason = "gpu_monitor_failure"
                    self.kill_at = min(self.deadline, time.time() + self.grace)
                    self.emit("gpu_monitor_failed", error=str(error),
                              mathematical_conclusion=False)
            return super().tick()

    try:
        guard = ResourceGuard(guard_config)
        guard.tick()
        if guard.reason is None and not guard.send(guard.members[child.pid], signal.SIGCONT):
            raise RuntimeError("registered research child could not be resumed")
        guard.run()
    except BaseException:
        # The direct child has not been reaped, so its session identifier cannot
        # be recycled. Still open/check individual pidfds; never signal a group.
        for signum in (signal.SIGTERM, signal.SIGKILL):
            for directory in Path("/proc").iterdir():
                if not directory.name.isdigit():
                    continue
                fd = None
                try:
                    info = guard_module.identity(int(directory.name))
                    if (info.session != child.pid or info.uid != os.geteuid()
                            or not Path(info.cwd).is_relative_to(root)):
                        continue
                    fd = guard_module.pidfd_open(info.pid)
                    current = guard_module.identity(info.pid)
                    if current.token == info.token and guard_module.live_fd(fd):
                        guard_module.pidfd_signal(fd, signum)
                except (OSError, ValueError):
                    pass
                finally:
                    if fd is not None:
                        os.close(fd)
            if signum == signal.SIGTERM:
                time.sleep(1)
        child.wait(timeout=2)
        raise
    returncode = child.wait(timeout=2)
    result = {"reason": guard.reason or "completed", "exit_code": returncode,
              "seconds": time.monotonic() - started,
              "successful": guard.reason is None and returncode == 0,
              "session": child.pid, "remaining_members": len(guard.members)}
    write_new(root / "exit.json", result)
    print(json.dumps(result), flush=True)
    return 0 if result["successful"] else 1


if __name__ == "__main__":
    sys.exit(main())
