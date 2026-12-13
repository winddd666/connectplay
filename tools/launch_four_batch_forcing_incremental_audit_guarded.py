"""Launch the cold replay of a completed incremental screen on amax77."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import subprocess
import time
from pathlib import Path

from tools.launch_four_batch_forcing_incremental_guarded import (
    ADDRESS_LIMIT,
    AMAX_ROOT,
    BOOT_ID,
    DISK_FLOOR,
    MEMORY_FLOOR,
    PYTHON,
    RUN,
    SOFT_STOP,
    SOURCE,
    available_memory,
    free_bytes,
    select_idle_pairs,
    source_verified,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--job-sha256", required=True)
    args = parser.parse_args()
    screen = RUN / "screen-v1"
    output = RUN / "independent-audit-v1"
    if (
        os.getuid() != 1000
        or Path("/proc/sys/kernel/random/boot_id").read_text().strip() != BOOT_ID
        or not SOURCE.is_dir()
        or not PYTHON.is_file()
        or not (screen / "summary.json").is_file()
        or output.exists()
        or available_memory() < MEMORY_FLOOR
        or free_bytes(AMAX_ROOT) < DISK_FLOOR
        or time.time() >= SOFT_STOP
    ):
        raise RuntimeError("amax77 screen-audit identity, output, resources, or time differ")
    files = source_verified(args.source_manifest_sha256)
    job = SOURCE / "prepared/job.json.gz"
    if hashlib.sha256(job.read_bytes()).hexdigest() != args.job_sha256:
        raise ValueError("frozen incremental job differs")
    cpus, siblings, busy, conflicts = select_idle_pairs()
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
        ",".join(map(str, cpus)),
        str(PYTHON),
        str(SOURCE / "tools/audit_four_batch_forcing_incremental_screen.py"),
        str(job),
        str(screen),
        str(output),
        "--job-sha256",
        args.job_sha256,
        "--workers",
        str(len(cpus)),
    ]

    def limit_address_space() -> None:
        resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_LIMIT, ADDRESS_LIMIT))

    log = (RUN / "audit.log").open("xb")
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
        "schema": "connectplay-four-batch-incremental-audit-launch-v1",
        "pid": process.pid,
        "command": command,
        "cpus": list(cpus),
        "physical_siblings_checked": list(siblings),
        "sampled_busy_fraction": {str(key): value for key, value in busy.items()},
        "restricted_affinity_conflicts": conflicts,
        "nice": 19,
        "address_limit_bytes": ADDRESS_LIMIT,
        "memory_available_bytes": available_memory(),
        "disk_free_bytes": free_bytes(AMAX_ROOT),
        "source_files_verified": files,
        "source_manifest_sha256": args.source_manifest_sha256,
        "job_sha256": args.job_sha256,
        "soft_stop_utc": "2026-09-06T14:59:00Z",
        "hard_stop_utc": "2026-09-06T15:00:00Z",
    }
    (RUN / "audit-launch.json").write_text(json.dumps(launch, indent=2) + "\n")
    print(json.dumps(launch))


if __name__ == "__main__":
    main()
