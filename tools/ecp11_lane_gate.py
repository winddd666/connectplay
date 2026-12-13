"""Self-register one ECP11 lane before replacing this process with the solver."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
from pathlib import Path

PYTHON = Path(
    "/home/amax/.local/share/uv/python/"
    "cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
)
PYTHON_SHA256 = "d778d0b551287fb5f06c4464f78b616c086f8d42e94d8cfc209b12324cf937a1"


def start_ticks(pid: int) -> int:
    return int(Path(f"/proc/{pid}/stat").read_text().split()[21])


def write_new(path: Path, value: object) -> None:
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registration", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--lane", type=int, required=True)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    binary = args.binary.resolve(strict=True)
    registration = args.registration.absolute()
    pid = os.getpid()
    soft_as, hard_as = resource.getrlimit(resource.RLIMIT_AS)
    if (
        Path.cwd().resolve() != root
        or registration.parent.resolve() != Path(
            "/home/amax/xzq/connectplay-ecp11-pairing128-run-r2"
        )
        or binary != root / "pairing-dfpn128-static"
        or os.getpgrp() != pid
        or os.sched_getaffinity(0) != {args.cpu}
        or os.getpriority(os.PRIO_PROCESS, 0) != 19
        or soft_as != hard_as
        or soft_as != 192 * 1024**3
        or Path(f"/proc/{pid}/exe").resolve() != PYTHON.resolve()
        or hashlib.sha256(PYTHON.read_bytes()).hexdigest() != PYTHON_SHA256
    ):
        raise RuntimeError("ECP11 lane scheduling or path guard failed")
    write_new(
        registration,
        {
            "schema": "connectplay-ecp11-lane-registration-v1",
            "pid": pid,
            "pgid": pid,
            "start_ticks": start_ticks(pid),
            "root": str(root),
            "binary": str(binary),
            "expected_cmdline": [str(binary)],
            "lane": args.lane,
            "cpu": args.cpu,
            "seed": args.seed,
            "nice": 19,
            "address_limit": soft_as,
        },
    )
    os.execve(binary, [str(binary)], os.environ)


if __name__ == "__main__":
    main()
