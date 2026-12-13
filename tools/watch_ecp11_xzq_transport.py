"""Run a byte-bound ECP observer with every remote command rooted under xzq.

This transport wrapper preserves the accepted collector's read whitelist,
protocol, limits and replay. Its own hash is recorded separately at deployment.
"""

import hashlib
import importlib.util
import signal
import sys
from pathlib import Path
from types import SimpleNamespace


SOURCES = {
    "results": ("watch_ecp11_amax_readonly_v3.py", "1d70017114d8dee50737709015ec71217e354ee0fd751213a9c5145b5c8cbb5d"),
    "progress": ("watch_ecp11_proc_progress_v1.py", "a3d0281fe04a4eb20926ac5dfc8c681f8f3e452660fd83c9b20e0956dbe68218"),
}


def collector(mode, runner=None):
    filename, expected = SOURCES[mode]
    path = Path(__file__).with_name(filename)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("accepted ECP observer source changed")
    spec = importlib.util.spec_from_file_location("ecp_xzq_" + mode, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    original_run = runner or module.subprocess.run

    def rooted_run(command, **kwargs):
        if (not isinstance(command, list) or command[:1] != ["ssh"]
                or len(command) < 3 or command[-2] != "amax77"
                or not isinstance(command[-1], str)):
            raise ValueError("unexpected ECP observer transport")
        command = [*command[:-1], "cd /home/amax/xzq && " + command[-1]]
        return original_run(command, **kwargs)

    module.subprocess = SimpleNamespace(run=rooted_run)
    return module


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in SOURCES:
        raise SystemExit("usage: watch_ecp11_xzq_transport.py results|progress [collector arguments]")
    mode = sys.argv.pop(1)

    def stop(signum, frame):
        # Raising through main executes the accepted observer's sealing finally.
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    collector(mode).main()


if __name__ == "__main__":
    main()
