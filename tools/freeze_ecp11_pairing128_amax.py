"""Freeze the reviewable ECP11 amax77 deployment without remote mutation."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path

from connectplay.pairing_residual128 import raw_targets_sha256
from connectplay.strip_edge_coupled import (
    edge_coupled_pair_targets,
    verify_edge_coupled_pair_coverage,
)

ROOT = Path(__file__).resolve().parents[1]
REMOTE_ROOT = Path("/home/amax/xzq/connectplay-ecp11-pairing128-r2")
REMOTE_RUN_ROOT = Path("/home/amax/xzq/connectplay-ecp11-pairing128-run-r2")

FILES = {
    "pairing-dfpn128-static": (
        "certificates/defense-strip-edge-coupled-v1/build-pairing128-v1/"
        "pairing-dfpn128-static"
    ),
    "pairing_residual128.py": "src/connectplay/pairing_residual128.py",
    "run_guarded.py": "tools/run_ecp11_pairing128_amax_guarded.py",
    "guard_ecp11_pairing128_amax.py": "tools/guard_ecp11_pairing128_amax.py",
    "ecp11_lane_gate.py": "tools/ecp11_lane_gate.py",
    "local_game_pairing_dfpn128.cpp": "tools/local_game_pairing_dfpn128.cpp",
    "residual_pairing128.hpp": "tools/residual_pairing128.hpp",
    "pairing128-acceptance-v2.json": (
        "certificates/defense-strip-edge-coupled-v1/"
        "pairing128-acceptance-v2.json"
    ),
    "width11-paired1447-containment-screen-v1.json": (
        "certificates/defense-strip-edge-coupled-v1/"
        "width11-paired1447-containment-screen-v1.json"
    ),
    "width11-forcing-screen-v2.json": (
        "certificates/defense-strip-edge-coupled-v1/"
        "width11-forcing-screen-v2.json"
    ),
    "width11-pairing128-prototype-v1.json": (
        "certificates/defense-strip-edge-coupled-v1/"
        "width11-pairing128-prototype-v1.json"
    ),
    "width11-pairing128-prototype-audit-v2.json": (
        "certificates/defense-strip-edge-coupled-v1/"
        "width11-pairing128-prototype-audit-v2.json"
    ),
    "width11-prototype-scheduling-deviation-v1.json": (
        "certificates/defense-strip-edge-coupled-v1/"
        "width11-prototype-scheduling-deviation-v1.json"
    ),
    "final1447-sealed-manifest.json": (
        "certificates/defense-paired-safe-transport-v1/"
        "raw1410-fresh-exact24-v1/sealed-collection-final1447-r1/manifest.json"
    ),
    "strip_edge_coupled.py": "src/connectplay/strip_edge_coupled.py",
}

LAUNCH = """#!/bin/bash
set -euo pipefail
root=/home/amax/xzq/connectplay-ecp11-pairing128-r2
run_root=/home/amax/xzq/connectplay-ecp11-pairing128-run-r2
python=/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12
export PYTHONDONTWRITEBYTECODE=1
test "$(hostname)" = amax
test "$(cat /proc/sys/kernel/random/boot_id)" = e54ff058-bbb3-49d4-baa4-a5be866519f4
test "$(id -u)" = 1000
test "$PWD" = "$root"
test ! -e "$run_root"
/usr/bin/mkdir "$run_root"
/usr/bin/taskset -c 0 /usr/bin/nice -n 19 "$python" \
  "$root/guard_ecp11_pairing128_amax.py" --daemonize
for unused in $(seq 1 100); do
  test -s "$run_root/guardian-ready.json" && break
  sleep 0.1
done
test -s "$run_root/guardian-ready.json"
exec /usr/bin/taskset -c 6 /usr/bin/nice -n 19 "$python" \
  "$root/run_guarded.py"
"""

README = """# Frozen ECP11 amax77 deployment r1

This directory is a byte-bound, review-only deployment for four ECP11 lanes.
It has not been copied to or launched on amax77.  The response cell is 22x4
(88 cells); each lane uses one physical CPU, nice 19, a 192 GiB address-space
cap, one billion states, and pairing_nodes=32.  The independent PPID1 guardian
registers each lane by PID and /proc start_ticks, enforces memory/disk/SMT
guards, starts deadline shutdown at 22:07:55Z, and sends final SIGKILL no later
than 22:08:00Z.

After independent review, the only intended launch command is:

    cd /home/amax/xzq/connectplay-ecp11-pairing128-r2 && \
      exec /usr/bin/taskset -c 6 /usr/bin/nice -n 19 /bin/bash ./run_guarded.sh

Unknown, interrupted, or oversized watcher results are inconclusive.  A safe
or unsafe result counts only after exact raw-target identity checking and the
frozen Python-int certificate replay.
"""


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path: Path, data: bytes) -> None:
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.absolute()
    if output.exists():
        parser.error("output must be new")
    output.mkdir(parents=True)
    for target, source in FILES.items():
        source_path = ROOT / source
        if not source_path.is_file():
            raise ValueError(f"missing deployment input: {source}")
        shutil.copyfile(source_path, output / target)
    os.chmod(output / "pairing-dfpn128-static", 0o755)
    targets = list(edge_coupled_pair_targets(11))
    coverage = verify_edge_coupled_pair_coverage(11)
    config = {
        "schema": "connectplay-ecp11-pairing128-amax-deployment-config-r1",
        "remote_root": str(REMOTE_ROOT),
        "remote_run_root": str(REMOTE_RUN_ROOT),
        "expected_host": "amax",
        "expected_uid": 1000,
        "expected_boot_id": "e54ff058-bbb3-49d4-baa4-a5be866519f4",
        "python": (
            "/home/amax/.local/share/uv/python/"
            "cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
        ),
        "python_sha256": (
            "d778d0b551287fb5f06c4464f78b616c086f8d42e94d8cfc209b12324cf937a1"
        ),
        "width": 11,
        "size": 88,
        "period": [22, 4],
        "targets": targets,
        "raw_targets_sha256": raw_targets_sha256(targets),
        "coverage": coverage,
        "physical_cpus": [2, 3, 4, 15],
        "sibling_cpus": [34, 35, 36, 47],
        "order_seeds": [0, 1, 8, 2**64 - 1],
        "pairing_nodes": 32,
        "max_states": 1_000_000_000,
        "address_limit_per_lane": 192 * 1024**3,
        "initial_memory_required": 896 * 1024**3,
        "global_memory_floor": 128 * 1024**3,
        "disk_floor": 100 * 1024**3,
        "controller_cpu": 6,
        "guardian_cpu": 0,
        "soft_stop_utc": "2026-09-06T22:07:00Z",
        "guardian_term_cutoff_utc": "2026-09-06T22:07:55Z",
        "hard_stop_utc": "2026-09-06T22:08:00Z",
        "paired_final1447_library_sha256": (
            "e0c2246c33c33642bf04e28d3fba298c4ce3e1517cea51d29998a6933b0a9ba7"
        ),
        "paired_final1447_sealed_manifest_sha256": (
            "84107e195a17b1c9c0c2b97edfd0fd6e5ac3f61e98b5ef98b64e322761a195f2"
        ),
        "paired1447_screen_sha256": (
            "c8e160efe3c56f88c03b393610accc778f443f2a2b4d76dc1643593ac492b79f"
        ),
        "backend_acceptance_sha256": (
            "1622f9283c15aeef288b0f0f626aca7f482769df84f00e2561b3cfdbf4834ea1"
        ),
        "prototype_audit_sha256": (
            "742b5178d470905455eaac20822c77ef664098dacdc42e1b5458305958d89e2e"
        ),
    }
    write_new(
        output / "config.json",
        (json.dumps(config, indent=2, sort_keys=True) + "\n").encode(),
    )
    write_new(output / "run_guarded.sh", LAUNCH.encode())
    os.chmod(output / "run_guarded.sh", 0o755)
    write_new(output / "README.md", README.encode())
    files = {
        str(path.relative_to(output)): digest(path)
        for path in sorted(output.iterdir())
        if path.is_file()
    }
    manifest = {
        "schema": "connectplay-ecp11-pairing128-amax-deployment-manifest-r1",
        "remote_root": str(REMOTE_ROOT),
        "remote_run_root": str(REMOTE_RUN_ROOT),
        "files": files,
        "boundary": "Frozen locally for review; no remote copy or launch performed.",
    }
    write_new(
        output / "manifest.json",
        (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode(),
    )
    print(json.dumps({"manifest_sha256": digest(output / "manifest.json")}))


if __name__ == "__main__":
    main()
