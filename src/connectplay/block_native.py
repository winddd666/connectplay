"""Adapter for the optional compiled local-game oracle; never trusts its proofs unchecked."""

import json
import subprocess
from pathlib import Path
from time import monotonic

from connectplay.block_search import LocalGame, SearchLimit, TemplateLimit


class NativeLocalGame:
    def __init__(self, size, targets, max_states=5_000_000, *, binary: Path, deadline=None,
                 process_timeout=120):
        normalized = LocalGame(size, targets, max_states)
        if size > 24 or max_states < 0:
            raise ValueError("native solver needs at most 24 cells and a nonnegative budget")
        if process_timeout <= 0:
            raise ValueError("native process timeout must be positive")
        self.size = size
        self.targets = normalized.targets
        self.max_states = max_states
        self.binary = binary
        self.visited = 0
        self.value = None
        self.deadline = deadline
        self.process_timeout = process_timeout

    def _run(self, certificate):
        timeout = self.process_timeout if self.deadline is None else min(
            self.process_timeout, self.deadline - monotonic())
        if timeout <= 0:
            raise TemplateLimit("template time budget exhausted")
        request = [self.size, self.max_states, int(certificate), len(self.targets), *self.targets]
        try:
            process = subprocess.run(
                [str(self.binary)],
                input=" ".join(map(str, request)) + "\n",
                text=True,
                capture_output=True,
                check=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as error:
            if self.deadline is not None and monotonic() >= self.deadline:
                raise TemplateLimit("template time budget exhausted") from error
            raise SearchLimit("native local timeout") from error
        result = json.loads(process.stdout)
        self.visited = result["visited"]
        if result["status"] == "unknown":
            raise SearchLimit("native local state budget exhausted")
        if result["status"] not in ("safe", "unsafe"):
            raise ValueError("invalid native solver status")
        return result

    def safe(self):
        if self.value is None:
            self.value = self._run(False)["status"] == "safe"
        return self.value

    def certificate(self, defender):
        result = self._run(True)
        if (result["status"] == "safe") != defender:
            raise ValueError("native certificate has the wrong side")
        return result["choices"]
