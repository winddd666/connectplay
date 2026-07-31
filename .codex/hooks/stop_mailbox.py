#!/usr/bin/env python3
"""Atomic file mailbox bridge for Codex Stop hooks."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PROTOCOL_VERSION = 1
ROLES = ("lean", "cuda", "neural")
MAX_INSTRUCTION_BYTES = 64 * 1024
DEFAULT_WAIT_SECONDS = 15.0
POLL_SECONDS = 0.2


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def mailbox_root() -> Path:
    configured = os.environ.get("CONNECTPLAY_MAILBOX_ROOT")
    if configured:
        return Path(configured).expanduser().resolve()
    return Path(tempfile.gettempdir()) / "connectplay-codex-mailbox"


def _role_directory(root: Path, role: str) -> Path:
    if role not in ROLES:
        raise ValueError(f"role must be one of {', '.join(ROLES)}")
    directory = root / role
    for child in ("inbox", "processing", "delivered", "rejected"):
        (directory / child).mkdir(parents=True, exist_ok=True, mode=0o700)
    return directory


def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.parent / f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
    try:
        with temporary.open("x", encoding="utf-8") as output:
            json.dump(payload, output, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def send_message(
    role: str,
    instruction: str,
    *,
    expected_head: str | None = None,
    ownership: str | None = None,
    acceptance: str | None = None,
) -> Path:
    encoded = instruction.encode("utf-8")
    if not instruction.strip():
        raise ValueError("instruction must not be empty")
    if len(encoded) > MAX_INSTRUCTION_BYTES:
        raise ValueError("instruction is larger than 64 KiB")
    root = mailbox_root()
    directory = _role_directory(root, role)
    message_id = f"{time.time_ns():020d}-{uuid.uuid4().hex}"
    payload = {
        "version": PROTOCOL_VERSION,
        "id": message_id,
        "role": role,
        "createdAt": _utc_now(),
        "instruction": instruction,
        "expectedHead": expected_head,
        "ownership": ownership,
        "acceptance": acceptance,
    }
    path = directory / "inbox" / f"{message_id}.json"
    _atomic_json(path, payload)
    return path


def _claim_next(root: Path, role: str) -> tuple[Path, dict[str, Any]] | None:
    directory = _role_directory(root, role)
    for source in sorted((directory / "inbox").glob("*.json")):
        claimed = directory / "processing" / f"{source.stem}.{os.getpid()}.json"
        try:
            os.replace(source, claimed)
        except FileNotFoundError:
            continue
        try:
            if claimed.stat().st_size > MAX_INSTRUCTION_BYTES * 2:
                raise ValueError("message file is too large")
            raw = json.loads(claimed.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("message must be a JSON object")
            required = {"version", "id", "role", "createdAt", "instruction"}
            if not required <= set(raw):
                raise ValueError("message is missing required fields")
            if raw["version"] != PROTOCOL_VERSION or raw["role"] != role:
                raise ValueError("message protocol or role mismatch")
            instruction = raw["instruction"]
            if not isinstance(instruction, str) or not instruction.strip():
                raise ValueError("message instruction is invalid")
            if len(instruction.encode("utf-8")) > MAX_INSTRUCTION_BYTES:
                raise ValueError("message instruction is too large")
            return claimed, raw
        except (OSError, ValueError, json.JSONDecodeError) as error:
            rejected = directory / "rejected" / claimed.name
            os.replace(claimed, rejected)
            receipt = rejected.with_suffix(".error.json")
            _atomic_json(receipt, {"rejectedAt": _utc_now(), "error": str(error)})
    return None


def _continuation_reason(message: dict[str, Any]) -> str:
    lines = [
        f"Coordinator mailbox message {message['id']} for role {message['role']}:",
        "",
        str(message["instruction"]),
    ]
    labels = (
        ("expectedHead", "Expected Git HEAD"),
        ("ownership", "File ownership"),
        ("acceptance", "Acceptance checks"),
    )
    metadata = [f"- {label}: {message[key]}" for key, label in labels if message.get(key)]
    if metadata:
        lines.extend(("", "Coordination constraints:", *metadata))
    lines.extend(
        (
            "",
            "When finished, report this message ID, the commit, changed files, "
            "tests, and blockers.",
        )
    )
    return "\n".join(lines)


def run_hook() -> int:
    try:
        hook_input = json.load(sys.stdin)
    except (json.JSONDecodeError, OSError):
        hook_input = {}
    role = os.environ.get("CONNECTPLAY_AGENT_ROLE", "").strip().lower()
    if role not in ROLES:
        print("{}")
        return 0
    try:
        wait_seconds = float(
            os.environ.get("CONNECTPLAY_MAILBOX_WAIT_SECONDS", DEFAULT_WAIT_SECONDS)
        )
    except ValueError:
        wait_seconds = DEFAULT_WAIT_SECONDS
    wait_seconds = min(max(wait_seconds, 0.0), 25.0)
    root = mailbox_root()
    deadline = time.monotonic() + wait_seconds
    while True:
        claimed = _claim_next(root, role)
        if claimed is not None:
            claimed_path, message = claimed
            directory = _role_directory(root, role)
            delivered = directory / "delivered" / claimed_path.name
            os.replace(claimed_path, delivered)
            _atomic_json(
                delivered.with_suffix(".receipt.json"),
                {
                    "deliveredAt": _utc_now(),
                    "messageId": message["id"],
                    "turnId": hook_input.get("turn_id"),
                },
            )
            print(json.dumps({"decision": "block", "reason": _continuation_reason(message)}))
            return 0
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            print("{}")
            return 0
        time.sleep(min(POLL_SECONDS, remaining))


def show_status() -> int:
    root = mailbox_root()
    payload: dict[str, Any] = {"root": str(root), "roles": {}}
    for role in ROLES:
        directory = _role_directory(root, role)
        payload["roles"][role] = {
            child: sum(
                not path.name.endswith((".receipt.json", ".error.json"))
                for path in (directory / child).glob("*.json")
            )
            for child in ("inbox", "processing", "delivered", "rejected")
        }
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("hook")
    subparsers.add_parser("status")
    send = subparsers.add_parser("send")
    send.add_argument("role", choices=ROLES)
    send.add_argument("instruction", help="Instruction text, or '-' to read stdin")
    send.add_argument("--expected-head")
    send.add_argument("--ownership")
    send.add_argument("--acceptance")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.command == "hook":
        return run_hook()
    if args.command == "status":
        return show_status()
    instruction = sys.stdin.read() if args.instruction == "-" else args.instruction
    path = send_message(
        args.role,
        instruction,
        expected_head=args.expected_head,
        ownership=args.ownership,
        acceptance=args.acceptance,
    )
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
