#!/usr/bin/env python3
"""Guard one newly migrated four-batch process forest on amax77.

The immutable configuration is the authorization source.  The guardian may
signal only configured roots and descendants that it has first discovered,
validated, and durably registered.  It never searches by name or PGID when
signalling and never removes or overwrites a file.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import UTC, datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import time


BASE = Path("/home/amax/xzq")
EXPECTED_HOST_ALIAS = "amax77"
EXPECTED_HOSTNAME = "amax"
EXPECTED_TERM_UTC = "2026-09-06T22:07:50Z"
EXPECTED_KILL_UTC = "2026-09-06T22:07:59.500000Z"
MEMORY_FLOOR = 128 * 1024**3
DISK_FLOOR = 100 * 1024**3
IDENTITY_KEYS = ("pid", "start_ticks", "cmdline", "cwd", "uid", "nice", "exe", "pgid")


def utc_text(epoch: float | None = None) -> str:
    value = datetime.now(UTC) if epoch is None else datetime.fromtimestamp(epoch, UTC)
    return value.isoformat().replace("+00:00", "Z")


def parse_utc(value: str) -> float:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() != UTC.utcoffset(parsed):
        raise ValueError("an explicit UTC timestamp is required")
    return parsed.timestamp()


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path: Path, value: dict) -> None:
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        raise


def append_record(stream, value: dict) -> None:
    stream.write((json.dumps(value, sort_keys=True) + "\n").encode())
    stream.flush()
    os.fsync(stream.fileno())


def process_identity(pid: int) -> dict | None:
    root = Path("/proc") / str(pid)
    try:
        fields = (root / "stat").read_text().rsplit(")", 1)[1].split()
        status = {
            line.split(":", 1)[0]: line.split(":", 1)[1].strip()
            for line in (root / "status").read_text().splitlines()
            if ":" in line
        }
        cmdline = [
            part.decode("utf-8", "surrogateescape")
            for part in (root / "cmdline").read_bytes().split(b"\0")
            if part
        ]
        identity = {
            "pid": pid,
            "start_ticks": int(fields[19]),
            "cmdline": cmdline,
            "cwd": os.readlink(root / "cwd"),
            "uid": int(status["Uid"].split()[1]),
            "nice": int(fields[16]),
            "exe": os.readlink(root / "exe"),
            "pgid": int(fields[2]),
            "ppid": int(fields[1]),
            "state": fields[0],
        }
        return None if identity["state"] == "Z" else identity
    except (FileNotFoundError, ProcessLookupError, PermissionError, KeyError, ValueError):
        return None


def same_identity(expected: dict, observed: dict | None) -> bool:
    return observed is not None and all(observed.get(key) == expected.get(key) for key in IDENTITY_KEYS)


def canonical_identity(value: dict) -> dict:
    answer = {key: value[key] for key in IDENTITY_KEYS}
    if (
        not isinstance(answer["pid"], int)
        or answer["pid"] <= 1
        or not isinstance(answer["start_ticks"], int)
        or answer["start_ticks"] <= 0
        or not isinstance(answer["cmdline"], list)
        or not answer["cmdline"]
        or any(not isinstance(arg, str) or "\0" in arg for arg in answer["cmdline"])
        or not isinstance(answer["cwd"], str)
        or not isinstance(answer["uid"], int)
        or not isinstance(answer["nice"], int)
        or not isinstance(answer["exe"], str)
        or not isinstance(answer["pgid"], int)
    ):
        raise ValueError("registered process identity is malformed")
    return answer


def under_source(cmdline: list[str], sources: tuple[Path, ...]) -> bool:
    for arg in cmdline:
        candidate = Path(arg).resolve(strict=False) if arg.startswith("/") else None
        if candidate is not None and any(candidate == source or candidate.is_relative_to(source) for source in sources):
            return True
    return False


def validate_owned(identity: dict, sources: tuple[Path, ...]) -> None:
    if (
        Path(identity["cwd"]) != BASE
        or identity["uid"] != 1000
        or identity["nice"] != 19
        or not identity["cmdline"]
        or not under_source(identity["cmdline"], sources)
    ):
        raise RuntimeError(f"owned process left its authorized identity envelope: {identity}")


def all_processes() -> dict[int, dict]:
    answer = {}
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            identity = process_identity(int(entry.name))
            if identity is not None:
                answer[identity["pid"]] = identity
    return answer


def safe_signal(identity: dict, signum: int, sender=signal.pidfd_send_signal) -> str:
    """Signal the pidfd only after exact post-open identity verification."""
    try:
        fd = os.pidfd_open(identity["pid"], 0)
    except ProcessLookupError:
        return "gone"
    try:
        observed = process_identity(identity["pid"])
        if not same_identity(identity, observed):
            return "identity_mismatch"
        sender(fd, signum)
        return "sent"
    except ProcessLookupError:
        return "gone"
    finally:
        os.close(fd)


def available_memory() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("MemAvailable is unavailable")


def free_bytes() -> int:
    stat = os.statvfs(BASE)
    return stat.f_bavail * stat.f_frsize


def cutoff_reason(now: float, memory: int, disk: int, term_epoch: float) -> str | None:
    if now >= term_epoch:
        return "deadline"
    if memory < MEMORY_FLOOR:
        return "memory_floor"
    if disk < DISK_FLOOR:
        return "disk_floor"
    return None


class Guardian:
    def __init__(self, config_path: Path, expected_config_sha256: str):
        self.config_path = config_path.resolve(strict=True)
        self.config_sha256 = digest(self.config_path)
        if self.config_sha256 != expected_config_sha256:
            raise RuntimeError("guardian configuration SHA-256 differs")
        self.config = json.loads(self.config_path.read_bytes())
        self.sources = tuple(Path(value).resolve(strict=False) for value in self.config.get("authorized_source_roots", []))
        self.output = Path(self.config.get("output", "")).resolve(strict=False)
        self.term_epoch = parse_utc(self.config.get("term_cutoff_utc", ""))
        self.kill_epoch = parse_utc(self.config.get("final_kill_utc", ""))
        roots = [canonical_identity(value) for value in self.config.get("registered_roots", [])]
        if (
            self.config.get("schema") != "connectplay-four-cwd-migration-guardian-config-v1"
            or self.config.get("authorized_host") != EXPECTED_HOST_ALIAS
            or os.uname().nodename != EXPECTED_HOSTNAME
            or self.config.get("boot_id") != Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            or self.config.get("base_cwd") != str(BASE)
            or self.config.get("memory_floor_bytes") != MEMORY_FLOOR
            or self.config.get("disk_floor_bytes") != DISK_FLOOR
            or self.config.get("nice") != 19
            or self.config.get("no_delete_operations") is not True
            or self.config.get("term_cutoff_utc") != EXPECTED_TERM_UTC
            or self.config.get("final_kill_utc") != EXPECTED_KILL_UTC
            or not self.term_epoch < self.kill_epoch
            or len(self.sources) != 2
            or len(set(self.sources)) != 2
            or any(not source.is_absolute() or source.parent != BASE for source in self.sources)
            or any(not source.is_dir() for source in self.sources)
            or not roots
            or len({root["pid"] for root in roots}) != len(roots)
            or not self.output.is_absolute()
            or not self.output.is_relative_to(BASE)
            or self.output == BASE
            or self.output.exists()
            or not self.config_path.is_relative_to(BASE)
        ):
            raise RuntimeError("guardian configuration or authorized paths differ")
        for root in roots:
            validate_owned(root, self.sources)
            if not same_identity(root, process_identity(root["pid"])):
                raise RuntimeError(f"registered authorization root is not live: {root['pid']}")
        self.roots = {root["pid"]: root for root in roots}
        self.registered = dict(self.roots)
        self.output.mkdir()
        self.registration = (self.output / "registration.jsonl").open("xb", buffering=0)
        self.events = (self.output / "events.jsonl").open("xb", buffering=0)

    def event(self, event: str, **values) -> None:
        append_record(self.events, {"utc": utc_text(), "event": event, **values})

    def register(self, identity: dict, relationship: str) -> None:
        canonical = canonical_identity(identity)
        validate_owned(canonical, self.sources)
        if canonical["pid"] in self.registered:
            if not same_identity(self.registered[canonical["pid"]], canonical):
                raise RuntimeError("registered PID was observed with a different identity")
            return
        append_record(self.registration, {"registered_utc": utc_text(), "relationship": relationship, **canonical})
        self.registered[canonical["pid"]] = canonical

    def discover(self) -> int:
        snapshot = all_processes()
        children: dict[int, list[dict]] = defaultdict(list)
        for identity in snapshot.values():
            children[identity["ppid"]].append(identity)
        frontier = [pid for pid, expected in self.registered.items() if same_identity(expected, snapshot.get(pid))]
        visited = set(frontier)
        added = 0
        while frontier:
            parent = frontier.pop()
            for child in children.get(parent, []):
                if child["pid"] in visited:
                    continue
                visited.add(child["pid"])
                self.register(child, f"descendant_of:{parent}")
                added += 1
                frontier.append(child["pid"])
        return added

    def signal_all(self, signum: int, roots_first: bool = False) -> dict[str, int]:
        ordered = list(self.roots) + [pid for pid in self.registered if pid not in self.roots] if roots_first else list(reversed(self.registered))
        counts: dict[str, int] = defaultdict(int)
        records = []
        for pid in ordered:
            status = safe_signal(self.registered[pid], signum)
            counts[status] += 1
            records.append((pid, status))
        # Keep fsync latency out of the signal loop, especially the final
        # KILL loop immediately before its absolute UTC boundary.
        for pid, status in records:
            try:
                self.event("signal", pid=pid, signal=signal.Signals(signum).name, status=status)
            except OSError:
                # Resource-cutoff signalling must continue even if the output
                # filesystem has become unwritable. Registration was already
                # durably recorded before this identity became signalable.
                pass
        return dict(counts)

    def shutdown(self, reason: str, memory: int | None, disk: int | None) -> None:
        self.event("shutdown_started", reason=reason, memory_available_bytes=memory, disk_free_bytes=disk)
        try:
            self.discover()
        except BaseException as error:
            try:
                self.event("shutdown_discovery_error", error_type=type(error).__name__, error=str(error))
            except OSError:
                pass
        self.signal_all(signal.SIGSTOP, roots_first=True)
        stable = 0
        stable_scan_end = min(time.time() + 1.0, self.kill_epoch - 8.2)
        while stable < 2 and time.time() < stable_scan_end:
            try:
                added = self.discover()
            except BaseException as error:
                added = 0
                try:
                    self.event("shutdown_discovery_error", error_type=type(error).__name__, error=str(error))
                except OSError:
                    pass
            if added:
                self.signal_all(signal.SIGSTOP, roots_first=True)
                stable = 0
            else:
                stable += 1
            time.sleep(0.1)
        term_counts = self.signal_all(signal.SIGTERM)
        cont_counts = self.signal_all(signal.SIGCONT)
        # Reserve 200 ms so all pidfd KILL sends begin strictly before the
        # configured 22:07:59.5Z boundary.
        grace_end = min(time.monotonic() + 8.0, time.monotonic() + max(0.0, self.kill_epoch - time.time() - 0.2))
        while time.monotonic() < grace_end:
            if not any(same_identity(identity, process_identity(pid)) for pid, identity in self.registered.items()):
                break
            time.sleep(0.1)
        kill_counts = self.signal_all(signal.SIGKILL)
        live = [pid for pid, identity in self.registered.items() if same_identity(identity, process_identity(pid))]
        mismatched = [pid for pid, identity in self.registered.items() if process_identity(pid) is not None and not same_identity(identity, process_identity(pid))]
        write_new(
            self.output / "final.json",
            {
                "schema": "connectplay-four-cwd-migration-guardian-final-v1",
                "recorded_utc": utc_text(),
                "reason": reason,
                "registered_processes": len(self.registered),
                "term_counts": term_counts,
                "cont_counts": cont_counts,
                "kill_counts": kill_counts,
                "still_live_exact_identities": live,
                "pid_identity_mismatches_not_signalled": mismatched,
                "verified_no_live_owned_identity": not live,
                "boundary": "Only configured authorization roots and durably registered descendants were eligible for pidfd signalling. Identity mismatches were never signalled.",
            },
        )
        self.event("shutdown_finished", still_live_exact_identities=live, mismatched_not_signalled=mismatched)

    def run(self) -> None:
        for identity in self.roots.values():
            append_record(self.registration, {"registered_utc": utc_text(), "relationship": "authorization_root", **identity})
        try:
            self.discover()
        except BaseException as error:
            self.event("initial_discovery_error", error_type=type(error).__name__, error=str(error))
            self.shutdown("initial_discovery_or_identity_error", None, None)
            return
        guardian = process_identity(os.getpid())
        ready = {
            "schema": "connectplay-four-cwd-migration-guardian-ready-v1",
            "ready_utc": utc_text(),
            "config": str(self.config_path),
            "config_sha256": self.config_sha256,
            "guardian": guardian,
            "ppid_is_1": guardian is not None and guardian["ppid"] == 1,
            "cpu_affinity": sorted(os.sched_getaffinity(0)),
            "registered_authorization_roots": list(self.roots.values()),
            "registered_process_count": len(self.registered),
            "authorized_source_roots": list(map(str, self.sources)),
            "base_cwd": str(BASE),
            "term_cutoff_utc": EXPECTED_TERM_UTC,
            "final_kill_utc": EXPECTED_KILL_UTC,
        }
        if not ready["ppid_is_1"] or guardian is None or guardian["nice"] != 19 or ready["cpu_affinity"] != [0]:
            raise RuntimeError("guardian did not obtain its independent PPID1/nice19 identity")
        write_new(self.output / "ready.json", ready)
        self.event("guardian_ready", guardian=guardian, registered_process_count=len(self.registered))
        reason = None
        memory = disk = None
        while reason is None:
            try:
                self.discover()
            except BaseException as error:
                self.event("discovery_error", error_type=type(error).__name__, error=str(error))
                reason = "discovery_or_identity_error"
                break
            try:
                memory, disk = available_memory(), free_bytes()
                reason = cutoff_reason(time.time(), memory, disk, self.term_epoch)
            except Exception as error:
                reason = "resource_observation_error"
                self.event("resource_observation_error", error_type=type(error).__name__, error=str(error))
            if reason is None:
                live = sum(same_identity(identity, process_identity(pid)) for pid, identity in self.registered.items())
                self.event("heartbeat", registered_processes=len(self.registered), live_exact_identities=live, memory_available_bytes=memory, disk_free_bytes=disk)
                if live == 0:
                    write_new(self.output / "final.json", {"schema": "connectplay-four-cwd-migration-guardian-final-v1", "recorded_utc": utc_text(), "reason": "all_owned_processes_exited", "registered_processes": len(self.registered), "verified_no_live_owned_identity": True, "boundary": "No signal was required."})
                    return
                time.sleep(min(1.0, max(0.0, self.term_epoch - time.time())))
        self.shutdown(reason, memory, disk)


def daemonize(config: Path, expected_config_sha256: str) -> None:
    first = os.fork()
    if first:
        _, status = os.waitpid(first, 0)
        if status != 0:
            raise RuntimeError("guardian first fork failed")
        return
    os.setsid()
    second = os.fork()
    if second:
        os._exit(0)
    try:
        deadline = time.monotonic() + 2.0
        while os.getppid() != 1 and time.monotonic() < deadline:
            time.sleep(0.01)
        if os.getppid() != 1:
            raise RuntimeError("guardian did not become PPID1 after double fork")
        os.chdir(BASE)
        os.setpriority(os.PRIO_PROCESS, 0, 19)
        os.sched_setaffinity(0, {0})
        devnull = os.open("/dev/null", os.O_RDWR)
        for fd in (0, 1, 2):
            os.dup2(devnull, fd)
        if devnull > 2:
            os.close(devnull)
        guardian = Guardian(config, expected_config_sha256)
        try:
            guardian.run()
        except BaseException as error:
            if not (guardian.output / "final.json").exists():
                try:
                    guardian.event("guardian_runtime_error", error_type=type(error).__name__, error=str(error))
                except OSError:
                    pass
                guardian.shutdown("guardian_runtime_error", None, None)
    finally:
        os._exit(0)


def self_test() -> None:
    identity = process_identity(os.getpid())
    if identity is None:
        raise RuntimeError("self identity unavailable")
    wrong = canonical_identity(identity)
    wrong["start_ticks"] += 1
    calls = []

    def fake_sender(fd, signum):
        calls.append((fd, signum))

    outcome = safe_signal(wrong, signal.SIGTERM, sender=fake_sender)
    if outcome != "identity_mismatch" or calls:
        raise RuntimeError("identity mismatch negative control failed")
    term = parse_utc(EXPECTED_TERM_UTC)
    if cutoff_reason(term - 0.001, MEMORY_FLOOR, DISK_FLOOR, term) is not None or cutoff_reason(term, MEMORY_FLOOR, DISK_FLOOR, term) != "deadline" or cutoff_reason(term - 1, MEMORY_FLOOR - 1, DISK_FLOOR, term) != "memory_floor" or cutoff_reason(term - 1, MEMORY_FLOOR, DISK_FLOOR - 1, term) != "disk_floor":
        raise RuntimeError("cutoff boundary controls failed")
    print(json.dumps({"verified": True, "identity_mismatch_signal_calls": len(calls), "deadline_and_resource_boundaries": 4}))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path, nargs="?")
    parser.add_argument("config_sha256", nargs="?")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        if args.config is not None or args.config_sha256 is not None:
            parser.error("--self-test is exclusive")
        self_test()
        return
    if args.config is None or args.config_sha256 is None or len(args.config_sha256) != 64:
        parser.error("production usage: CONFIG CONFIG_SHA256")
    daemonize(args.config, args.config_sha256)


if __name__ == "__main__":
    main()
