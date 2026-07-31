from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / ".codex" / "hooks" / "stop_mailbox.py"


class StopMailboxTests(unittest.TestCase):
    def run_script(
        self,
        root: Path,
        *arguments: str,
        role: str | None = None,
        stdin: str = "",
    ) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        environment["CONNECTPLAY_MAILBOX_ROOT"] = str(root)
        environment["CONNECTPLAY_MAILBOX_WAIT_SECONDS"] = "0"
        if role is None:
            environment.pop("CONNECTPLAY_AGENT_ROLE", None)
        else:
            environment["CONNECTPLAY_AGENT_ROLE"] = role
        return subprocess.run(
            [sys.executable, str(SCRIPT), *arguments],
            input=stdin,
            text=True,
            capture_output=True,
            check=False,
            env=environment,
        )

    def test_roleless_stop_hook_does_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as raw_root:
            result = self.run_script(Path(raw_root), "hook", stdin='{"turn_id":"turn-1"}')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {})

    def test_message_is_delivered_once_as_continuation_prompt(self) -> None:
        with tempfile.TemporaryDirectory() as raw_root:
            root = Path(raw_root)
            sent = self.run_script(
                root,
                "send",
                "cuda",
                "Run the cancellation regression test.",
            )
            self.assertEqual(sent.returncode, 0, sent.stderr)
            first = self.run_script(
                root,
                "hook",
                role="cuda",
                stdin='{"turn_id":"turn-2"}',
            )
            second = self.run_script(
                root,
                "hook",
                role="cuda",
                stdin='{"turn_id":"turn-3"}',
            )

            payload = json.loads(first.stdout)
            self.assertEqual(payload["decision"], "block")
            self.assertIn("Run the cancellation regression test.", payload["reason"])
            self.assertEqual(json.loads(second.stdout), {})
            self.assertEqual(len(tuple((root / "cuda" / "inbox").glob("*.json"))), 0)
            receipts = tuple((root / "cuda" / "delivered").glob("*.receipt.json"))
            self.assertEqual(len(receipts), 1)
            self.assertEqual(json.loads(receipts[0].read_text())["turnId"], "turn-2")

    def test_stdin_sender_preserves_coordination_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as raw_root:
            root = Path(raw_root)
            sent = self.run_script(
                root,
                "send",
                "neural",
                "-",
                "--expected-head",
                "abc123",
                "--ownership",
                "src/connectplay/neural/**",
                "--acceptance",
                "pytest -q tests/test_neural_training.py",
                stdin="Add balanced multi-k sampling.\n",
            )
            self.assertEqual(sent.returncode, 0, sent.stderr)
            message_path = Path(sent.stdout.strip())
            message = json.loads(message_path.read_text())
            self.assertEqual(message["role"], "neural")
            self.assertEqual(message["expectedHead"], "abc123")
            self.assertEqual(message["instruction"], "Add balanced multi-k sampling.\n")

    def test_long_poll_receives_message_written_after_hook_starts(self) -> None:
        with tempfile.TemporaryDirectory() as raw_root:
            root = Path(raw_root)
            environment = os.environ.copy()
            environment["CONNECTPLAY_MAILBOX_ROOT"] = str(root)
            environment["CONNECTPLAY_MAILBOX_WAIT_SECONDS"] = "2"
            environment["CONNECTPLAY_AGENT_ROLE"] = "lean"
            hook = subprocess.Popen(
                [sys.executable, str(SCRIPT), "hook"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=environment,
            )
            assert hook.stdin is not None
            hook.stdin.write('{"turn_id":"turn-waiting"}')
            hook.stdin.close()
            time.sleep(0.1)

            sent = self.run_script(root, "send", "lean", "Check the Lean proof.")
            self.assertEqual(sent.returncode, 0, sent.stderr)
            assert hook.stdout is not None
            assert hook.stderr is not None
            stdout = hook.stdout.read()
            stderr = hook.stderr.read()
            returncode = hook.wait(timeout=3)

            self.assertEqual(returncode, 0, stderr)
            payload = json.loads(stdout)
            self.assertEqual(payload["decision"], "block")
            self.assertIn("Check the Lean proof.", payload["reason"])


if __name__ == "__main__":
    unittest.main()
