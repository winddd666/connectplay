"""Local fake-proc and boundary acceptance for the novel audit adopter."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import signal
import tempfile
from pathlib import Path

from tools import adopt_novel_last_audit_xzq as adopter


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: object) -> str:
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()


def fake_process(
    proc: Path,
    pid: int,
    ppid: int,
    pgrp: int,
    session: int,
    ticks: int,
    cwd: Path,
    exe: Path,
    cmdline: list[str],
) -> None:
    root = proc / str(pid)
    root.mkdir()
    fields = ["0"] * 50
    fields[0] = "S"
    fields[1] = str(ppid)
    fields[2] = str(pgrp)
    fields[3] = str(session)
    fields[16] = "19"
    fields[19] = str(ticks)
    fields[49] = "0"
    (root / "stat").write_text(f"{pid} (fake worker) {' '.join(fields)}\n")
    (root / "status").write_text("Uid:\t1000\t1000\t1000\t1000\n")
    (root / "cmdline").write_bytes(b"\0".join(x.encode() for x in cmdline) + b"\0")
    (root / "cwd").symlink_to(cwd)
    (root / "exe").symlink_to(exe)


def expect_rejected(function, *args) -> None:
    try:
        function(*args)
    except (ValueError, RuntimeError, FileExistsError):
        return
    raise AssertionError("negative control was accepted")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")

    with tempfile.TemporaryDirectory(prefix="novel-adopter-test-") as temporary:
        root = Path(temporary)
        proc = root / "proc"
        proc.mkdir()
        authorized = root / "xzq"
        authorized.mkdir()
        cwd = authorized / "source"
        cwd.mkdir()
        outside = root / "outside"
        outside.mkdir()
        exe = authorized / "python"
        exe.write_bytes(b"fake-python")
        command = [str(exe), str(cwd / "auditor.py"), "--workers", "2"]
        fake_process(proc, 100, 50, 100, 100, 1000, cwd, exe, command)
        fake_process(proc, 101, 100, 100, 100, 1001, cwd, exe, command)
        fake_process(proc, 102, 100, 100, 100, 1002, cwd, exe, command)
        unrelated = proc / "999"
        unrelated.mkdir()
        unrelated_fields = ["0"] * 50
        unrelated_fields[0] = "S"
        unrelated_fields[2] = "999"
        (unrelated / "stat").write_text(
            f"999 (unreadable other uid) {' '.join(unrelated_fields)}\n"
        )
        identities = [adopter.process_identity(pid, proc) for pid in (100, 101, 102)]
        if [row["pid"] for row in adopter.group_members(100, proc)] != [100, 101, 102]:
            raise AssertionError("fake process-group census differs")
        registry = {row["pid"]: adopter.signal_identity(row) for row in identities}
        sent = []
        result = adopter.send_registered(
            registry,
            signal.SIGTERM,
            proc,
            authorized,
            lambda pid, signum: sent.append((pid, signum)),
        )
        if result != [100, 101, 102] or [pid for pid, _ in sent] != result:
            raise AssertionError("exact registered signal control differs")

        # PID reuse/start-tick, task-group, and cwd escape each suppress a signal.
        negative_signals = {}
        for label, mutate in (
            ("start_ticks", lambda row: row.update(start_ticks=9999)),
            ("task_group", lambda row: row.update(pgrp=9999)),
            ("cwd_escape", lambda row: row.update(cwd=str(outside.resolve()))),
            ("cmdline", lambda row: row.update(cmdline=["different"])),
            ("nice", lambda row: row.update(nice=0)),
        ):
            changed = copy.deepcopy(registry[101])
            mutate(changed)
            called = []
            adopter.send_registered(
                {101: changed},
                signal.SIGKILL,
                proc,
                authorized,
                lambda pid, signum, sink=called: sink.append((pid, signum)),
            )
            if called:
                raise AssertionError(f"{label} identity mutation was signalled")
            negative_signals[label] = "rejected"

        manifest = {
            "schema": "connectplay-novel-structural-forcing-manifest-v1",
            "domain_input_counts": {"paired": 61, "triple": 174},
            "domain_status_counts": {
                "paired": {"novel_sat": 61},
                "triple": {"novel_sat": 174},
            },
            "novel_clauses": 235,
            "cases": [
                {
                    "name": f"case-{index:03d}",
                    "domain": "paired" if index < 61 else "triple",
                    "status": "novel_sat",
                    "novel_clauses": 1,
                    "unsat_core_clauses": None,
                }
                for index in range(235)
            ],
        }
        manifest_raw = (json.dumps(manifest, sort_keys=True) + "\n").encode()
        manifest_sha = hashlib.sha256(manifest_raw).hexdigest()
        checkpoint = {
            "schema": "connectplay-novel-full-audit-rolling-checkpoint-v1",
            "proof_manifest_sha256": manifest_sha,
            "paired_prefix": 61,
            "triple_prefix": 90,
            "completed_case_records": 83,
            "remaining_cases": 1,
            "completed_triple_indices": [
                index for index in range(91, 175) if index != 173
            ],
        }
        checkpoint_path = root / "checkpoint.json"
        checkpoint_sha = write_json(checkpoint_path, checkpoint)
        adopter.validate_checkpoint(checkpoint_path, checkpoint_sha, manifest_sha)
        tampered_checkpoint = copy.deepcopy(checkpoint)
        tampered_checkpoint["completed_triple_indices"].remove(172)
        tampered_path = root / "checkpoint-tampered.json"
        tampered_sha = write_json(tampered_path, tampered_checkpoint)
        expect_rejected(
            adopter.validate_checkpoint, tampered_path, tampered_sha, manifest_sha
        )

        auditor_sha = "a" * 64
        audit = {
            "schema": "connectplay-novel-structural-forcing-rolling-audit-v1",
            "verified": True,
            "proof_manifest_sha256": manifest_sha,
            "rolling_checkpoint_sha256": checkpoint_sha,
            "current_auditor_sha256": auditor_sha,
            "checkpoint_case_records": 83,
            "cases_recomputed_this_run": 1,
            "cases": adopter.expected_manifest_rows(manifest),
            "domain_status_counts": manifest["domain_status_counts"],
            "novel_clauses": manifest["novel_clauses"],
        }
        audit_path = root / "audit.json"
        audit_sha = write_json(audit_path, audit)
        if adopter.validate_terminal_audit(
            audit_path, manifest, manifest_sha, checkpoint_sha, auditor_sha
        ) != audit_sha:
            raise AssertionError("terminal audit SHA replay differs")
        tampered_audit = copy.deepcopy(audit)
        tampered_audit["cases"] = tampered_audit["cases"][:-1]
        bad_audit_path = root / "audit-tampered.json"
        write_json(bad_audit_path, tampered_audit)
        expect_rejected(
            adopter.validate_terminal_audit,
            bad_audit_path,
            manifest,
            manifest_sha,
            checkpoint_sha,
            auditor_sha,
        )

        publication = root / "ready.json"
        adopter.durable_new(publication, {"ready": True})
        expect_rejected(adopter.durable_new, publication, {"ready": False})
        artifact = root / "artifact.log"
        artifact.write_text("first\n")
        artifact_identity = adopter.file_identity(artifact)
        adopter.safe_file_record(artifact, root, artifact_identity)
        artifact.unlink()
        artifact.write_text("replacement\n")
        expect_rejected(adopter.safe_file_record, artifact, root, artifact_identity)

        if adopter.boundary_reason(99, 100, adopter.MEMORY_FLOOR, adopter.DISK_FLOOR):
            raise AssertionError("pre-boundary resource control stopped")
        if (
            adopter.boundary_reason(
                100, 100, adopter.MEMORY_FLOOR, adopter.DISK_FLOOR
            )
            != "soft_deadline"
        ):
            raise AssertionError("soft deadline control differs")
        if (
            adopter.boundary_reason(
                99, 100, adopter.MEMORY_FLOOR - 1, adopter.DISK_FLOOR
            )
            != "memory_floor"
        ):
            raise AssertionError("memory floor control differs")
        if (
            adopter.boundary_reason(
                99, 100, adopter.MEMORY_FLOOR, adopter.DISK_FLOOR - 1
            )
            != "disk_floor"
        ):
            raise AssertionError("disk floor control differs")

    report = {
        "schema": "connectplay-novel-last-audit-adoption-acceptance-v2",
        "verified": True,
        "guardian_sha256": digest(Path("tools/adopt_novel_last_audit_xzq.py")),
        "auditor_sha256": digest(Path(__file__)),
        "controls": {
            "stable_group_members": 3,
            "exact_registered_signal_targets": 3,
            "identity_tamper_rejections": negative_signals,
            "checkpoint_83_only_missing_173": True,
            "checkpoint_missing_second_index_rejected": True,
            "terminal_235_case_audit_replayed": True,
            "terminal_missing_case_rejected": True,
            "durable_ready_no_clobber": True,
            "run_artifact_inode_replacement_rejected": True,
            "soft_memory_disk_boundaries": True,
        },
        "deadline_contract": {
            "soft_stop_utc": "2026-09-06T22:07:00Z",
            "hard_stop_utc": "2026-09-06T22:08:00Z",
            "kill_issue_cutoff_seconds_before_hard": 0.5,
        },
        "boundary": (
            "Fake-proc control only. It sends no real signal, starts no audit, "
            "and does not establish a remote process identity or deployment."
        ),
    }
    sha = write_json(args.output, report)
    print(json.dumps({"verified": True, "sha256": sha, "report": report}))


if __name__ == "__main__":
    main()
