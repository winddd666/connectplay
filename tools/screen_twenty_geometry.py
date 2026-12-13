"""Screen connected equal-width row profiles for geometric singleton obstructions.

This family fixes alternating reflected bands and one relative band phase. It
does not enumerate arbitrary polyominoes or arbitrary arrangements of blocks.
"""

import argparse
import hashlib
import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from connectplay.block_geometry import connected_row_tilings, singleton_witness, verify_witness


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    records = args.output / "results.jsonl"
    counts = Counter()
    by_width = {}
    unresolved = []
    planned = 0
    if args.verify:
        with records.open() as stream:
            for tiling in connected_row_tilings():
                row = json.loads(next(stream))
                if row["tiling"] != json.loads(json.dumps(asdict(tiling))):
                    raise ValueError("geometry enumeration mismatch")
                if row["status"] == "excluded_singleton_line":
                    verify_witness(tiling, row["witness"])
                elif row["status"] != "unknown_geometry":
                    raise ValueError("unexpected status")
                counts[row["status"]] += 1
                planned += 1
            if next(stream, None) is not None:
                raise ValueError("unexpected trailing geometry")
        summary = json.loads((args.output / "summary.json").read_text())
        if counts != summary["counts"] or planned != summary["templates"]:
            raise ValueError("summary mismatch")
        if hashlib.sha256(records.read_bytes()).hexdigest() != summary["results_sha256"]:
            raise ValueError("results digest mismatch")
        print(json.dumps({"verified": planned, "counts": counts}), flush=True)
        return
    with records.open("w") as stream:
        for tiling in connected_row_tilings():
            witness = singleton_witness(tiling)
            status = "unknown_geometry" if witness is None else "excluded_singleton_line"
            row = {"k": 7, "area": 20, "tiling": asdict(tiling), "status": status}
            if witness is not None:
                verify_witness(tiling, witness)
                row["witness"] = witness
            else:
                unresolved.append(row)
            stream.write(json.dumps(row, separators=(",", ":")) + "\n")
            counts[status] += 1
            by_width.setdefault(tiling.width, Counter())[status] += 1
            planned += 1
    scope = ("Connected equal-width rows of area 20, normalized first row and reflection; "
             "alternating reflected bands with every relative phase modulo width. "
             "Exclusions hold for arbitrary independent block strategies.")
    report = {"schema": "connectplay-connected-row-geometry-v1", "scope": scope,
              "templates": planned, "counts": counts, "by_width": by_width,
              "results_sha256": hashlib.sha256(records.read_bytes()).hexdigest()}
    (args.output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    (args.output / "frontier.json").write_text(json.dumps(
        {"scope": scope, "unknown_templates": unresolved}, indent=2) + "\n")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
