"""Run one bound native case and replay its complete proof without cache access."""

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

from connectplay.strip_defense import strip_targets, verify_strip_coverage
from connectplay.wide_residual import FORMAT, _validated_targets, replay_wide_residual


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--cache-sha256")
    parser.add_argument("--cache-result", type=Path)
    parser.add_argument("--cache-result-sha256")
    parser.add_argument("--memory-gib", type=int, default=32)
    args = parser.parse_args()
    if args.memory_gib < 1:
        parser.error("positive memory bound required")
    limit = args.memory_gib * 1024**3
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    supplied = [args.cache, args.cache_sha256, args.cache_result, args.cache_result_sha256]
    if any(supplied) and not all(supplied):
        parser.error("cache requires exact file and independently replayed setup report hashes")
    case_bytes = args.case.read_bytes()
    case = json.loads(case_bytes)
    size, targets = case["size"], case["targets"]
    if type(size) is not int or not 2 <= size <= 64 or size % 2:
        raise ValueError("case board must have 2 to 64 even cells")
    _validated_targets(size, targets)
    if type(case["max_states"]) is not int or case["max_states"] < 0 or case["seconds"] <= 0:
        raise ValueError("invalid case search limits")
    args.output.mkdir(parents=True, exist_ok=False)
    project = Path(__file__).resolve().parents[1]
    bound = {args.case.resolve(): hashlib.sha256(case_bytes).hexdigest(),
             args.native.resolve(): digest(args.native)}
    for name in ("tools/run_positive_cache_case.py", "tools/local_game_positive_cache.cpp",
                 "src/connectplay/wide_residual.py", "src/connectplay/strip_defense.py"):
        bound[project / name] = digest(project / name)
    setup = None
    if args.cache:
        if digest(args.cache) != args.cache_sha256:
            raise ValueError("native cache input changed")
        raw = args.cache_result.read_bytes()
        if hashlib.sha256(raw).hexdigest() != args.cache_result_sha256:
            raise ValueError("cache setup verification changed")
        setup = json.loads(raw)
        if setup.get("verified") is not True or setup["native_cache_sha256"] != args.cache_sha256:
            raise ValueError("cache setup does not bind this native cache")
        bound[args.cache.resolve()] = args.cache_sha256
        bound[args.cache_result.resolve()] = args.cache_result_sha256
    coverage = None
    if "width" in case:
        if size != 4 * case["width"] or set(targets) != set(
                strip_targets(case["width"], case["corner"])):
            raise ValueError("case targets do not match its declared strip geometry")
        coverage = verify_strip_coverage(case["width"], targets)
        if not coverage["complete"]:
            raise ValueError("strip does not protect all actual seven-lines")
        write_new(args.output / "geometric-coverage.json", coverage)
    report = {"schema": "connectplay-positive-cache-case-v1", "case": case,
              "started_utc": datetime.now(UTC).isoformat(), "status": "not_started",
              "cache_enabled": bool(args.cache), "cache_source_replays": (
                  setup["source_replays"] if setup else []),
              "cache_statistics": setup["statistics"] if setup else None,
              "sources": {str(path): sha for path, sha in bound.items()},
              "proof_checked": False, "full_g7_defense": False,
              "independent_checker_uses_cache": False}
    write_new(args.output / "config.json", report)
    request = " ".join(map(str, (size, case["max_states"], 2, len(targets), *targets))) + "\n"
    env = {k: v for k, v in os.environ.items() if k != "CONNECTPLAY_POSITIVE_CACHE_PATH"}
    if args.cache:
        env["CONNECTPLAY_POSITIVE_CACHE_PATH"] = str(args.cache.resolve())
    output_path = args.output / "native-output.json.gz"
    started, pump_errors = monotonic(), []
    with (args.output / "native.stderr").open("xb") as stderr:
        process = subprocess.Popen([str(args.native.resolve())], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=stderr, env=env)

        def preserve_output():
            try:
                with output_path.open("xb") as stream, gzip.GzipFile(
                    fileobj=stream, filename="", mode="wb", compresslevel=1, mtime=0
                ) as compressed:
                    while chunk := process.stdout.read(1024 * 1024):
                        compressed.write(chunk)
            except Exception as error:
                pump_errors.append(repr(error))
            finally:
                process.stdout.close()

        pump = threading.Thread(target=preserve_output, daemon=True)
        pump.start()
        try:
            process.stdin.write(request.encode())
            process.stdin.close()
            process.wait(timeout=case["seconds"])
        except subprocess.TimeoutExpired:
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
    report.update(native_seconds=monotonic() - started, native_exit_code=process.returncode,
                  native_output_sha256=digest(output_path))
    try:
        if pump_errors:
            raise ValueError("failed to preserve complete native proof output")
        if report["status"] == "unknown_native_time_limit":
            return_code = 0
        elif process.returncode:
            report["status"] = "native_process_failure"
            return_code = 1
        else:
            with gzip.open(output_path, "rt") as stream:
                native = json.load(stream)
            report["native_statistics"] = {k: v for k, v in native.items()
                                           if k not in ("choices", "residual_choices")}
            if native["status"] == "unknown":
                report["status"] = "unknown_state_limit"
                return_code = 0
            elif native["status"] in ("safe", "unsafe"):
                if native.get("certificate_format") != FORMAT:
                    raise ValueError("cache run failed to emit a complete ordinary proof")
                defender = native["status"] == "safe"
                certificate = {"format": FORMAT, "size": size, "targets": targets,
                               "defender": defender, "choices": native["residual_choices"]}
                replay_start = monotonic()
                states = replay_wide_residual(size, targets, certificate, defender)
                report.update(status=native["status"], proof_checked=True, replayed_states=states,
                              replay_seconds=monotonic() - replay_start,
                              full_g7_defense=defender and bool(coverage and coverage["complete"]))
                return_code = 0
            else:
                raise ValueError("invalid native status")
        if any(digest(path) != sha for path, sha in bound.items()):
            raise ValueError("bound input, binary or implementation changed during this case")
    except Exception as error:
        report.update(status="verification_or_artifact_failure", proof_checked=False,
                      full_g7_defense=False, error=repr(error))
        return_code = 1
    report.update(seconds=monotonic() - started, finished_utc=datetime.now(UTC).isoformat(),
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    write_new(args.output / "result.json", report)
    print(json.dumps({k: v for k, v in report.items() if k not in ("sources", "case")}), flush=True)
    return return_code


if __name__ == "__main__":
    raise SystemExit(main())
