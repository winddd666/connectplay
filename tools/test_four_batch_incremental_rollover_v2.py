"""Short synthetic acceptance for supervised rollover classification."""

from __future__ import annotations

import os
from pathlib import Path

from tools.run_four_batch_forcing_incremental_hourly_controller_v2 import (
    assert_window_disposition,
    process_matches,
    process_start_ticks,
)


def main() -> None:
    assert assert_window_disposition(
        {"reason": "time_window_elapsed"}, {"completed": 5, "tasks": 9}
    ) == "resume"
    assert assert_window_disposition(
        {"reason": "smt_sibling_guard"}, {"completed": 5, "tasks": 9}
    ) == "resume"
    assert assert_window_disposition(
        {"reason": "worker_exited"}, {"completed": 9, "tasks": 9}
    ) == "complete"
    rejected = False
    try:
        assert_window_disposition(
            {"reason": "worker_exited"}, {"completed": 5, "tasks": 9}
        )
    except RuntimeError:
        rejected = True
    assert rejected
    ticks = process_start_ticks(os.getpid())
    command_fragment = Path("tools/test_four_batch_incremental_rollover_v2.py")
    assert process_matches(os.getpid(), ticks, command_fragment) is True
    assert process_matches(os.getpid(), ticks + 1, command_fragment) is False
    print("PASS: timeout/resource stops resume; unfinished natural exit rejects; PID token binds")


if __name__ == "__main__":
    main()
