"""Stop every owned SID member, including nested timeout groups, at a fixed UTC cutoff."""

from __future__ import annotations

import argparse
import datetime
import json
import os
import signal
import time
from pathlib import Path


def members(sid, marker):
    rows = []
    for path in Path("/proc").iterdir():
        if not path.name.isdigit():
            continue
        try:
            stat = (path / "stat").read_text()
            fields = stat[stat.rfind(")") + 2 :].split()
            command = (path / "cmdline").read_bytes().replace(b"\0", b" ").decode()
            if int(fields[3]) == sid and fields[0] != "Z" and marker in command:
                rows.append({"pid": int(path.name), "start_token": fields[19], "cmdline": command})
        except (OSError, UnicodeError):
            continue
    return rows


def stop(rows, sig):
    for row in rows:
        try:
            stat = (Path("/proc") / str(row["pid"]) / "stat").read_text()
            if stat[stat.rfind(")") + 2 :].split()[19] == row["start_token"]:
                os.kill(row["pid"], sig)
        except ProcessLookupError:
            continue
        except FileNotFoundError:
            continue


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sid", type=int, required=True)
    parser.add_argument("--marker", required=True)
    parser.add_argument("--deadline", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    deadline = datetime.datetime.fromisoformat(args.deadline).timestamp()
    while time.time() < deadline - 5:
        if not members(args.sid, args.marker):
            args.output.write_text(
                json.dumps({"status": "session_completed", "sid": args.sid}) + "\n"
            )
            return
        time.sleep(min(10, max(0.05, deadline - 5 - time.time())))
    rows = members(args.sid, args.marker)
    stop(rows, signal.SIGTERM)
    while time.time() < deadline:
        time.sleep(min(0.25, max(0.01, deadline - time.time())))
    remainder = members(args.sid, args.marker)
    stop(remainder, signal.SIGKILL)
    with args.output.open("x") as stream:
        json.dump(
            {"status": "hard_cutoff", "sid": args.sid, "term": rows, "kill": remainder},
            stream,
            indent=2,
        )
        stream.write("\n")


if __name__ == "__main__":
    main()
