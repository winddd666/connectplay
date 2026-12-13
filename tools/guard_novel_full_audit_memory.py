"""Stop one bound amax77 novel-audit supervisor if free memory gets too low."""

import argparse
import ctypes
import json
import os
import platform
import signal
import socket
import time
from datetime import UTC, datetime
from pathlib import Path

AMAX_ROOT = Path("/home/amax/xzq")
EXPECTED_BOOT = "e54ff058-bbb3-49d4-baa4-a5be866519f4"
FLOOR = 128 * 1024**3
HARD_DEADLINE = datetime(2026, 9, 6, 15, 0, tzinfo=UTC).timestamp()


def pidfd_syscall(number, *arguments):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("pidfd fallback requires Linux x86_64")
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
    return pidfd_syscall(434, ctypes.c_int(pid), ctypes.c_uint(0))


def pidfd_signal(fd, signum):
    if hasattr(signal, "pidfd_send_signal"):
        return signal.pidfd_send_signal(fd, signum)
    return pidfd_syscall(
        424, ctypes.c_int(fd), ctypes.c_int(signum), ctypes.c_void_p(0), ctypes.c_uint(0)
    )


def memory_available() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


def start_ticks(pid: int) -> int:
    text = (Path("/proc") / str(pid) / "stat").read_text()
    return int(text[text.rfind(")") + 2 :].split()[19])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pid", type=int)
    parser.add_argument("expected_start_ticks", type=int)
    parser.add_argument("expected_runner")
    parser.add_argument("expected_run_root")
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    script = Path(__file__).resolve()
    log = args.log.resolve()
    if (
        os.getuid() != 1000
        or socket.gethostname().split(".")[0] != "amax"
        or Path("/proc/sys/kernel/random/boot_id").read_text().strip() != EXPECTED_BOOT
        or not script.is_relative_to(AMAX_ROOT)
        or not log.is_relative_to(AMAX_ROOT)
        or log.exists()
        or time.time() >= HARD_DEADLINE
    ):
        raise RuntimeError("memory guard identity, path, or deadline differs")
    target = Path("/proc") / str(args.pid)
    expected = [
        "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12",
        args.expected_runner,
        args.expected_run_root,
    ]
    if start_ticks(args.pid) != args.expected_start_ticks:
        raise RuntimeError("target start token differs")
    argv = [part.decode() for part in (target / "cmdline").read_bytes().split(b"\0") if part]
    if argv != expected or target.stat().st_uid != os.getuid():
        raise RuntimeError("target process identity differs")
    pidfd = pidfd_open(args.pid)
    with log.open("x", buffering=1) as stream:
        stream.write(json.dumps({"time_utc": datetime.now(UTC).isoformat(), "event": "guard_started", "pid": args.pid, "start_ticks": args.expected_start_ticks, "memory_floor_bytes": FLOOR}) + "\n")
        while time.time() < HARD_DEADLINE:
            try:
                if start_ticks(args.pid) != args.expected_start_ticks:
                    break
            except FileNotFoundError:
                break
            available = memory_available()
            if available < FLOOR:
                pidfd_signal(pidfd, signal.SIGTERM)
                stream.write(json.dumps({"time_utc": datetime.now(UTC).isoformat(), "event": "sigterm_sent", "memory_available": available}) + "\n")
                return 0
            time.sleep(2)
        stream.write(json.dumps({"time_utc": datetime.now(UTC).isoformat(), "event": "guard_finished_without_signal", "memory_available": memory_available()}) + "\n")
    os.close(pidfd)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
