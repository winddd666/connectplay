"""Guard explicitly registered research sessions without signalling unrelated processes.

All signals use pidfds after checking UID, start time, session, process group,
and authorized working directory. Logs are append-only. This tool never removes
files, changes services/cgroups, or signals a process group by numeric identifier.
"""

import argparse
import ctypes
import json
import os
import platform
import select
import signal
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = "connectplay-research-guard-v1"
HARD_DEADLINE = "2026-09-06T01:00:00Z"


def _pidfd_syscall(number, *arguments):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("pidfd syscall fallback requires verified Linux x86_64 ABI")
    library = ctypes.CDLL(None, use_errno=True)
    library.syscall.restype = ctypes.c_long
    result = library.syscall(ctypes.c_long(number), *arguments)
    if result < 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))
    return result


def pidfd_open(pid):
    if hasattr(os, "pidfd_open"):
        return os.pidfd_open(pid, 0)
    return _pidfd_syscall(434, ctypes.c_int(pid), ctypes.c_uint(0))


def pidfd_signal(fd, signum):
    if hasattr(signal, "pidfd_send_signal"):
        return signal.pidfd_send_signal(fd, signum)
    return _pidfd_syscall(424, ctypes.c_int(fd), ctypes.c_int(signum),
                          ctypes.c_void_p(0), ctypes.c_uint(0))


def timestamp(text):
    value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("timestamps must include a UTC offset")
    return value.timestamp()


def utc_now():
    return datetime.now(UTC).isoformat()


@dataclass(frozen=True)
class Identity:
    pid: int
    start_ticks: int
    session: int
    pgrp: int
    uid: int
    cwd: str
    state: str

    @property
    def token(self):
        return self.pid, self.start_ticks, self.session, self.pgrp, self.uid


def identity(pid):
    directory = Path("/proc") / str(pid)
    stat = (directory / "stat").read_text()
    fields = stat[stat.rfind(")") + 2:].split()
    uid = directory.stat().st_uid
    cwd = str((directory / "cwd").resolve(strict=True))
    return Identity(pid, int(fields[19]), int(fields[3]), int(fields[2]), uid, cwd, fields[0])


def within(path, roots):
    location = Path(path).resolve(strict=True)
    return any(location.is_relative_to(root) for root in roots)


def available_memory():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


def available_disk(path):
    info = os.statvfs(path)
    return info.f_bavail * info.f_frsize


def boot_id():
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


def live_fd(fd):
    poller = select.poll()
    poller.register(fd, select.POLLIN)
    return not poller.poll(0)


class Guard:
    def __init__(self, config, *, memory_reader=available_memory, disk_reader=None):
        # Fail before touching registered jobs if neither native nor the strictly
        # architecture-bound Linux pidfd syscalls are available.
        probe = pidfd_open(os.getpid())
        try:
            pidfd_signal(probe, 0)
        finally:
            os.close(probe)
        if config.get("schema") != SCHEMA or config.get("boot_id") != boot_id():
            raise ValueError("guard schema or machine boot identity mismatch")
        self.config = config
        self.uid = os.geteuid()
        self.xzq = Path(config["xzq_root"]).resolve(strict=True)
        if "xzq" not in self.xzq.parts:
            raise ValueError("guard requires an explicit xzq root")
        self.roots = [Path(path).resolve(strict=True) for path in config["allowed_roots"]]
        if not self.roots or any(not root.is_relative_to(self.xzq) for root in self.roots):
            raise ValueError("allowed research roots must lie inside xzq")
        if not within(Path.cwd(), self.roots):
            raise ValueError("guard cwd must be an authorized research directory inside xzq")
        self.log_path = Path(config["log"]).resolve()
        if not any(self.log_path.is_relative_to(root) for root in self.roots):
            raise ValueError("guard log must remain in an authorized research directory")
        self.deadline = timestamp(config["deadline_utc"])
        self.stop_at = timestamp(config["stop_at_utc"])
        self.grace = float(config.get("grace_seconds", 10))
        self.poll_seconds = float(config.get("poll_seconds", 30))
        self.floor = int(config.get("memory_floor_bytes", 64 * 1024**3))
        self.disk_floor = int(config.get("disk_floor_bytes", 8 * 1024**3))
        if (self.deadline > timestamp(HARD_DEADLINE) or self.stop_at > self.deadline
                or self.grace < 0 or not 0 < self.poll_seconds <= 30 or self.floor < 0
                or self.disk_floor < 0):
            raise ValueError("invalid or unauthorized guard limits")
        self.memory_reader = memory_reader
        self.disk_reader = ((lambda: available_disk(self.xzq)) if disk_reader is None
                            else disk_reader)
        self.jobs = {}
        self.members = {}
        self.reason = None
        self.kill_at = None
        self.log = self.log_path.open("a", buffering=1)
        self.emit("guard_started", pid=os.getpid(), uid=self.uid, config=config)
        try:
            for spec in config["jobs"]:
                self.register(spec)
        except Exception:
            for member in self.members.values():
                os.close(member["fd"])
            self.log.close()
            raise

    def emit(self, event, **data):
        self.log.write(json.dumps({"time_utc": utc_now(), "event": event, **data},
                                  sort_keys=True) + "\n")

    def eligible(self, info):
        return (info.uid == self.uid and info.pid != os.getpid()
                and info.state not in ("Z", "X") and within(info.cwd, self.roots))

    def register(self, spec):
        expected = Identity(**spec["identity"])
        if expected.pid != expected.session or expected.pid != expected.pgrp:
            raise ValueError("registered root must lead an isolated session and process group")
        if expected.uid != self.uid or not within(expected.cwd, self.roots):
            raise ValueError("registered root belongs to another UID or research directory")
        if expected.pid in self.jobs:
            if self.jobs[expected.pid]["identity"].token != expected.token:
                raise ValueError("cannot replace a registered process identity")
            return
        current = identity(expected.pid)
        if current.token != expected.token or current.cwd != expected.cwd:
            raise ValueError("registered root PID identity changed before guard startup")
        self.jobs[expected.pid] = {"name": spec["name"], "identity": expected}
        self.adopt(current, expected.pid)
        self.emit("job_registered", name=spec["name"], identity=asdict(expected))

    def adopt(self, info, root):
        if info.pid in self.members or not self.eligible(info):
            return
        fd = pidfd_open(info.pid)
        try:
            current = identity(info.pid)
            if current.token != info.token or not self.eligible(current) or not live_fd(fd):
                return
            self.members[info.pid] = {"identity": current, "fd": fd, "root": root,
                                      "term_sent": False, "kill_sent": False}
            fd = None
            self.emit("member_registered", root=root, identity=asdict(current))
            # Priority APIs accept numeric PIDs. Check the pidfd and full identity
            # immediately before and after this same-UID, non-signalling operation.
            self.lower_priority(info.pid)
        finally:
            if fd is not None:
                os.close(fd)

    def checked(self, member):
        if not live_fd(member["fd"]):
            return None
        current = identity(member["identity"].pid)
        if current.token != member["identity"].token or not self.eligible(current):
            return None
        return current

    def lower_priority(self, pid):
        member = self.members[pid]
        try:
            current = self.checked(member)
            if current is None:
                return
            os.setpriority(os.PRIO_PROCESS, pid, 19)
            if self.checked(member) is not None:
                self.emit("priority_set", pid=pid, start_ticks=current.start_ticks, nice=19)
        except (OSError, ValueError) as error:
            self.emit("priority_not_changed", pid=pid, error=str(error))

    def discover(self):
        sessions = set()
        for pid, job in self.jobs.items():
            try:
                current = identity(pid)
                if current.token != job["identity"].token:
                    self.emit("session_discovery_refused_reused_leader", pid=pid)
                    continue
            except OSError:
                pass
            sessions.add(pid)
        # Session authorization survives the leader exiting. Every member gets
        # its own start-time token and pidfd, so an orphan cannot outlive the cutoff.
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            try:
                if entry.stat().st_uid != self.uid:
                    continue
                info = identity(int(entry.name))
                if info.session in sessions:
                    self.adopt(info, info.session)
            except (OSError, ValueError):
                continue

    def send(self, member, signum):
        try:
            current = self.checked(member)
            if current is None:
                self.emit("signal_refused_identity", pid=member["identity"].pid,
                          signal=signum, reason=self.reason)
                return False
            pidfd_signal(member["fd"], signum)
            self.emit("signal_sent", identity=asdict(current), signal=signum, reason=self.reason)
            return True
        except (OSError, ValueError) as error:
            self.emit("signal_failed", pid=member["identity"].pid, signal=signum,
                      reason=self.reason, error=str(error))
            return False

    def tick(self):
        self.discover()
        now = time.time()
        try:
            available = self.memory_reader()
        except (OSError, RuntimeError) as error:
            available = None
            self.emit("memory_read_failed", error=str(error))
        try:
            disk_available = self.disk_reader()
        except OSError as error:
            disk_available = None
            self.emit("disk_read_failed", error=str(error))
        if self.reason is None and (now >= self.stop_at or (
                available is not None and available < self.floor) or (
                disk_available is not None and disk_available < self.disk_floor)):
            self.reason = "deadline_stop" if now >= self.stop_at else "resource_stop"
            self.kill_at = min(self.deadline, now + self.grace)
            self.emit("stop_requested", reason=self.reason, available_bytes=available,
                      disk_available_bytes=disk_available,
                      kill_at_utc=datetime.fromtimestamp(self.kill_at, UTC).isoformat(),
                      mathematical_conclusion=False)
            self.log.flush()
            os.fsync(self.log.fileno())
        alive = 0
        for pid, member in list(self.members.items()):
            if not live_fd(member["fd"]):
                self.emit("member_exited", identity=asdict(member["identity"]))
                os.close(member["fd"])
                del self.members[pid]
                continue
            alive += 1
            if self.reason is not None and not member["term_sent"]:
                member["term_sent"] = self.send(member, signal.SIGTERM)
            if self.kill_at is not None and now >= self.kill_at and not member["kill_sent"]:
                member["kill_sent"] = self.send(member, signal.SIGKILL)
        self.emit("poll", tracked_members=len(self.members), alive=alive,
                  available_bytes=available, disk_available_bytes=disk_available,
                  reason=self.reason)
        return alive

    def run(self, config_path=None):
        try:
            os.setpriority(os.PRIO_PROCESS, os.getpid(), 19)
            while True:
                if config_path is not None and self.reason is None:
                    try:
                        latest = json.loads(config_path.read_text())
                        fixed = {key: value for key, value in latest.items() if key != "jobs"}
                        original = {key: value for key, value in self.config.items()
                                    if key != "jobs"}
                        if fixed != original:
                            raise ValueError("only appending explicitly registered jobs is allowed")
                        for spec in latest["jobs"]:
                            self.register(spec)
                    except (OSError, ValueError, KeyError) as error:
                        self.emit("config_reload_rejected", error=str(error))
                alive = self.tick()
                if not alive:
                    self.emit("guard_finished", reason=self.reason or "jobs_finished")
                    break
                next_event = self.stop_at if self.reason is None else self.kill_at
                delay = min(self.poll_seconds, max(0.05, next_event - time.time()))
                time.sleep(delay)
        finally:
            for member in self.members.values():
                os.close(member["fd"])
            self.log.flush()
            os.fsync(self.log.fileno())
            self.log.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    register = subparsers.add_parser("register")
    register.add_argument("--config", type=Path, required=True)
    register.add_argument("--log", type=Path, required=True)
    register.add_argument("--xzq-root", type=Path, default=Path("/home/amax/xzq"))
    register.add_argument("--allowed-root", type=Path, action="append", required=True)
    register.add_argument("--job", action="append", required=True,
                          help="NAME:PID:EXPECTED_START_TICKS")
    register.add_argument("--stop-at", default="2026-09-06T00:59:00Z")
    register.add_argument("--deadline", default=HARD_DEADLINE)
    register.add_argument("--grace-seconds", type=float, default=10)
    register.add_argument("--poll-seconds", type=float, default=30)
    register.add_argument("--memory-floor-gib", type=float, default=64)
    register.add_argument("--disk-floor-gib", type=float, default=8)
    run = subparsers.add_parser("run")
    run.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "run":
        Guard(json.loads(args.config.read_text())).run(args.config)
        return
    jobs = []
    for value in args.job:
        name, pid, expected_start = value.rsplit(":", 2)
        current = identity(int(pid))
        if current.start_ticks != int(expected_start):
            raise ValueError("root start time differs from explicitly expected identity")
        jobs.append({"name": name, "identity": asdict(current)})
    config = {"schema": SCHEMA, "boot_id": boot_id(), "xzq_root": str(args.xzq_root.resolve()),
              "allowed_roots": [str(path.resolve(strict=True)) for path in args.allowed_root],
              "log": str(args.log.resolve()), "jobs": jobs, "stop_at_utc": args.stop_at,
              "deadline_utc": args.deadline, "grace_seconds": args.grace_seconds,
              "poll_seconds": args.poll_seconds,
              "memory_floor_bytes": int(args.memory_floor_gib * 1024**3),
              "disk_floor_bytes": int(args.disk_floor_gib * 1024**3)}
    with args.config.open("x") as stream:
        stream.write(json.dumps(config, indent=2) + "\n")
    print(json.dumps(config), flush=True)


if __name__ == "__main__":
    main()
