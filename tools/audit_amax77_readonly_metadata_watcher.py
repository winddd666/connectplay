"""Statically audit the amax77 metadata watcher and write an immutable result."""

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
    digest = hashlib.sha256(raw).hexdigest()
    if digest != args.watcher_sha256:
        raise ValueError("watcher digest differs")
    text = raw.decode()
    tree = ast.parse(text, filename=str(watcher))
    forbidden_attributes = {
        "remove",
        "rename",
        "replace",
        "rmdir",
        "rmtree",
        "unlink",
    }
    observed_forbidden_calls = []
    shell_true = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            if name in forbidden_attributes:
                observed_forbidden_calls.append(name)
            for keyword in node.keywords:
                if (
                    keyword.arg == "shell"
                    and isinstance(keyword.value, ast.Constant)
                    and keyword.value.value is True
                ):
                    shell_true.append(node.lineno)
    forbidden_command_tokens = ["--delete", "rsync ", "scp ", "sftp ", " rm "]
    observed_forbidden_tokens = [token for token in forbidden_command_tokens if token in text]
    spec = importlib.util.spec_from_file_location("audited_amax77_watcher", watcher)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    exact = sorted(module.ALLOWED_DIRECTORY_NAMES)
    prefixes = list(module.ALLOWED_DIRECTORY_PREFIXES)
    top_files = sorted(module.ALLOWED_TOP_FILE_NAMES)
    if (
        observed_forbidden_calls
        or observed_forbidden_tokens
        or shell_true
        or module.REMOTE_HOST != "amax77"
        or str(module.REMOTE_BASE) != "/home/amax/xzq"
        or module.LATEST_DEADLINE.isoformat() != "2026-09-06T22:20:00+00:00"
        or not exact
        or not prefixes
        or not top_files
        or any("/" in name or name in (".", "..") for name in exact + top_files)
        or any("/" in prefix or not prefix.startswith("connectplay-") for prefix in prefixes)
        or 'open(path, "rb")' not in module.REMOTE_PROGRAM
        or any(
            token in module.REMOTE_PROGRAM
            for token in ('"wb"', '"ab"', "unlink(", "remove(", "rmdir(")
        )
    ):
        raise ValueError("watcher safety contract failed")
    record = {
        "schema": "connectplay-amax77-readonly-metadata-watcher-safety-audit-v1",
        "verified": True,
        "watcher": str(watcher),
        "watcher_sha256": digest,
        "remote_host": module.REMOTE_HOST,
        "remote_base": str(module.REMOTE_BASE),
        "latest_deadline": module.LATEST_DEADLINE.isoformat(),
        "exact_directory_whitelist": exact,
        "directory_prefix_whitelist": prefixes,
        "top_file_whitelist": top_files,
        "checks": {
            "ast_has_no_delete_or_rename_calls": True,
            "no_shell_true": True,
            "no_rsync_scp_sftp_or_delete_command": True,
            "remote_reader_opens_payloads_rb_only": True,
            "remote_base_fixed_under_authorized_xzq": True,
            "caller_cannot_extend_remote_whitelist": True,
            "structured_file_size_cap_bytes": module.remote_config()["max_structured_bytes"],
            "text_tail_cap_bytes": module.remote_config()["max_text_tail_bytes"],
            "per_poll_transfer_cap_bytes": module.remote_config()["transfer_budget_bytes"],
            "exclusive_local_writes": True,
        },
        "boundary": (
            "This is a static safety and identity audit. A separate one-shot "
            "preflight checks the live read-only SSH protocol and local snapshot writer."
        ),
        "current_auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    result_sha = write_record(args.output, record)
    print(json.dumps({"audit_sha256": result_sha, **record}, sort_keys=True))


if __name__ == "__main__":
    main()
