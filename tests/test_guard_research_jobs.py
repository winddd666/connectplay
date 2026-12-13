"""Guard simulations use only freshly created, isolated local child processes."""

import json
import os
import signal
import subprocess
import sys
from dataclasses import asdict
from datetime import UTC, datetime, timedelta

import pytest

from tools import guard_research_jobs
from tools.guard_research_jobs import (
    SCHEMA,
    Guard,
    boot_id,
    identity,
    live_fd,
    pidfd_open,
    pidfd_signal,
)


def config(root, process, **overrides):
    now = datetime.now(UTC)
    return {"schema": SCHEMA, "boot_id": boot_id(), "xzq_root": str(root.parent),
            "allowed_roots": [str(root)], "log": str(root / "guard.jsonl"),
            "jobs": [{"name": "own-test", "identity": asdict(identity(process.pid))}],
            "stop_at_utc": (now + timedelta(seconds=0.15)).isoformat(),
            "deadline_utc": (now + timedelta(seconds=1)).isoformat(),
            "poll_seconds": 0.025, "grace_seconds": 0.05,
            "memory_floor_bytes": 64, "disk_floor_bytes": 8, **overrides}


@pytest.fixture
def research_root(tmp_path, monkeypatch):
    root = tmp_path / "xzq" / "own-research"
    root.mkdir(parents=True)
    monkeypatch.chdir(root)
    simulated_limit = (datetime.now(UTC) + timedelta(minutes=5)).isoformat()
    monkeypatch.setattr(guard_research_jobs, "HARD_DEADLINE", simulated_limit)
    return root


def stop_own(process):
    if process.poll() is None:
        fd = pidfd_open(process.pid)
        try:
            pidfd_signal(fd, signal.SIGKILL)
            process.wait(timeout=3)
        finally:
            os.close(fd)


def test_wrong_starttime_does_not_touch_process(research_root):
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"],
                               start_new_session=True)
    try:
        spec = config(research_root, process)
        spec["jobs"][0]["identity"]["start_ticks"] += 1
        with pytest.raises(ValueError, match="identity changed"):
            Guard(spec)
        assert process.poll() is None
    finally:
        stop_own(process)


def test_deadline_stops_orphan_session_member_and_releases_pidfds(research_root):
    code = ("import subprocess,sys,time; "
            "p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)']); "
            "print(p.pid,flush=True); time.sleep(0.08)")
    process = subprocess.Popen([sys.executable, "-c", code], start_new_session=True,
                               stdout=subprocess.PIPE, text=True)
    child_fd = None
    try:
        child = int(process.stdout.readline())
        child_fd = pidfd_open(child)
        guard = Guard(config(research_root, process), memory_reader=lambda: 1000,
                      disk_reader=lambda: 1000)
        process.wait(timeout=2)
        guard.run()
        assert not live_fd(child_fd)
        assert not guard.members
        lines = (research_root / "guard.jsonl").read_text().splitlines()
        events = [json.loads(line) for line in lines]
        assert any(event["event"] == "signal_sent" and event["identity"]["pid"] == child
                   for event in events)
        assert any(event.get("reason") == "deadline_stop" for event in events)
    finally:
        if child_fd is not None:
            if live_fd(child_fd):
                pidfd_signal(child_fd, signal.SIGKILL)
            os.close(child_fd)
        stop_own(process)


@pytest.mark.parametrize("resource", ["memory", "disk"])
def test_resource_floor_stops_only_owned_session(research_root, resource):
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"],
                               start_new_session=True)
    unrelated = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"],
                                 start_new_session=True)
    try:
        guard = Guard(config(research_root, process),
                      memory_reader=lambda: 0 if resource == "memory" else 1000,
                      disk_reader=lambda: 0 if resource == "disk" else 1000)
        guard.run()
        process.wait(timeout=2)
        assert unrelated.poll() is None
        assert guard.reason == "resource_stop"
    finally:
        stop_own(process)
        stop_own(unrelated)


def test_ctypes_pidfd_fallback_uses_fd_not_numeric_pid(monkeypatch):
    monkeypatch.delattr(os, "pidfd_open", raising=False)
    monkeypatch.delattr(signal, "pidfd_send_signal", raising=False)
    fd = pidfd_open(os.getpid())
    try:
        pidfd_signal(fd, 0)
        assert live_fd(fd)
    finally:
        os.close(fd)
