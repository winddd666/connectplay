"""Collect only the two replacement xzq-rooted incremental controllers."""

import hashlib
import importlib.util
from pathlib import Path

WRAPPER_SHA = "929a03c3c5f3c35871a0f47c473d6c37834554d21d5b54e9637bf119e25dfd97"
ROOTS = frozenset({
    "connectplay-four-batch-incremental-autocontroller-v5-xzq-20260906-r9",
    "connectplay-four-batch-incremental-autocontroller-v5-xzq-20260906-r10",
})


def collector():
    path = Path(__file__).with_name("watch_four_v4_controller_metadata.py")
    if hashlib.sha256(path.read_bytes()).hexdigest() != WRAPPER_SHA:
        raise ValueError("accepted transport wrapper changed")
    spec = importlib.util.spec_from_file_location("four_v5_transport", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.collector()
    result.ALLOWED_DIRECTORY_NAMES = ROOTS
    return result


if __name__ == "__main__":
    collector().main()
