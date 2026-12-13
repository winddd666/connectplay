"""Freeze the finite loss-directed neighborhood of the 15 joint seeds."""

import argparse
import json
from pathlib import Path
from time import monotonic

from connectplay.target_strengthening import file_sha256, prepare_matrix


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source-root", type=Path, default=Path.cwd())
    parser.add_argument("--frontier", type=Path,
                        default=Path("certificates/defense-joint-v2/structure/double-gap-frontier.json"))
    parser.add_argument("--index", type=Path,
                        default=Path("certificates/defense-joint-v2/structure/"
                                     "cooperative-verified-index.json"))
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be a new file")
    started = monotonic()
    root = args.source_root.resolve()
    matrix = prepare_matrix((root / args.frontier).resolve(), (root / args.index).resolve(), root)
    matrix["preparation_seconds"] = round(monotonic() - started, 6)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(matrix, stream, separators=(",", ":"))
        stream.write("\n")
    print(json.dumps({"path": str(args.output), "sha256": file_sha256(args.output),
                      **matrix["counts"], "seconds": matrix["preparation_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
