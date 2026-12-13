"""PIDFD-hardened entry point for the accepted novel audit adopter."""

from __future__ import annotations

import os
import signal
from pathlib import Path

from tools import adopt_novel_last_audit_xzq as base


def send_registered(
    registry: dict[int, dict],
    signum: int,
    proc_root: Path = Path("/proc"),
    authorized_root: Path = base.AUTHORIZED_ROOT,
    sender=None,
    *,
    pidfd_open=os.pidfd_open,
    pidfd_sender=signal.pidfd_send_signal,
    closer=os.close,
) -> list[int]:
    """Signal exact registrations through pidfds, closing the PID-reuse gap."""
    if sender is not None:
        return base.send_registered(
            registry, signum, proc_root, authorized_root, sender
        )
    sent = []
    for pid, expected in sorted(registry.items()):
        try:
            descriptor = pidfd_open(pid, 0)
        except (OSError, ProcessLookupError):
            continue
        try:
            # The pidfd now binds the original kernel process object.  Replay
            # the complete /proc identity after opening it; a reused numeric
            # PID cannot redirect the subsequent pidfd signal.
            if base.exact_live(expected, proc_root, authorized_root) is None:
                continue
            try:
                pidfd_sender(descriptor, signum, None, 0)
                sent.append(pid)
            except (OSError, ProcessLookupError):
                pass
        finally:
            closer(descriptor)
    return sent


def main() -> int:
    original_sender = base.send_registered
    original_file = base.__file__
    base.send_registered = send_registered
    # The deployment config binds this entry-point hash.  The accepted base
    # source remains separately present in source_hashes and unchanged.
    base.__file__ = __file__
    try:
        return base.main()
    finally:
        base.send_registered = original_sender
        base.__file__ = original_file


if __name__ == "__main__":
    raise SystemExit(main())
