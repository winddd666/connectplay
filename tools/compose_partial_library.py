"""Recombine checked local strategies across the exact geometry of each pilot case."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from connectplay.block_coverage import compose_library, verify_partial, verify_repairs
from connectplay.block_search import BandTiling


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--swaps", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    args.output.mkdir(parents=True)
    library, parents, records = [], {}, []
    for path in sorted(args.source.glob("*/result.json.gz")):
        raw = path.read_bytes()
        row = json.loads(gzip.decompress(raw))
        if BandTiling.from_dict(row["tiling"]).size != 12:
            raise ValueError("pilot library expects twelve-cell blocks")
        verify_partial(row)
        verify_repairs(row)
        library.extend(row["certificates"])
        parents[str(path)] = hashlib.sha256(raw).hexdigest()
        records.append((path.parent.name, row))
    if args.swaps:
        raw = args.swaps.read_bytes()
        swaps = json.loads(gzip.decompress(raw))
        parents[str(args.swaps)] = hashlib.sha256(raw).hexdigest()
        for row in swaps["trials"]:
            if row["status"] == "safe":
                library.append({"kind": 0, "targets": row["targets"], "defense": row["choices"],
                                "checked_states": row["checked_states"]})
    summaries = []
    for name, row in records:
        result = compose_library(BandTiling.from_dict(row["tiling"]), row["k"], library)
        verify_partial(result)
        result["parents"] = parents
        result["input_coverage"] = row["coverage"]["covered"]
        archive = gzip.compress(json.dumps(result, separators=(",", ":")).encode(), mtime=0)
        (args.output / (name + ".json.gz")).write_bytes(archive)
        summary = {"case": name, "k": row["k"], "input_coverage": result["input_coverage"],
                   "covered": result["coverage"]["covered"], "total": result["coverage"]["total"],
                   "status": result["status"], "library_size": result["library_size"],
                   "sha256": hashlib.sha256(archive).hexdigest()}
        summaries.append(summary)
        print(json.dumps(summary), flush=True)
    (args.output / "summary.json").write_text(json.dumps(summaries, indent=2) + "\n")


if __name__ == "__main__":
    main()
