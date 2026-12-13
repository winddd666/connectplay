"""Convert a bound positive residual proof to pairing leaves and independently replay it."""

import argparse
import gzip
import hashlib
import json
import resource
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

from connectplay.pairing_residual import compress_defense, replay_pairing_residual


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--source-verification", type=Path, required=True)
    parser.add_argument("--pairing-nodes", type=int, default=128)
    parser.add_argument("--seconds", type=float, default=300)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    args = parser.parse_args()
    started = monotonic()
    if args.seconds <= 0 or args.pairing_nodes < 0 or args.max_states < 1:
        parser.error("positive conversion budgets are required")
    if digest(args.source) != args.source_sha256:
        raise ValueError("source proof changed")
    verification_bytes = args.source_verification.read_bytes()
    verification_sha256 = hashlib.sha256(verification_bytes).hexdigest()
    previous = json.loads(verification_bytes)
    if not previous.get("verified") or previous.get("output_file_sha256") != args.source_sha256:
        raise ValueError("source proof lacks its matching independent verification report")
    with gzip.open(args.source, "rt") as stream:
        source = json.load(stream)
    args.output.mkdir(parents=True, exist_ok=False)
    project = Path(__file__).resolve().parents[1]
    names = ["tools/compress_residual_pairing.py", "src/connectplay/pairing_residual.py",
             "src/connectplay/wide_residual.py"]
    sources = {name: digest(project / name) for name in names}
    config = {"utc": datetime.now(UTC).isoformat(), "source": str(args.source.resolve()),
              "source_sha256": args.source_sha256,
              "source_verification_sha256": verification_sha256,
              "source_format": source["format"], "source_choice_rows": len(source["choices"]),
              "size": source["size"], "targets": source["targets"], "sources": sources,
              "pairing_nodes": args.pairing_nodes, "max_states": args.max_states,
              "conversion_seconds_budget": args.seconds,
              "source_previously_replayed": True, "source_replayed_this_call": False,
              "game_search_calls": 0, "originals_retained": True}
    write_new(args.output / "config.json", config)
    with (args.output / "source-verification.json").open("xb") as stream:
        stream.write(verification_bytes)
    for name in names:
        path = args.output / "source" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write((project / name).read_bytes())
    try:
        proof = compress_defense(source["size"], source["targets"], source,
                                 pairing_nodes=args.pairing_nodes, max_states=args.max_states,
                                 deadline=started + args.seconds)
        converted = monotonic()
        path = args.output / "certificate.json.gz"
        with path.open("xb") as stream, gzip.GzipFile(
            fileobj=stream, filename="", mode="wb", mtime=0, compresslevel=1
        ) as compressed:
            compressed.write(json.dumps(proof, separators=(",", ":")).encode())
        before_replay = monotonic()
        stats = {}
        replay_pairing_residual(source["size"], source["targets"], proof, True, stats=stats)
        if (digest(args.source) != args.source_sha256
                or digest(args.source_verification) != verification_sha256 or any(
            digest(project / name) != expected for name, expected in sources.items()
        )):
            raise ValueError("bound source or implementation changed during conversion")
        report = {**config, "verified": True, "output_format": proof["format"],
                  "output_file_sha256": digest(path), "output_file_bytes": path.stat().st_size,
                  "source_file_bytes": args.source.stat().st_size,
                  "conversion_seconds": converted - started,
                  "output_replay_seconds": monotonic() - before_replay,
                  "whole_seconds": monotonic() - started,
                  "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, **stats}
        write_new(args.output / "result.json", report)
        print(json.dumps(report), flush=True)
    except Exception as error:
        write_new(args.output / "failure.json", {
            "verified": False, "error": repr(error), "artifacts_retained": True,
            "seconds": monotonic() - started})
        raise


if __name__ == "__main__":
    main()
