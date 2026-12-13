"""Audit the frozen ECP11 amax77 deployment and its independent guardian."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path

from connectplay.immutable_records import write_record
from connectplay.pairing_residual128 import raw_targets_sha256
from connectplay.strip_edge_coupled import (
    edge_coupled_pair_targets,
    verify_edge_coupled_pair_coverage,
)

ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("deployment", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    deployment = args.deployment.resolve(strict=True)
    manifest_path = deployment / "manifest.json"
    if digest(manifest_path) != args.manifest_sha256:
        raise ValueError("deployment manifest hash differs")
    manifest = json.loads(manifest_path.read_text())
    expected_files = manifest["files"]
    actual_files = {
        path.name: digest(path)
        for path in deployment.iterdir()
        if path.is_file() and path.name != "manifest.json"
    }
    actual_entries = {
        str(path.relative_to(deployment)) for path in deployment.rglob("*")
    }
    config = json.loads((deployment / "config.json").read_text())
    acceptance = json.loads(
        (deployment / "pairing128-acceptance-v2.json").read_text()
    )
    screen = json.loads(
        (deployment / "width11-paired1447-containment-screen-v1.json").read_text()
    )
    prototype = json.loads(
        (deployment / "width11-pairing128-prototype-audit-v2.json").read_text()
    )
    guardian_text = (deployment / "guard_ecp11_pairing128_amax.py").read_text()
    controller_text = (deployment / "run_guarded.py").read_text()
    gate_text = (deployment / "ecp11_lane_gate.py").read_text()
    launch_text = (deployment / "run_guarded.sh").read_text()
    shell_check = subprocess.run(
        ["/bin/bash", "-n", str(deployment / "run_guarded.sh")],
        check=False,
        capture_output=True,
    )
    targets = list(edge_coupled_pair_targets(11))
    checks = {
        "manifest_exact_files": expected_files == actual_files,
        "no_extra_files_or_directories": actual_entries
        == {*expected_files, "manifest.json"},
        "remote_roots": (
            manifest["remote_root"]
            == config["remote_root"]
            == "/home/amax/xzq/connectplay-ecp11-pairing128-r2"
            and manifest["remote_run_root"]
            == config["remote_run_root"]
            == "/home/amax/xzq/connectplay-ecp11-pairing128-run-r2"
        ),
        "target_identity": (
            config["size"] == 88
            and config["targets"] == targets
            and config["raw_targets_sha256"] == raw_targets_sha256(targets)
            and config["coverage"]
            == json.loads(json.dumps(verify_edge_coupled_pair_coverage(11)))
        ),
        "backend_acceptance": (
            digest(deployment / "pairing128-acceptance-v2.json")
            == config["backend_acceptance_sha256"]
            == "1622f9283c15aeef288b0f0f626aca7f482769df84f00e2561b3cfdbf4834ea1"
            and acceptance["accepted"] is True
            and acceptance["tamper_rejections"][
                "one_bit_target_mask_mutation"
            ]
            is True
        ),
        "prototype_boundary": (
            digest(deployment / "width11-pairing128-prototype-audit-v2.json")
            == config["prototype_audit_sha256"]
            and prototype["verified"] is True
            and prototype["status"] == "unknown_memory_limit"
            and prototype["proof_checked"] is False
        ),
        "paired1447_gate": (
            digest(deployment / "width11-paired1447-containment-screen-v1.json")
            == config["paired1447_screen_sha256"]
            and screen["combined_types"] == 1447
            and screen["incremental_cycle10_through_17_types"] == 8
            and screen["status"] == "no_direct_containment"
            and screen["hit"] is None
            and screen["full1447_library_sha256"]
            == config["paired_final1447_library_sha256"]
        ),
        "paired1447_manifest": (
            digest(deployment / "final1447-sealed-manifest.json")
            == config["paired_final1447_sealed_manifest_sha256"]
            == "84107e195a17b1c9c0c2b97edfd0fd6e5ac3f61e98b5ef98b64e322761a195f2"
        ),
        "resources": (
            config["physical_cpus"] == [2, 3, 4, 15]
            and config["sibling_cpus"] == [34, 35, 36, 47]
            and config["order_seeds"] == [0, 1, 8, 2**64 - 1]
            and config["address_limit_per_lane"] == 192 * 1024**3
            and config["initial_memory_required"] == 896 * 1024**3
            and config["global_memory_floor"] == 128 * 1024**3
            and config["disk_floor"] == 100 * 1024**3
            and config["max_states"] == 1_000_000_000
            and config["controller_cpu"] == 6
            and config["guardian_cpu"] == 0
            and config["python"]
            == "/home/amax/.local/share/uv/python/"
            "cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
            and config["python_sha256"]
            == "d778d0b551287fb5f06c4464f78b616c086f8d42e94d8cfc209b12324cf937a1"
        ),
        "guardian_identity_and_deadline": all(
            token in guardian_text
            for token in (
                "os.getppid() != 1",
                "EXPECTED_UID = 1000",
                'EXPECTED_HOST = "amax"',
                "EXPECTED_BOOT_ID",
                "DEADLINE_TERM_CUTOFF = HARD_STOP - 5",
                "start_ticks",
                "exact_live(row)",
                "os.killpg",
                "kill_exact(row, \"hard_deadline\")",
            )
        )
        and "pkill" not in guardian_text,
        "guardian_liveness_in_controller": (
            controller_text.count("verify_guardian_ready()") >= 2
            and 'stop_reason or "guardian_liveness_failed"' in controller_text
            and "raw_targets_sha256(targets)" in controller_text
        ),
        "lane_self_registration": (
            'with path.open("x")' in gate_text
            and gate_text.index("write_new(") < gate_text.index("os.execve(")
            and "start_ticks(pid)" in gate_text
            and "os.getpgrp() != pid" in gate_text
        ),
        "launcher": (
            shell_check.returncode == 0
            and launch_text.count("/usr/bin/nice -n 19") == 2
            and "/usr/bin/taskset -c 0" in launch_text
            and "/usr/bin/taskset -c 6" in launch_text
            and launch_text.count(
                "/home/amax/.local/share/uv/python/"
                "cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
            )
            == 1
            and "export PYTHONDONTWRITEBYTECODE=1" in launch_text
            and "test ! -e \"$run_root\"" in launch_text
            and not any(token in launch_text for token in ("rm ", "pkill", "killall"))
        ),
        "binary": (
            (deployment / "pairing-dfpn128-static").read_bytes()[:4]
            == b"\x7fELF"
            and os.access(deployment / "pairing-dfpn128-static", os.X_OK)
        ),
    }
    if not all(checks.values()):
        raise ValueError(f"ECP11 deployment audit failed: {checks}")
    report = {
        "schema": "connectplay-ecp11-pairing128-amax-deployment-audit-v1",
        "verified": True,
        "deployment": str(deployment.relative_to(ROOT)),
        "manifest_sha256": args.manifest_sha256,
        "checks": checks,
        "tool_sha256": digest(Path(__file__)),
        "boundary": (
            "This verifies the frozen local deployment only. It neither copies "
            "the bundle nor starts remote computation."
        ),
    }
    sha = write_record(args.output, report)
    print(json.dumps({"verified": True, "sha256": sha}))


if __name__ == "__main__":
    main()
