"""Checkpoint exact original-pool certificate identities without replaying games."""

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
from time import monotonic

from connectplay.label_transport import semantic_sha256, target_family
from connectplay.proof_pool_identity import JsonStream


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, row):
    with path.open("x") as stream:
        json.dump(row, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pool", type=Path)
    parser.add_argument("pool_sha256")
    parser.add_argument("output", type=Path)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--seconds", type=float, default=75)
    args = parser.parse_args()
    if not 0 < args.seconds <= 100:
        parser.error("each local identity chunk must be bounded by 100 seconds")
    args.output.mkdir(parents=True)
    args.pool = args.pool.resolve()
    started = monotonic()
    if digest(args.pool) != args.pool_sha256:
        raise ValueError("original complete pool bytes differ")
    offset, count, metadata, rows = 0, None, {}, []
    resume_binding = None
    if args.resume is not None:
        previous_raw = args.resume.read_bytes()
        previous = json.loads(previous_raw)
        if (
            previous["pool_file"] != str(args.pool)
            or previous["pool_sha256"] != args.pool_sha256
            or previous["complete"]
        ):
            raise ValueError("resume checkpoint belongs to another or completed pool")
        for row in previous["certificates"]:
            if digest(Path(row["path"])) != row["sha256"]:
                raise ValueError("a previous certificate identity was modified")
        offset, count = previous["next_offset"], len(previous["certificates"])
        metadata, rows = previous["pool_metadata"], previous["certificates"]
        resume_binding = {
            "path": str(args.resume.resolve()),
            "sha256": hashlib.sha256(previous_raw).hexdigest(),
        }
    complete = True
    with gzip.open(args.pool, "rb") as compressed:
        compressed.seek(offset)
        with io.TextIOWrapper(compressed, encoding="ascii", newline="") as stream:
            reader = JsonStream(stream, offset=offset)
            for index, certificate, next_offset in reader.object_array(
                resume_count=count, metadata=metadata
            ):
                if index != len(rows) or not isinstance(certificate, dict):
                    raise ValueError("certificate sequence differs")
                targets = list(target_family(24, certificate["targets"]))
                current = {
                    "pool_index": index,
                    "size": 24,
                    "targets": targets,
                    "original_targets": certificate["targets"],
                    "certificate_semantic_sha256": semantic_sha256(certificate),
                    "checked_states": certificate.get("checked_states"),
                    "certificate_top_level_keys": sorted(certificate),
                    "ordinary_full_proof_retained_in": str(args.pool),
                    "ordinary_full_pool_sha256": args.pool_sha256,
                    "safety_established_by_this_scan": False,
                }
                path = args.output / f"certificate-{index:04d}.json"
                write_new(path, current)
                rows.append({"path": str(path.resolve()), "sha256": digest(path)})
                offset = next_offset
                del certificate
                if monotonic() - started >= args.seconds:
                    complete = False
                    break
    if digest(args.pool) != args.pool_sha256:
        raise ValueError("original pool changed while extracting exact identities")
    if complete and (
        metadata.get("size") != 24
        or metadata.get("schema") != ("connectplay-local-defense-pool-v1")
    ):
        raise ValueError("source pool schema or board size differs")
    result = {
        "schema": "connectplay-original-proof-pool-identities-v1",
        "pool_file": str(args.pool),
        "pool_sha256": args.pool_sha256,
        "pool_bytes": args.pool.stat().st_size,
        "complete": complete,
        "next_offset": offset,
        "pool_metadata": metadata,
        "certificates": rows,
        "resume_binding": resume_binding,
        "seconds": monotonic() - started,
        "source_files": {
            str(path.resolve()): digest(path)
            for path in (
                Path(__file__),
                Path(__file__).resolve().parents[1] / "src/connectplay/proof_pool_identity.py",
                Path(__file__).resolve().parents[1] / "src/connectplay/label_transport.py",
            )
        },
        "original_proofs_replayed_in_this_scan": False,
        "admission_requires_previous_full_verification_binding": True,
    }
    write_new(args.output / "result.json", result)
    print(
        json.dumps(
            {
                "complete": complete,
                "certificates": len(rows),
                "seconds": result["seconds"],
                "next_offset": offset,
                "result_sha256": digest(args.output / "result.json"),
            }
        )
    )


if __name__ == "__main__":
    main()
