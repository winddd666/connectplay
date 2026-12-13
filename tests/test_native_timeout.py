"""Separate native process limits must respect a tighter campaign deadline."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from connectplay.block_native import NativeLocalGame


def test_configurable_native_process_budget(monkeypatch):
    timeouts = []

    def fake_run(*args, **kwargs):
        timeouts.append(kwargs["timeout"])
        return SimpleNamespace(stdout=json.dumps({"status": "safe", "visited": 1}))

    monkeypatch.setattr("connectplay.block_native.subprocess.run", fake_run)
    monkeypatch.setattr("connectplay.block_native.monotonic", lambda: 100)
    assert NativeLocalGame(4, [3], binary=Path("unused")).safe()
    assert NativeLocalGame(4, [3], binary=Path("unused"), process_timeout=900).safe()
    assert NativeLocalGame(4, [3], binary=Path("unused"), process_timeout=900,
                           deadline=125).safe()
    assert timeouts == [120, 900, 25]
    with pytest.raises(ValueError, match="timeout"):
        NativeLocalGame(4, [3], binary=Path("unused"), process_timeout=0)
