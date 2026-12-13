"""Reject oversized or reserved blobs from the Git index.

``.gitignore`` can only filter by path, so it cannot stop a first-level
certificate file from growing past the size a source repository should carry.
This gate is the size half of that policy: run it before every commit and it
fails when the index holds a blob over the limit, or when the staged set as a
whole is too large to belong in ``main``.

Certificates are held to a much tighter per-file limit than source, because the
whole point of the rules in ``.gitignore`` is that ``certificates/`` ships only
its per-round conclusion layer, never run artifacts.

Usage::

    .venv/bin/python scripts/check_staged_blobs.py
    .venv/bin/python scripts/check_staged_blobs.py --max-total 60
    .venv/bin/python scripts/check_staged_blobs.py certificates/defense-round10/aggregate.json
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

MIB = 1024 * 1024

CERTIFICATE_PREFIX = "certificates/"
G4_V1 = "certificates/g4-v1.txt"

DEFAULT_MAX_CERT_FILE = 1 * MIB
DEFAULT_MAX_OTHER_FILE = 4 * MIB
DEFAULT_MAX_TOTAL = 40 * MIB


class GitError(RuntimeError):
    """A git invocation the gate depends on did not succeed."""


def _git(*args: str, input_bytes: bytes | None = None) -> bytes:
    result = subprocess.run(
        ["git", *args],
        input=input_bytes,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        message = result.stderr.decode("utf-8", "replace").strip()
        raise GitError(f"git {' '.join(args)} failed: {message}")
    return result.stdout


def staged_paths() -> list[str]:
    """Return the paths added, copied, modified, or renamed in the index."""
    raw = _git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
    return [chunk.decode("utf-8", "surrogateescape") for chunk in raw.split(b"\0") if chunk]


def blob_sizes(paths: list[str]) -> tuple[dict[str, int], list[str]]:
    """Return staged blob sizes and the paths that have no blob at all.

    A path passed on the command line may not be staged yet, so it has no blob
    in the index; its working-tree size stands in, which is what the index will
    hold once it is added.
    """
    if not paths:
        return {}, []
    request = b"\n".join(f":{path}".encode("utf-8", "surrogateescape") for path in paths)
    raw = _git("cat-file", "--batch-check", input_bytes=request + b"\n")

    sizes: dict[str, int] = {}
    absent: list[str] = []
    for line, path in zip(raw.decode("utf-8", "surrogateescape").splitlines(), paths, strict=False):
        fields = line.split()
        if len(fields) == 3 and fields[1] == "blob":
            sizes[path] = int(fields[2])
            continue
        candidate = Path(path)
        if candidate.is_file():
            sizes[path] = candidate.stat().st_size
        else:
            absent.append(path)
    return sizes, absent


def file_limit(path: str, max_cert_file: int, max_other_file: int) -> int:
    if path == G4_V1:
        return 0
    if path.startswith(CERTIFICATE_PREFIX):
        return max_cert_file
    return max_other_file


def report(paths: list[str], args: argparse.Namespace) -> int:
    sizes, absent = blob_sizes(paths)

    offenders: list[tuple[str, int, int]] = []
    reserved: list[str] = []
    total = 0
    for path, size in sizes.items():
        total += size
        if path == G4_V1:
            reserved.append(path)
            continue
        limit = file_limit(path, args.max_cert_file, args.max_other_file)
        if size > limit:
            offenders.append((path, size, limit))

    for path, size, limit in sorted(offenders, key=lambda item: -item[1]):
        ratio = size / limit if limit else float("inf")
        print(f"OVER  {size / MIB:9.3f} MB  (limit {limit / MIB:.2f} MB, {ratio:.1f}x)  {path}")

    for path in reserved:
        print(f"RESERVED  {path} is preserved material and must not be committed")

    for path in absent:
        print(f"ABSENT  {path} does not exist and is not staged")

    total_limit = args.max_total / MIB
    print(f"\nstaged: {len(sizes)} blobs, {total / MIB:.2f} MB (limit {total_limit:.0f} MB)")

    failed = bool(offenders or reserved or absent)
    if total > args.max_total:
        print(f"OVER  staged total exceeds the limit by {(total - args.max_total) / MIB:.2f} MB")
        failed = True

    if failed:
        print("\nFAIL: the index holds content this repository should not carry.")
    else:
        print("OK: every staged blob is within its limit.")
    return 1 if failed else 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help="paths to check; defaults to everything staged in the index",
    )
    parser.add_argument(
        "--max-cert-file",
        type=int,
        default=DEFAULT_MAX_CERT_FILE,
        help="per-file limit inside certificates/ (bytes)",
    )
    parser.add_argument(
        "--max-other-file",
        type=int,
        default=DEFAULT_MAX_OTHER_FILE,
        help="per-file limit everywhere else (bytes)",
    )
    parser.add_argument(
        "--max-total",
        type=int,
        default=DEFAULT_MAX_TOTAL,
        help="limit for the whole staged set (bytes)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    paths = [str(path) for path in args.paths] if args.paths else staged_paths()
    if not paths:
        print("OK: nothing staged.")
        return 0
    return report(paths, args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except GitError as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(2)
