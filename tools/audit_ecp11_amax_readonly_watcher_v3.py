"""Audit the fixed-path, bounded, read-only ECP11 watcher v3."""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
from pathlib import Path

from connectplay.immutable_records import write_record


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
        raise ValueError("watcher hash differs")
    text = raw.decode()
    tree = ast.parse(text)
    forbidden = {"remove", "rename", "replace", "rmdir", "rmtree", "unlink"}
    forbidden_calls = []
    shell_true = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = (
                node.func.attr
                if isinstance(node.func, ast.Attribute)
                else getattr(node.func, "id", "")
            )
            if name in forbidden:
                forbidden_calls.append((name, node.lineno))
            for keyword in node.keywords:
                if keyword.arg == "shell" and isinstance(
                    keyword.value, ast.Constant
                ) and keyword.value.value is True:
                    shell_true.append(node.lineno)
    spec = importlib.util.spec_from_file_location("ecp11_watcher_v3", watcher)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    roots = [str(path) for path in module.REMOTE_ROOTS]
    checks = {
        "two_exact_roots": roots
        == [
            "/home/amax/xzq/connectplay-ecp11-pairing128-r2",
            "/home/amax/xzq/connectplay-ecp11-pairing128-run-r2",
        ],
        "remote_host": module.REMOTE_HOST == "amax77",
        "deadline": module.LATEST_DEADLINE.isoformat()
        == "2026-09-06T22:15:00+00:00",
        "new_output_base": str(module.OUTPUT_BASE).endswith(
            "defense-strip-edge-coupled-v1/amax77-readonly-watcher-v3"
        ),
        "bounded": (
            module.MAX_STRUCTURED_BYTES == 256 * 1024**2
            and module.MAX_TEXT_TAIL_BYTES == 2 * 1024**2
            and module.TRANSFER_BUDGET_BYTES == 384 * 1024**2
            and module.MAX_ITEMS == 64
        ),
        "no_delete_or_rename_calls": not forbidden_calls,
        "no_shell_true": not shell_true,
        "no_mutating_transfer": not any(
            token in text for token in ("rsync ", "scp ", "sftp ", "--delete")
        ),
        "remote_payload_read_only": (
            "os.O_RDONLY | os.O_NOFOLLOW" in module.REMOTE_PROGRAM
            and "os.fstat(handle.fileno())" in module.REMOTE_PROGRAM
            and "stat.S_ISREG(before.st_mode)" in module.REMOTE_PROGRAM
            and not any(
                token in module.REMOTE_PROGRAM
                for token in ('"wb"', '"ab"', "unlink(", "remove(", "rename(")
            )
        ),
        "exclusive_local_writes": 'path.open("xb")' in text,
    }
    if not all(checks.values()):
        raise ValueError(f"ECP watcher safety audit failed: {checks}")
    record = {
        "schema": "connectplay-ecp11-amax77-readonly-watcher-audit-v3",
        "verified": True,
        "watcher_sha256": watcher_sha,
        "remote_roots": roots,
        "limits": module.remote_config(),
        "checks": checks,
        "auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    sha = write_record(args.output, record)
    print(json.dumps({"verified": True, "sha256": sha}))


if __name__ == "__main__":
    main()

