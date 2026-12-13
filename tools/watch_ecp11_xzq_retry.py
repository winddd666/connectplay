"""Retry temporary SSH failures while preserving accepted ECP observer checks."""

from datetime import UTC, datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

TRANSPORT_SHA = "4970a6b74ba64b124f38718fac6696da011ba7a0e822bcd9e576753f3ece8cb2"


def retry_transport(function, output, deadline, now=time.time, sleep=time.sleep):
    def call(*args, **kwargs):
        attempt = 0
        while True:
            try:
                return function(*args, **kwargs)
            except (RuntimeError, subprocess.TimeoutExpired) as error:
                if isinstance(error, RuntimeError) and not str(error).startswith(
                    ("read-only SSH failed ", "read-only proc SSH failed ")
                ):
                    raise
                attempt += 1
                path = output / "transport-errors.jsonl"
                with path.open("a" if path.exists() else "x") as stream:
                    stream.write(json.dumps({"observed_utc": datetime.now(UTC).isoformat(),
                        "attempt": attempt, "error_type": type(error).__name__,
                        "error": str(error)[-1600:], "retry_before_utc":
                        datetime.fromtimestamp(deadline, UTC).isoformat()}) + "\n")
                    stream.flush()
                    os.fsync(stream.fileno())
                remaining = deadline - now()
                if remaining <= 0:
                    raise
                sleep(min(15.0, remaining))
                if now() >= deadline:
                    raise
    return call


def main():
    path = Path(__file__).with_name("watch_ecp11_xzq_transport.py")
    if hashlib.sha256(path.read_bytes()).hexdigest() != TRANSPORT_SHA:
        raise ValueError("accepted xzq transport changed")
    spec = importlib.util.spec_from_file_location("ecp_retry_transport", path)
    transport = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(transport)
    if len(sys.argv) < 3 or sys.argv[1] not in transport.SOURCES:
        raise SystemExit("usage: watch_ecp11_xzq_retry.py results|progress OUTPUT [collector arguments]")
    mode = sys.argv.pop(1)
    output = Path(sys.argv[1])
    deadline_text = sys.argv[sys.argv.index("--deadline") + 1]
    deadline = datetime.fromisoformat(deadline_text)
    if deadline.tzinfo is None:
        raise ValueError("retry deadline must be timezone-aware")
    module = transport.collector(mode)
    if deadline.astimezone(UTC) > module.LATEST_DEADLINE:
        raise ValueError("retry deadline exceeds collector authorization")
    name = "poll" if mode == "results" else "poll_remote"
    setattr(module, name, retry_transport(getattr(module, name), output, deadline.timestamp()))

    def stop(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    module.main()


if __name__ == "__main__":
    main()
