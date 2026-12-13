"""Solve one local type of the alternating-diagonal strip construction."""

import argparse
import gzip
import hashlib
import json
import os
import resource
import subprocess
import threading
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

from connectplay.pairing_residual import FORMAT, replay_pairing_residual
from connectplay.strip_periodic import (
    reflect_x_mask,
    strip_targets_for_corners,
    verify_periodic_strip_coverage,
)

A_CORNERS = frozenset(("upper_left", "lower_right"))
B_CORNERS = frozenset(("upper_right", "lower_left"))


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=int, required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--native-source", type=Path,
                        default=Path(__file__).with_name("local_game_pairing_dfpn_v2.cpp"))
    parser.add_argument("--max-states", type=int, default=50_000_000)
    parser.add_argument("--seconds", type=float, default=1200)
    parser.add_argument("--pairing-nodes", type=int, default=128)
    parser.add_argument("--order-seed", type=int, default=8)
    args = parser.parse_args()
    if (
        args.max_states < 0
        or args.seconds <= 0
        or not 0 <= args.pairing_nodes <= 100000
        or not 0 <= args.order_seed <= 2**64 - 1
    ):
        raise ValueError("invalid search budget")
    args.output.mkdir(parents=True)
    targets = strip_targets_for_corners(args.width, A_CORNERS)
    reflected_targets = strip_targets_for_corners(args.width, B_CORNERS)
    transported = tuple(sorted(reflect_x_mask(args.width, mask) for mask in targets))
    reflection_checked = transported == tuple(sorted(reflected_targets))
    if not reflection_checked:
        raise ValueError("diagonal local types are not reflection isomorphic")
    coverage = verify_periodic_strip_coverage(args.width, (A_CORNERS, B_CORNERS))
    if not coverage["complete"]:
        raise ValueError("alternating diagonal period does not cover every physical seven-line")
    target_bytes = json.dumps(list(targets), separators=(",", ":")).encode()
    report = {"schema": "connectplay-strip-diagonal-periodic-result-v1",
              "started_utc": datetime.now(UTC).isoformat(), "width": args.width,
              "height": 4, "size": 4 * args.width, "corner_class": "diagonal",
              "solved_local_type": "A",
              "local_corners": sorted(A_CORNERS),
              "reflected_local_corners": sorted(B_CORNERS),
              "corner_period": [sorted(A_CORNERS), sorted(B_CORNERS)],
              "reflection_transport_checked": reflection_checked,
              "targets": list(targets), "targets_sha256": hashlib.sha256(target_bytes).hexdigest(),
              "reflected_targets": list(reflected_targets),
              "native_sha256": digest(args.native), "status": "not_started",
              "native_source_path": str(args.native_source.resolve(strict=True)),
              "native_source_sha256": digest(args.native_source),
              "proof_checked": False, "full_g7_defense": False,
              "max_states": args.max_states, "native_wall_seconds": args.seconds,
              "pairing_nodes": args.pairing_nodes,
              "order_seed": args.order_seed,
              "scope": "alternating diagonal A/B blocks in the fixed width-by-4 partition",
              "unknown_is_not_exclusion": True, "sources": {}}
    project = Path(__file__).resolve().parents[1]
    for name in ("tools/solve_strip_diagonal_periodic.py",
                 "src/connectplay/wide_residual.py", "src/connectplay/strip_defense.py",
                 "src/connectplay/strip_periodic.py", "src/connectplay/pairing_residual.py",
                 "tools/residual_pairing.hpp"):
        report["sources"][name] = digest(project / name)
    native_source = args.native_source.resolve(strict=True)
    native_source_name = (str(native_source.relative_to(project))
                          if native_source.is_relative_to(project) else str(native_source))
    report["sources"][native_source_name] = report["native_source_sha256"]
    write_new(args.output / "config.json", report)
    write_new(args.output / "geometric-coverage.json", coverage)
    started = monotonic()
    output_path = args.output / "native-output.json.gz"
    request_values = [args.width * 4, args.max_states, 2, len(targets), *targets]
    request = " ".join(map(str, request_values)) + "\n"
    pump_errors = []
    with (args.output / "native.stderr").open("xb") as stderr:
        process = subprocess.Popen([str(args.native.resolve())], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=stderr,
                                   env={**os.environ,
                                        "CONNECTPLAY_PAIRING_NODES": str(args.pairing_nodes),
                                        "CONNECTPLAY_ORDER_SEED": str(args.order_seed)})

        def preserve_output():
            try:
                with gzip.open(output_path, "xb", compresslevel=1) as stream:
                    while chunk := process.stdout.read(1024 * 1024):
                        stream.write(chunk)
            except Exception as error:
                pump_errors.append(repr(error))
            finally:
                process.stdout.close()

        pump = threading.Thread(target=preserve_output, daemon=True)
        pump.start()
        try:
            process.stdin.write(request.encode())
            process.stdin.close()
            process.wait(timeout=args.seconds)
        except subprocess.TimeoutExpired:
            # The exact Popen child is ours and has not yet been reaped.
            process.kill()
            process.wait()
            report["status"] = "unknown_native_time_limit"
        except Exception:
            if process.poll() is None:
                process.kill()
                process.wait()
            raise
        finally:
            pump.join()
    report["native_seconds"] = monotonic() - started
    report["native_exit_code"] = process.returncode
    report["native_output_sha256"] = digest(output_path)
    try:
        if pump_errors:
            raise RuntimeError("native output preservation failed: " + "; ".join(pump_errors))
        if report["status"] == "unknown_native_time_limit":
            return_code = 0
        elif process.returncode:
            report["status"] = "native_process_failure"
            return_code = 1
        else:
            with gzip.open(output_path, "rt") as stream:
                native = json.load(stream)
            if (
                native.get("algorithm") != "dfpn-pairing64-portfolio-v2"
                or native.get("order_seed") != args.order_seed
            ):
                raise ValueError("unexpected native algorithm or order seed")
            proof_fields = {"choices", "residual_choices", "residual_pairing_leaves"}
            report["native_statistics"] = {k: value for k, value in native.items()
                                           if k not in proof_fields}
            if native["status"] == "unknown":
                report["status"] = "unknown_" + native.get("reason", "state_limit")
                return_code = 0
            elif native["status"] in ("safe", "unsafe"):
                if native.get("certificate_format") != FORMAT:
                    raise ValueError("unexpected native proof format")
                defender = native["status"] == "safe"
                certificate = {"format": FORMAT, "size": 4 * args.width,
                               "targets": list(targets), "defender": defender,
                               "choices": native["residual_choices"],
                               "pairing_leaves": native["residual_pairing_leaves"]}
                replay_start = monotonic()
                states = replay_pairing_residual(4 * args.width, targets, certificate, defender)
                report.update(status=native["status"], proof_checked=True,
                              replayed_states=states, replay_seconds=monotonic() - replay_start,
                              full_g7_defense=(defender and coverage["complete"]
                                               and reflection_checked))
                return_code = 0
            else:
                raise ValueError("invalid native result status")
    except Exception as error:
        report.update(status="verification_or_artifact_failure", error=repr(error))
        return_code = 1
    report["seconds"] = monotonic() - started
    report["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report["finished_utc"] = datetime.now(UTC).isoformat()
    write_new(args.output / "result.json", report)
    printed = {k: value for k, value in report.items() if k not in ("targets", "sources")}
    print(json.dumps(printed), flush=True)
    return return_code


if __name__ == "__main__":
    raise SystemExit(main())
