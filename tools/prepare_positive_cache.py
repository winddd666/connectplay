"""Hash-bind and replay complete potential64 sources, then export native hints."""

import argparse
import gzip
import hashlib
import json
import resource
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

from connectplay.positive_cache import (
    MAX_ROWS,
    build_positive_cache,
    check_native_cache,
    write_native_cache,
)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--max-rows", type=int, default=MAX_ROWS)
    parser.add_argument("--max-source-mib", type=int, default=512)
    parser.add_argument("--memory-gib", type=int, default=32)
    args = parser.parse_args()
    if not 0 <= args.max_rows <= MAX_ROWS or args.max_source_mib < 1 or args.memory_gib < 1:
        parser.error("invalid positive cache setup limits")
    limit = args.memory_gib * 1024**3
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    args.output.mkdir(parents=True, exist_ok=False)
    started = monotonic()
    manifest_bytes = args.manifest.read_bytes()
    manifest = json.loads(manifest_bytes)
    if not 1 <= len(manifest["sources"]) <= 2:
        raise ValueError("initial cache prototype requires one or two complete sources")
    project = Path(__file__).resolve().parents[1]
    source_names = ("src/connectplay/positive_cache.py", "src/connectplay/wide_residual.py",
                    "tools/prepare_positive_cache.py")
    code_hashes = {name: digest(project / name) for name in source_names}
    for name, expected in code_hashes.items():
        raw = (project / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("cache setup source changed before snapshot")
        path = args.output / "source" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
    bindings = []

    def certificates():
        for index, entry in enumerate(manifest["sources"]):
            cert_path = (args.manifest.parent / entry["certificate"]).resolve(strict=True)
            report_path = (args.manifest.parent / entry["verification"]).resolve(strict=True)
            if digest(cert_path) != entry["certificate_sha256"]:
                raise ValueError("positive source proof hash mismatch")
            raw_report = report_path.read_bytes()
            if hashlib.sha256(raw_report).hexdigest() != entry["verification_sha256"]:
                raise ValueError("positive source verification hash mismatch")
            previous = json.loads(raw_report)
            if (previous.get("verified") is not True or
                    previous.get("output_file_sha256") != entry["certificate_sha256"]):
                raise ValueError("positive source verification does not bind the proof")
            with gzip.open(cert_path, "rb") as stream:
                raw = stream.read(args.max_source_mib * 1024**2 + 1)
            if len(raw) > args.max_source_mib * 1024**2:
                raise ValueError("positive source decompressed size limit exceeded")
            proof = json.loads(raw)
            del raw
            binding = {**entry, "certificate": str(cert_path), "verification": str(report_path),
                       "source_index": index, "certificate_bytes": cert_path.stat().st_size}
            bindings.append(binding)
            with (args.output / f"source-{index:02d}-verification.json").open("xb") as stream:
                stream.write(raw_report)
            yield proof

    def progress(report):
        write_new(args.output / f"source-{report['source_index']:02d}-replay.json", report)
        print(json.dumps({"event": "source_independently_replayed", **report}), flush=True)

    try:
        cache = build_positive_cache(certificates(), max_rows=args.max_rows, progress=progress)
        cache["source_bindings"] = bindings
        native_path = args.output / "positive-cache.txt"
        write_native_cache(native_path, cache["entries"])
        check_native_cache(native_path, cache["entries"])
        cache_path = args.output / "positive-cache.json.gz"
        with cache_path.open("xb") as stream, gzip.GzipFile(
            fileobj=stream, filename="", mode="wb", compresslevel=1, mtime=0
        ) as compressed:
            compressed.write(json.dumps(cache, separators=(",", ":")).encode())
        if digest(args.manifest) != hashlib.sha256(manifest_bytes).hexdigest():
            raise ValueError("positive source manifest changed")
        for binding in bindings:
            if digest(binding["certificate"]) != binding["certificate_sha256"] or (
                    digest(binding["verification"]) != binding["verification_sha256"]):
                raise ValueError("positive source changed during cache preparation")
        if any(digest(project / name) != sha for name, sha in code_hashes.items()):
            raise ValueError("positive cache setup implementation changed")
        report = {"schema": "connectplay-positive-cache-setup-v1", "verified": True,
                  "finished_utc": datetime.now(UTC).isoformat(),
                  "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
                  "source_bindings": bindings, "source_replays": cache["source_replays"],
                  "statistics": cache["statistics"], "sources": code_hashes,
                  "native_cache_sha256": digest(native_path),
                  "native_cache_bytes": native_path.stat().st_size,
                  "provenance_cache_sha256": digest(cache_path),
                  "seconds": monotonic() - started,
                  "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  "final_new_game_proof_must_be_replayed_without_cache": True}
        write_new(args.output / "result.json", report)
        print(json.dumps(report), flush=True)
    except Exception as error:
        write_new(args.output / "failure.json", {"verified": False, "error": repr(error),
                  "seconds": monotonic() - started, "all_artifacts_retained": True})
        raise


if __name__ == "__main__":
    main()
