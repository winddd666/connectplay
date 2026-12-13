"""Read Codex weekly quota through its local API or this thread's usage snapshots."""

import argparse
import json
import os
import selectors
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path


def policy_for_remaining(remaining, warning_percent, stop_percent):
    if remaining <= stop_percent:
        return "documentation_only"
    if remaining <= warning_percent:
        return "warning_prepare_handoff"
    return "normal"


def live_weekly_snapshot(warning_percent=4, stop_percent=2):
    """Call only initialize and the read-only rateLimits endpoint; emit no account IDs."""
    process = subprocess.Popen(
        ["codex", "app-server", "--stdio"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, text=True, bufsize=1, start_new_session=True)
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)

    def send(message):
        process.stdin.write(json.dumps(message) + "\n")
        process.stdin.flush()

    def response(request_id):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if not selector.select(1):
                continue
            line = process.stdout.readline()
            if not line:
                raise RuntimeError("quota endpoint closed before responding")
            row = json.loads(line)
            if row.get("id") == request_id:
                if "error" in row:
                    raise RuntimeError("quota endpoint returned an error")
                return row["result"]
        raise TimeoutError("quota endpoint did not respond within 20 seconds")

    try:
        send({"id": 1, "method": "initialize", "params": {
            "clientInfo": {"name": "connectplay-quota-check", "version": "1.0"},
            "capabilities": {"experimentalApi": True}}})
        response(1)
        send({"method": "initialized", "params": {}})
        send({"id": 2, "method": "account/rateLimits/read", "params": {}})
        result = response(2)
        limits = result.get("rateLimitsByLimitId", {}).get("codex") or result["rateLimits"]
        if limits.get("limitId") != "codex":
            raise ValueError("quota response does not identify the Codex allowance")
        windows = [limits.get(name) for name in ("primary", "secondary")]
        weekly = [row for row in windows if isinstance(row, dict)
                  and row.get("windowDurationMins") == 10080]
        if not weekly:
            raise ValueError("quota response has no weekly window")
        used = max(float(row["usedPercent"]) for row in weekly)
        if not 0 <= used <= 100:
            raise ValueError("quota response has an invalid usage percentage")
        remaining = 100 - used
        return {"observed_utc": datetime.now(UTC).isoformat(), "age_seconds": 0,
                "used_percent": used, "remaining_percent": remaining,
                "window_minutes": 10080,
                "policy": policy_for_remaining(remaining, warning_percent, stop_percent),
                "warning_remaining_percent": warning_percent,
                "stop_remaining_percent": stop_percent,
                "source": "local Codex app-server account/rateLimits/read",
                "snapshot_only": True, "live_api_read": True, "controls_other_sessions": False}
    finally:
        selector.close()
        process.stdin.close()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)
        process.stdout.close()


def weekly_snapshot(path, now=None, warning_percent=4, stop_percent=2):
    now = datetime.now(UTC) if now is None else now
    length = path.stat().st_size
    found = None
    for tail_bytes in (1024**2, 8 * 1024**2):
        with path.open("rb") as stream:
            stream.seek(max(0, length - tail_bytes))
            lines = stream.read().decode(errors="replace").splitlines()
        for line in reversed(lines):
            try:
                row = json.loads(line)
            except ValueError:
                continue
            payload = row.get("payload", {})
            limits = payload.get("rate_limits")
            if payload.get("type") != "token_count" or not isinstance(limits, dict):
                continue
            if limits.get("limit_id") != "codex":
                continue
            windows = [limits.get(name) for name in ("primary", "secondary")]
            weekly = [window for window in windows if isinstance(window, dict)
                      and window.get("window_minutes") == 7 * 24 * 60]
            if not weekly:
                continue
            used = max(float(window["used_percent"]) for window in weekly)
            if not 0 <= used <= 100:
                continue
            observed = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
            remaining = 100 - used
            age = (now - observed).total_seconds()
            policy = policy_for_remaining(remaining, warning_percent, stop_percent)
            found = {"observed_utc": observed.isoformat(), "age_seconds": round(age, 3),
                     "used_percent": used, "remaining_percent": remaining,
                     "window_minutes": 10080, "policy": policy,
                     "warning_remaining_percent": warning_percent,
                     "stop_remaining_percent": stop_percent, "source": str(path),
                     "snapshot_only": True, "controls_other_sessions": False}
            if age > 900 or age < -60:
                found["policy"] = "unknown_stale_snapshot"
            break
        if found is not None or length <= tail_bytes:
            break
    return found or {"policy": "unknown_no_weekly_snapshot", "source": str(path)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true",
                        help="Read current account quota through the local app server")
    parser.add_argument("--thread", default=os.environ.get("CODEX_THREAD_ID"))
    parser.add_argument("--sessions-root", type=Path, default=Path.home() / ".codex/sessions")
    parser.add_argument("--warning-percent", type=float, default=4)
    parser.add_argument("--stop-percent", type=float, default=2)
    args = parser.parse_args()
    if not 0 <= args.stop_percent <= args.warning_percent <= 100:
        parser.error("quota thresholds must satisfy 0 <= stop <= warning <= 100")
    if args.live:
        try:
            report = live_weekly_snapshot(args.warning_percent, args.stop_percent)
        except (OSError, ValueError, KeyError, RuntimeError, TimeoutError) as error:
            report = {"policy": "unknown_live_api_failure", "error_type": type(error).__name__}
        print(json.dumps(report, sort_keys=True))
        return
    if not args.thread or any(character not in "0123456789abcdef-" for character in args.thread):
        parser.error("an explicit hexadecimal thread UUID is required")
    paths = list(args.sessions_root.rglob(f"*{args.thread}.jsonl"))
    if not paths:
        print(json.dumps({"policy": "unknown_no_thread_record"}))
        return
    report = weekly_snapshot(
        max(paths, key=lambda path: path.stat().st_mtime),
        warning_percent=args.warning_percent,
        stop_percent=args.stop_percent,
    )
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
