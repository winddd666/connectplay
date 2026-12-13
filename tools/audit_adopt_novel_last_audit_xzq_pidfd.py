"""Mock-pidfd acceptance for the hardened novel audit adopter entry point."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import tempfile
from pathlib import Path

from tools import adopt_novel_last_audit_xzq as base
from tools import adopt_novel_last_audit_xzq_pidfd as hardened
from tools.audit_adopt_novel_last_audit_xzq import fake_process


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, value: object) -> str:
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()


def set_start_ticks(proc: Path, pid: int, value: int) -> None:
    path = proc / str(pid) / "stat"
    raw = path.read_text()
    prefix, suffix = raw[: raw.rfind(")") + 2], raw[raw.rfind(")") + 2 :]
    fields = suffix.split()
    fields[19] = str(value)
    path.write_text(prefix + " ".join(fields) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")

    with tempfile.TemporaryDirectory(prefix="novel-pidfd-test-") as temporary:
        root = Path(temporary)
        proc = root / "proc"
        proc.mkdir()
        authorized = root / "xzq"
        authorized.mkdir()
        cwd = authorized / "source"
        cwd.mkdir()
        exe = authorized / "python"
        exe.write_bytes(b"fake")
        command = [str(exe), str(cwd / "audit.py")]
        fake_process(proc, 101, 100, 101, 101, 1111, cwd, exe, command)
        expected = base.signal_identity(base.process_identity(101, proc))
        registry = {101: expected}

        opened = []
        delivered = []
        closed = []
        result = hardened.send_registered(
            registry,
            signal.SIGTERM,
            proc,
            authorized,
            pidfd_open=lambda pid, flags: opened.append((pid, flags)) or 901,
            pidfd_sender=lambda fd, sig, info, flags: delivered.append(
                (fd, sig, info, flags)
            ),
            closer=closed.append,
        )
        if result != [101] or opened != [(101, 0)] or len(delivered) != 1 or closed != [901]:
            raise AssertionError("positive mock pidfd signal differs")

        opened.clear()
        delivered.clear()
        closed.clear()

        def reuse_after_open(pid: int, flags: int) -> int:
            opened.append((pid, flags))
            set_start_ticks(proc, pid, 2222)
            return 902

        result = hardened.send_registered(
            registry,
            signal.SIGKILL,
            proc,
            authorized,
            pidfd_open=reuse_after_open,
            pidfd_sender=lambda fd, sig, info, flags: delivered.append(
                (fd, sig, info, flags)
            ),
            closer=closed.append,
        )
        if result or delivered or opened != [(101, 0)] or closed != [902]:
            raise AssertionError("PID reuse after pidfd_open was signalled")

        # Preserve the explicit fake-sender path used by the v5 controls.
        set_start_ticks(proc, 101, 1111)
        fake_delivered = []
        result = hardened.send_registered(
            registry,
            signal.SIGTERM,
            proc,
            authorized,
            lambda pid, sig: fake_delivered.append((pid, sig)),
        )
        if result != [101] or fake_delivered != [(101, signal.SIGTERM)]:
            raise AssertionError("injected fake sender compatibility differs")

    report = {
        "schema": "connectplay-novel-last-audit-adoption-pidfd-acceptance-v1",
        "verified": True,
        "pidfd_guardian_sha256": digest(
            Path("tools/adopt_novel_last_audit_xzq_pidfd.py")
        ),
        "accepted_base_guardian_sha256": digest(
            Path("tools/adopt_novel_last_audit_xzq.py")
        ),
        "auditor_sha256": digest(Path(__file__)),
        "base_acceptance_sha256": digest(
            Path(
                "certificates/defense-novel-structural-forcing-v1/"
                "audit-adoption-supplement-v1/acceptance-v5.json"
            )
        ),
        "controls": {
            "pidfd_open_precedes_exact_identity_replay": True,
            "positive_mock_pidfd_signal": True,
            "start_ticks_changed_after_pidfd_open_zero_signal": True,
            "pidfd_closed_on_identity_rejection": True,
            "injected_fake_sender_compatible": True,
        },
        "boundary": (
            "Mock pidfds only; no real signal, remote process, deployment, or "
            "change to the accepted v5 source/evidence."
        ),
    }
    sha = write(args.output, report)
    print(json.dumps({"verified": True, "sha256": sha, "report": report}))


if __name__ == "__main__":
    main()
