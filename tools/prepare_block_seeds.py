"""Export one replayable seed per unresolved template from complete shard records."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from connectplay.block_records import open_records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    index = {}
    for directory in sorted(args.source.glob("deep-*")):
        with open_records(directory) as stream:
            for row in map(json.loads, stream):
                if not row["status"].startswith("unknown_"):
                    continue
                key = json.dumps([row["k"], row["tiling"]], sort_keys=True)
                if key in index:
                    raise ValueError("duplicate seed template")
                name = f"{len(index):03d}.json.gz"
                raw = gzip.compress(json.dumps(row, separators=(",", ":")).encode(), mtime=0)
                (args.output / name).write_bytes(raw)
                index[key] = {"file": name, "sha256": hashlib.sha256(raw).hexdigest(),
                              "cores": len(row["cores"])}
    (args.output / "index.json").write_text(json.dumps(index, indent=2) + "\n")
    print(json.dumps({"templates": len(index), "cores": sum(v["cores"] for v in index.values())}))


if __name__ == "__main__":
    main()
