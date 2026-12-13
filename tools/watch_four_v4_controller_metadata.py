"""Preserve metadata from the two already-running amax77 v4 controllers.

Use the byte-bound existing read-only collector with a narrower exact whitelist.
The original watcher, frozen snapshots, and remote jobs are left untouched.
"""

import hashlib
import importlib.util
from pathlib import Path
from types import SimpleNamespace

BASE_SHA256 = "882581d43ccf4f1af96fa3ea6f28d5af7cde7b7317e940ee5438522b7a44f914"
CONTROLLERS = frozenset({
    "connectplay-four-batch-incremental-autocontroller-v4-20260906-r9",
    "connectplay-four-batch-incremental-autocontroller-v4-20260906-r10",
})


def collector():
    path = Path(__file__).with_name("watch_amax77_authorized_metadata.py")
    if hashlib.sha256(path.read_bytes()).hexdigest() != BASE_SHA256:
        raise ValueError("read-only collector source changed")
    spec = importlib.util.spec_from_file_location("four_v4_metadata_base", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ALLOWED_DIRECTORY_NAMES = CONTROLLERS
    module.ALLOWED_DIRECTORY_PREFIXES = ()
    module.ALLOWED_TOP_FILE_NAMES = frozenset()
    original_config = module.remote_config

    def bounded_config():
        config = original_config()
        config.update(max_structured_bytes=2 * 1024**2,
                      max_text_tail_bytes=256 * 1024,
                      max_items=128, transfer_budget_bytes=8 * 1024**2)
        return config

    module.remote_config = bounded_config
    # The remote collector only reads from its absolute whitelist. Pin its
    # working directory too, without changing the frozen collector's bytes.
    original_run = module.subprocess.run

    def run_in_authorized_directory(command, **kwargs):
        if command[:1] != ["ssh"] or command[-2] != "amax77":
            raise ValueError("unexpected transport command")
        command = [*command[:-1], "cd /home/amax/xzq && " + command[-1]]
        return original_run(command, **kwargs)

    module.subprocess = SimpleNamespace(run=run_in_authorized_directory)
    return module


if __name__ == "__main__":
    collector().main()
