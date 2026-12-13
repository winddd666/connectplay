"""Audit and tamper-test the exact-lane ECP11 read-only proc sampler."""

from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import importlib.util
import json
from pathlib import Path

from connectplay.immutable_records import write_record


def rejected(function) -> bool:
    try:
        function()
    except ValueError:
        return True
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("watcher", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--watcher-sha256", required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    watcher = args.watcher.resolve(strict=True)
    raw = watcher.read_bytes()
    watcher_sha = hashlib.sha256(raw).hexdigest()
    if watcher_sha != args.watcher_sha256:
        raise ValueError("proc watcher hash differs")
    text = raw.decode()
    tree = ast.parse(text)
    forbidden = {"kill", "killpg", "remove", "rename", "replace", "unlink"}
    calls = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = (
                node.func.attr
                if isinstance(node.func, ast.Attribute)
                else getattr(node.func, "id", "")
            )
            if name in forbidden:
                calls.append((name, node.lineno))
    spec = importlib.util.spec_from_file_location("ecp11_proc_sampler", watcher)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    base = {
        "schema": "connectplay-ecp11-proc-progress-frame-v1",
        "remote_root": module.REMOTE_ROOT,
        "remote_run_root": module.REMOTE_RUN_ROOT,
        "files": {},
        "lanes": [],
    }
    for lane, pid, ticks, cpu in module.LANES:
        base["lanes"].append(
            {
                "lane": lane,
                "pid": pid,
                "expected_start_ticks": ticks,
                "start_ticks": ticks,
                "ppid": 1,
                "pgrp": pid,
                "nice": 19,
                "state": "R",
                "cpu_ticks": 1,
                "rss_bytes": 1,
                "vmsize_bytes": 1,
                "affinity": str(cpu),
                "cwd": module.REMOTE_ROOT,
                "exe": module.BINARY,
                "cmdline": [module.BINARY],
            }
        )
    module.validate_remote(base)
    tamper = {}
    for name, mutation in {
        "pid": lambda row: row["lanes"][0].update(pid=1),
        "start_ticks": lambda row: row["lanes"][0].update(start_ticks=1),
        "cpu": lambda row: row["lanes"][0].update(affinity="0-63"),
        "cwd": lambda row: row["lanes"][0].update(cwd="/tmp"),
        "cmdline": lambda row: row["lanes"][0].update(cmdline=["other"]),
        "root": lambda row: row.update(remote_root="/home/amax/xzq"),
    }.items():
        changed = copy.deepcopy(base)
        mutation(changed)
        tamper[name] = rejected(lambda row=changed: module.validate_remote(row))
    checks = {
        "fixed_lanes": module.LANES
        == ((0, 2607557, 141932353, 2), (1, 2607558, 141932354, 3),
            (2, 2607559, 141932354, 4), (3, 2607560, 141932354, 15)),
        "fixed_r2_roots": module.REMOTE_ROOT.endswith("pairing128-r2")
        and module.REMOTE_RUN_ROOT.endswith("pairing128-run-r2"),
        "fixed_remote_python": module.REMOTE_PYTHON
        == (
            "/home/amax/.local/share/uv/python/"
            "cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
        ),
        "bounded": module.MAX_RESPONSE_BYTES == 65536
        and module.SSH_TIMEOUT_SECONDS == 20,
        "deadline": module.LATEST_DEADLINE.isoformat()
        == "2026-09-06T22:15:00+00:00",
        "no_signal_or_delete_calls": not calls,
        "no_shell_true": "shell=True" not in text,
        "remote_program_read_only": not any(
            token in module.REMOTE_PROGRAM
            for token in ("write_text", "write_bytes", "unlink(", "kill(", '"wb"')
        ),
        "exclusive_local_writes": 'path.open("xb")' in text,
        "tamper_rejections": all(tamper.values()),
    }
    if not all(checks.values()):
        raise ValueError(f"proc sampler audit failed: {checks}")
    record = {
        "schema": "connectplay-ecp11-proc-progress-audit-v1",
        "verified": True,
        "watcher_sha256": watcher_sha,
        "lanes": [list(row) for row in module.LANES],
        "checks": checks,
        "tamper_rejections": tamper,
        "auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    sha = write_record(args.output, record)
    print(json.dumps({"verified": True, "sha256": sha}))


if __name__ == "__main__":
    main()
