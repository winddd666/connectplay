"""Adopt supervision of one already-running novel audit process group.

This guardian never starts or restarts the audit.  It snapshots and registers
the existing group, publishes a durable ready record, then observes natural
completion or stops only still-exact registered identities at the configured
resource/deadline boundary.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import socket
import time
from datetime import UTC, datetime
from pathlib import Path

AUTHORIZED_ROOT = Path("/home/amax/xzq")
SCHEMA = "connectplay-novel-last-audit-adoption-config-v1"
READY_SCHEMA = "connectplay-novel-last-audit-adoption-ready-v1"
FINAL_SCHEMA = "connectplay-novel-last-audit-adoption-terminal-v1"
MEMORY_FLOOR = 128 * 1024**3
DISK_FLOOR = 100 * 1024**3


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def under(path: Path, root: Path) -> bool:
    try:
        path.resolve(strict=True).relative_to(root.resolve(strict=True))
        return True
    except (FileNotFoundError, ValueError):
        return False


def durable_new(path: Path, value: object) -> str:
    """Publish through a no-clobber hard link; retain the complete partial."""
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    partial = path.with_name(f"{path.name}.partial.{os.getpid()}")
    with partial.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.link(partial, path)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return hashlib.sha256(raw).hexdigest()


def init_events(path: Path) -> None:
    with path.open("xb") as stream:
        stream.flush()
        os.fsync(stream.fileno())


def append_event(path: Path, event: str, **fields: object) -> None:
    raw = (
        json.dumps(
            {"utc": datetime.now(UTC).isoformat(), "event": event, **fields},
            sort_keys=True,
        )
        + "\n"
    ).encode()
    descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW)
    try:
        offset = 0
        while offset < len(raw):
            offset += os.write(descriptor, raw[offset:])
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def parse_stat(raw: str) -> dict:
    fields = raw[raw.rfind(")") + 2 :].split()
    if len(fields) < 20:
        raise ValueError("short proc stat")
    return {
        "state": fields[0],
        "ppid": int(fields[1]),
        "pgrp": int(fields[2]),
        "session": int(fields[3]),
        "nice": int(fields[16]),
        "start_ticks": int(fields[19]),
        "exit_code_raw": int(fields[49]) if len(fields) > 49 else None,
    }


def process_identity(pid: int, proc_root: Path = Path("/proc")) -> dict | None:
    root = proc_root / str(pid)
    try:
        result = parse_stat((root / "stat").read_text())
        status = (root / "status").read_text().splitlines()
        uid_line = next(line for line in status if line.startswith("Uid:"))
        uids = [int(value) for value in uid_line.split()[1:]]
        if len(set(uids)) != 1:
            raise ValueError("process uid is transitional")
        result.update(
            {
                "pid": pid,
                "uid": uids[0],
                "cmdline": [
                    item.decode()
                    for item in (root / "cmdline").read_bytes().split(b"\0")
                    if item
                ],
                "cwd": str((root / "cwd").resolve(strict=True)),
                "exe": str((root / "exe").resolve(strict=True)),
            }
        )
        return result
    except (OSError, ProcessLookupError, StopIteration, UnicodeDecodeError, ValueError):
        return None


def signal_identity(identity: dict) -> dict:
    return {
        key: identity[key]
        for key in (
            "pid",
            "start_ticks",
            "pgrp",
            "session",
            "uid",
            "nice",
            "cmdline",
            "cwd",
            "exe",
        )
    }


def exact_live(expected: dict, proc_root: Path, authorized_root: Path) -> dict | None:
    current = process_identity(expected["pid"], proc_root)
    if current is None or current["state"] == "Z":
        return None
    if signal_identity(current) != signal_identity(expected):
        return None
    if not under(Path(current["cwd"]), authorized_root):
        return None
    return current


def group_members(pgrp: int, proc_root: Path = Path("/proc")) -> list[dict]:
    rows = []
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            stat = parse_stat((entry / "stat").read_text())
        except (OSError, UnicodeDecodeError, ValueError):
            continue
        if stat["pgrp"] != pgrp or stat["state"] == "Z":
            continue
        row = process_identity(int(entry.name), proc_root)
        if row is not None:
            rows.append(row)
    return sorted(rows, key=lambda row: row["pid"])


def validate_checkpoint(path: Path, expected_sha: str, manifest_sha: str) -> dict:
    if sha256(path) != expected_sha:
        raise ValueError("rolling checkpoint SHA differs")
    row = json.loads(path.read_text())
    indices = row.get("completed_triple_indices")
    if (
        row.get("schema")
        != "connectplay-novel-full-audit-rolling-checkpoint-v1"
        or row.get("proof_manifest_sha256") != manifest_sha
        or row.get("paired_prefix") != 61
        or row.get("triple_prefix") != 90
        or row.get("completed_case_records") != 83
        or row.get("remaining_cases") != 1
        or not isinstance(indices, list)
        or indices != sorted(set(indices))
        or set(range(91, 175)) - set(indices) != {173}
        or len(indices) != 83
    ):
        raise ValueError("rolling checkpoint is not the exact 234-case scope")
    return row


def expected_manifest_rows(manifest: dict) -> list[dict]:
    keys = ("name", "domain", "status", "novel_clauses", "unsat_core_clauses")
    return [{key: case[key] for key in keys} for case in manifest["cases"]]


def validate_terminal_audit(
    path: Path,
    manifest: dict,
    manifest_sha: str,
    checkpoint_sha: str,
    auditor_sha: str,
) -> str:
    audit_sha = sha256(path)
    row = json.loads(path.read_text())
    cases = row.get("cases")
    expected = expected_manifest_rows(manifest)
    if (
        row.get("schema")
        != "connectplay-novel-structural-forcing-rolling-audit-v1"
        or row.get("verified") is not True
        or row.get("proof_manifest_sha256") != manifest_sha
        or row.get("rolling_checkpoint_sha256") != checkpoint_sha
        or row.get("current_auditor_sha256") != auditor_sha
        or row.get("checkpoint_case_records") != 83
        or row.get("cases_recomputed_this_run") != 1
        or cases != expected
        or len({case["name"] for case in cases}) != 235
        or row.get("domain_status_counts") != manifest["domain_status_counts"]
        or row.get("novel_clauses") != manifest["novel_clauses"]
    ):
        raise ValueError("natural terminal audit does not close the exact 235 cases")
    return audit_sha


def memory_available(path: Path = Path("/proc/meminfo")) -> int:
    for line in path.read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


def disk_available(path: Path) -> int:
    stat = os.statvfs(path)
    return stat.f_bavail * stat.f_frsize


def boundary_reason(
    now: float, soft: float, memory: int, disk: int
) -> str | None:
    if memory < MEMORY_FLOOR:
        return "memory_floor"
    if disk < DISK_FLOOR:
        return "disk_floor"
    if now >= soft:
        return "soft_deadline"
    return None


def file_identity(path: Path) -> dict:
    row = path.stat(follow_symlinks=False)
    return {"device": row.st_dev, "inode": row.st_ino}


def safe_file_record(
    path: Path, root: Path, expected_identity: dict | None = None
) -> dict | None:
    if not path.exists():
        if expected_identity is not None:
            raise ValueError(f"bound run artifact disappeared: {path}")
        return None
    if path.is_symlink() or not path.is_file() or not under(path, root):
        raise ValueError(f"run artifact escapes authorized root: {path}")
    before = path.stat()
    if expected_identity is not None and file_identity(path) != expected_identity:
        raise ValueError(f"run artifact identity changed: {path}")
    digest = sha256(path)
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
        after.st_dev,
        after.st_ino,
        after.st_size,
        after.st_mtime_ns,
    ):
        raise RuntimeError(f"run artifact changed while hashing: {path}")
    return {
        "path": str(path),
        "sha256": digest,
        "bytes": after.st_size,
        "mtime_ns": after.st_mtime_ns,
    }


def send_registered(
    registry: dict[int, dict],
    signum: int,
    proc_root: Path = Path("/proc"),
    authorized_root: Path = AUTHORIZED_ROOT,
    sender=os.kill,
) -> list[int]:
    sent = []
    for pid, expected in sorted(registry.items()):
        if exact_live(expected, proc_root, authorized_root) is None:
            continue
        try:
            sender(pid, signum)
            sent.append(pid)
        except ProcessLookupError:
            pass
    return sent


def load_config(path: Path, expected_sha: str) -> dict:
    if sha256(path) != expected_sha:
        raise ValueError("adoption config SHA differs")
    config = json.loads(path.read_text())
    if config.get("schema") != SCHEMA:
        raise ValueError("adoption config schema differs")
    return config


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("config_sha256")
    args = parser.parse_args()
    config = load_config(args.config.resolve(strict=True), args.config_sha256)
    authorized_root = Path(config["authorized_root"]).resolve(strict=True)
    output = Path(config["takeover_root"])
    guardian_cwd = Path(config["guardian_cwd"]).resolve(strict=True)
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    now = time.time()
    soft = datetime.fromisoformat(config["soft_stop_utc"].replace("Z", "+00:00")).timestamp()
    hard = datetime.fromisoformat(config["hard_stop_utc"].replace("Z", "+00:00")).timestamp()
    guardian_cpu = config["guardian_cpu"]
    if type(guardian_cpu) is not int or guardian_cpu < 0:
        raise ValueError("guardian CPU differs")
    os.sched_setaffinity(0, {guardian_cpu})
    os.setpriority(os.PRIO_PROCESS, 0, 19)
    if (
        authorized_root != AUTHORIZED_ROOT
        or not args.config.is_absolute()
        or not under(args.config, authorized_root)
        or Path.cwd().resolve(strict=True) != guardian_cwd
        or guardian_cwd != authorized_root
        or os.sched_getaffinity(0) != {guardian_cpu}
        or os.getpriority(os.PRIO_PROCESS, 0) != 19
        or os.getuid() != config["uid"]
        or socket.gethostname().split(".")[0] != config["host"]
        or boot != config["boot_id"]
        or now >= hard
        or not soft < hard
        or config["soft_stop_utc"] != "2026-09-06T22:07:00Z"
        or config["hard_stop_utc"] != "2026-09-06T22:08:00Z"
        or output.exists()
        or output.parent.resolve(strict=True) != authorized_root
        or config["memory_floor_bytes"] != MEMORY_FLOOR
        or config["disk_floor_bytes"] != DISK_FLOOR
        or config["guardian_source_sha256"] != sha256(Path(__file__))
    ):
        raise RuntimeError("guardian host, cwd, output, resource, or deadline differs")
    source_hashes = config.get("source_hashes")
    if not isinstance(source_hashes, dict) or not source_hashes:
        raise ValueError("source hash table is empty")
    for name, expected in source_hashes.items():
        path = Path(name).resolve(strict=True)
        if not under(path, authorized_root) or sha256(path) != expected:
            raise ValueError(f"bound source differs: {name}")
    rolling_auditor = Path(config["rolling_auditor_file"]).resolve(strict=True)
    if (
        not under(rolling_auditor, authorized_root)
        or source_hashes.get(str(rolling_auditor))
        != config["rolling_auditor_sha256"]
    ):
        raise ValueError("rolling auditor source binding differs")
    manifest_path = Path(config["manifest_file"]).resolve(strict=True)
    manifest_sha = config["manifest_sha256"]
    if not under(manifest_path, authorized_root) or sha256(manifest_path) != manifest_sha:
        raise ValueError("assembled manifest differs")
    manifest = json.loads(manifest_path.read_text())
    if (
        manifest.get("schema") != "connectplay-novel-structural-forcing-manifest-v1"
        or manifest.get("domain_input_counts") != {"paired": 61, "triple": 174}
        or len(manifest.get("cases", [])) != 235
    ):
        raise ValueError("assembled manifest scope differs")
    checkpoint_path = Path(config["checkpoint_file"]).resolve(strict=True)
    checkpoint_sha = config["checkpoint_sha256"]
    if not under(checkpoint_path, authorized_root):
        raise ValueError("checkpoint escapes authorized root")
    validate_checkpoint(checkpoint_path, checkpoint_sha, manifest_sha)
    stdout_path = Path(config["stdout_file"])
    stderr_path = Path(config["stderr_file"])
    audit_path = Path(config["audit_file"])
    if (
        any(
            path.is_symlink() or not path.is_file() or not under(path, authorized_root)
            for path in (stdout_path, stderr_path)
        )
        or not under(audit_path.parent, authorized_root)
        or audit_path.exists()
    ):
        raise ValueError("configured run artifacts escape the authorized root")
    initial_artifacts = {
        "stdout": file_identity(stdout_path),
        "stderr": file_identity(stderr_path),
    }

    leader_expected = config["audit_leader"]
    worker_pids = config.get("worker_pids")
    if (
        not isinstance(worker_pids, list)
        or not worker_pids
        or any(type(pid) is not int or pid <= 1 for pid in worker_pids)
        or worker_pids != sorted(set(worker_pids))
        or leader_expected.get("pid") in worker_pids
    ):
        raise ValueError("configured worker PID set differs")
    leader = process_identity(leader_expected["pid"])
    if leader is None or signal_identity(leader) != signal_identity(leader_expected):
        raise RuntimeError("audit leader identity differs")
    if (
        leader["pgrp"] != leader["pid"]
        or leader["session"] != leader["pid"]
        or leader["ppid"] != config["old_controller"]["pid"]
        or not under(Path(leader["cwd"]), authorized_root)
        or sha256(Path(leader["exe"])) != config["audit_executable_sha256"]
    ):
        raise RuntimeError("audit leader is not the configured independent task group")
    old_controller = process_identity(config["old_controller"]["pid"])
    if old_controller is None or signal_identity(old_controller) != signal_identity(
        config["old_controller"]
    ):
        raise RuntimeError("old controller identity differs before adoption")

    def acceptable_member(row: dict) -> bool:
        return (
            row["pgrp"] == leader["pgrp"]
            and row["session"] == leader["session"]
            and row["uid"] == leader["uid"]
            and row["cmdline"] == leader["cmdline"]
            and row["cwd"] == leader["cwd"]
            and row["exe"] == leader["exe"]
            and under(Path(row["cwd"]), authorized_root)
        )

    first = group_members(leader["pgrp"])
    time.sleep(0.2)
    second = group_members(leader["pgrp"])
    controller_again = process_identity(config["old_controller"]["pid"])
    if (
        [signal_identity(row) for row in first]
        != [signal_identity(row) for row in second]
        or not first
        or any(not acceptable_member(row) for row in first)
        or {row["pid"] for row in first} != {leader["pid"], *worker_pids}
        or controller_again is None
        or signal_identity(controller_again) != signal_identity(old_controller)
    ):
        raise RuntimeError("audit group is unstable or differs from configured workers")
    registry = {row["pid"]: signal_identity(row) for row in first}

    output.mkdir()
    events = output / "events.jsonl"
    init_events(events)
    append_event(events, "registration_complete", identities=list(registry.values()))
    ready_sha = durable_new(
        output / "ready.json",
        {
            "schema": READY_SCHEMA,
            "ready_utc": datetime.now(UTC).isoformat(),
            "guardian_pid": os.getpid(),
            "guardian_start_ticks": process_identity(os.getpid())["start_ticks"],
            "config_sha256": args.config_sha256,
            "checkpoint_sha256": checkpoint_sha,
            "registered_identities": list(registry.values()),
            "old_controller_identity": signal_identity(old_controller),
            "guardian_cpu": guardian_cpu,
            "nice": 19,
            "soft_stop_utc": config["soft_stop_utc"],
            "hard_stop_utc": config["hard_stop_utc"],
            "memory_floor_bytes": MEMORY_FLOOR,
            "disk_floor_bytes": DISK_FLOOR,
            "initial_artifact_identities": initial_artifacts,
            "instruction": "The old controller may now be stopped by exact PID only.",
        },
    )
    append_event(events, "guardian_ready", ready_sha256=ready_sha)

    requested_signal = [None]

    def on_signal(signum: int, _frame: object) -> None:
        requested_signal[0] = signum

    for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, on_signal)
    stop_reason = None
    term_sent = False
    kill_recorded = False
    kill_at = hard - 0.5
    leader_exit = None
    while True:
        now = time.time()
        observed = process_identity(leader["pid"])
        if observed is not None and observed["state"] == "Z":
            leader_exit = observed["exit_code_raw"]
        live = {
            pid: exact_live(expected, Path("/proc"), authorized_root)
            for pid, expected in registry.items()
        }
        live = {pid: row for pid, row in live.items() if row is not None}
        changed = []
        for pid, expected in registry.items():
            current = process_identity(pid)
            if (
                current is not None
                and current["state"] != "Z"
                and signal_identity(current) != signal_identity(expected)
            ):
                changed.append(current)
        if changed:
            stop_reason = stop_reason or "registered_identity_changed"
            append_event(events, "registered_identity_changed", identities=changed)
        unknown = [
            row for row in group_members(leader["pgrp"]) if row["pid"] not in registry
        ]
        if unknown:
            eligible = [
                row
                for row in unknown
                if acceptable_member(row) and row["ppid"] in registry
            ]
            rejected = [row for row in unknown if row not in eligible]
            for row in eligible:
                identity = signal_identity(row)
                append_event(events, "dynamic_worker_registered", identity=identity)
                registry[row["pid"]] = identity
                live[row["pid"]] = row
            if rejected:
                stop_reason = stop_reason or "unregistered_group_member"
                append_event(events, "unregistered_group_member", identities=rejected)
        if not live:
            break
        if requested_signal[0] is not None and stop_reason is None:
            stop_reason = f"guardian_signal_{requested_signal[0]}"
        try:
            memory = memory_available()
            disk = disk_available(authorized_root)
        except (OSError, RuntimeError) as error:
            memory = MEMORY_FLOOR
            disk = DISK_FLOOR
            stop_reason = stop_reason or f"resource_probe_error_{type(error).__name__}"
        if stop_reason is None:
            stop_reason = boundary_reason(now, soft, memory, disk)
        if stop_reason is not None and not term_sent:
            sent = send_registered(registry, signal.SIGTERM)
            term_sent = True
            if stop_reason not in {"soft_deadline"}:
                kill_at = min(kill_at, now + 5)
            append_event(events, "term_registered", reason=stop_reason, pids=sent)
        if now >= kill_at:
            sent = send_registered(registry, signal.SIGKILL)
            if not kill_recorded:
                append_event(
                    events,
                    "kill_registered",
                    reason=stop_reason or "hard_deadline",
                    pids=sent,
                )
                kill_recorded = True
            if now >= hard:
                break
        time.sleep(min(0.2, max(0.05, kill_at - time.time())))

    artifact_root = authorized_root
    stdout = safe_file_record(
        Path(config["stdout_file"]), artifact_root, initial_artifacts["stdout"]
    )
    stderr = safe_file_record(
        Path(config["stderr_file"]), artifact_root, initial_artifacts["stderr"]
    )
    audit = safe_file_record(audit_path, artifact_root)
    natural_complete = stop_reason is None and audit is not None
    validation_error = None
    if natural_complete:
        try:
            validated_sha = validate_terminal_audit(
                audit_path,
                manifest,
                manifest_sha,
                checkpoint_sha,
                config["rolling_auditor_sha256"],
            )
            if validated_sha != audit["sha256"]:
                raise ValueError("terminal audit SHA changed")
        except (OSError, ValueError, KeyError, TypeError) as error:
            natural_complete = False
            validation_error = f"{type(error).__name__}:{error}"
    source_unchanged = all(
        under(Path(name), authorized_root) and sha256(Path(name)) == expected
        for name, expected in source_hashes.items()
    )
    final = {
        "schema": FINAL_SCHEMA,
        "finished_utc": datetime.now(UTC).isoformat(),
        "config_sha256": args.config_sha256,
        "ready_sha256": ready_sha,
        "checkpoint_sha256": checkpoint_sha,
        "registered_identities": list(registry.values()),
        "stop_reason": stop_reason,
        "term_sent": term_sent,
        "leader_exit_code_raw_if_observed": leader_exit,
        "os_wait_status_available": False,
        "exit_observation": (
            "validated_natural_completion"
            if natural_complete
            else "group_disappeared_without_validated_terminal_audit"
        ),
        "natural_complete_235_cases": natural_complete,
        "terminal_validation_error": validation_error,
        "source_unchanged": source_unchanged,
        "artifacts": {"stdout": stdout, "stderr": stderr, "audit": audit},
        "boundary": (
            "This adoption record is not an original controller run-summary. "
            "The guardian was not the audit process parent and therefore never "
            "invents a wait status when /proc did not expose one."
        ),
    }
    final_sha = durable_new(output / "terminal.json", final)
    append_event(events, "guardian_finished", terminal_sha256=final_sha)
    return 0 if natural_complete or stop_reason is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
