"""Compress one immutable residual-v1 defense without solving a new game."""

import argparse
import gzip
import hashlib
import json
import resource
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

from connectplay.potential_compression import compress_residual_certificate


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--input-sha256", required=True)
    parser.add_argument("--selector", default="[]", help="JSON list selecting the old proof object")
    parser.add_argument("--expected-states", type=int)
    args = parser.parse_args()
    if digest(args.input) != args.input_sha256:
        raise ValueError("source file differs from the explicitly bound SHA-256")
    selector = json.loads(args.selector)
    if not isinstance(selector, list) or any(type(item) not in (str, int) for item in selector):
        raise ValueError("proof selector must be a JSON list of keys and indices")
    args.output.mkdir(parents=True)
    project = Path(__file__).resolve().parents[1]
    report = {"schema": "connectplay-potential-compression-result-v1",
              "started_utc": datetime.now(UTC).isoformat(),
              "source_path": str(args.input.resolve(strict=True)), "selector": selector,
              "source_file_sha256": args.input_sha256,
              "source_file_bytes": args.input.stat().st_size,
              "expected_source_states": args.expected_states,
              "sources": {name: digest(project / name) for name in (
                  "tools/compress_residual_potential.py",
                  "src/connectplay/potential_compression.py",
                  "src/connectplay/block_residual.py", "src/connectplay/wide_residual.py")}}
    write_new(args.output / "config.json", report)
    started = monotonic()
    opener = gzip.open if args.input.suffix == ".gz" else Path.open
    with opener(args.input, "rt") as stream:
        record = json.load(stream)
    for field in selector:
        record = record[field]
    proof, measurements = compress_residual_certificate(
        record["size"], record["targets"], record, expected_states=args.expected_states)
    report.update(measurements)
    report.update(size=record["size"], targets=record["targets"])
    output = args.output / "certificate.json.gz"
    with gzip.open(output, "xt", compresslevel=6) as stream:
        json.dump(proof, stream, separators=(",", ":"))
        stream.write("\n")
    if digest(args.input) != args.input_sha256:
        raise ValueError("source file changed during the independently checked conversion")
    report.update(output_file_sha256=digest(output), output_file_bytes=output.stat().st_size,
                  seconds=monotonic() - started,
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  finished_utc=datetime.now(UTC).isoformat(), verified=True)
    write_new(args.output / "result.json", report)
    print(json.dumps({k: value for k, value in report.items() if k not in ("targets", "sources")}),
          flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
