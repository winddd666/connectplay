"""Extract the 70 historical 28/30/32-cell questions with their original provenance."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.block_search import BandTiling


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def make_frontier(aggregate_path, archive_path):
    aggregate_raw, archive_raw = aggregate_path.read_bytes(), archive_path.read_bytes()
    aggregate = json.loads(aggregate_raw)
    records = [json.loads(line) for line in archive_raw.splitlines()]
    by_index = {record["case_index"]: (i, record) for i, record in enumerate(records)}
    if len(by_index) != len(records):
        raise ValueError("duplicate legacy case index")
    cases = []
    for parent_index, record in enumerate(aggregate["unknown_templates"]):
        if record["area"] not in (28, 30, 32):
            continue
        line_index, original = by_index[record["case_index"]]
        tiling = BandTiling.from_dict(record["tiling"])
        if (record["batch"] != "larger" or record["k"] != 7
                or tiling.size != record["area"] or original["k"] != record["k"]
                or original["status"] != record["status"]
                or not original["status"].startswith("unknown_")
                or BandTiling.from_dict(original["tiling"]) != tiling):
            raise ValueError("aggregate-to-original frontier mapping mismatch")
        cases.append({
            "name": f"area{tiling.size}-legacy{record['case_index']:03d}",
            "area": tiling.size, "k": record["k"], "tiling": record["tiling"],
            "initial_certificates": [],
            "parent": {
                "aggregate_unknown_index": parent_index,
                "archive_line_index": line_index,
                "legacy_case_index": record["case_index"],
                "max_local_states": record["max_local_states"],
                "aggregate_record": record,
                "legacy_record": original,
                "legacy_record_sha256": digest(json.dumps(
                    original, sort_keys=True, separators=(",", ":")).encode()),
            },
        })
    keys = {(case["k"], json.dumps(case["tiling"], sort_keys=True)) for case in cases}
    counts = dict(sorted(Counter(str(case["area"]) for case in cases).items()))
    if len(keys) != 70 or len(cases) != 70 or counts != {"28": 20, "30": 30, "32": 20}:
        raise ValueError("historical frontier is not the expected 70 distinct configurations")
    return {
        "schema": "connectplay-large-area-frontier-v1", "count": len(cases),
        "by_area": counts, "sources": {
            "aggregate": {"path": str(aggregate_path), "sha256": digest(aggregate_raw)},
            "archive": {"path": str(archive_path), "sha256": digest(archive_raw)},
        },
        "scope": "Exactly the historical 70 unresolved parameter configurations; "
                 "not an exhaustive family of large tilings.",
        "cases": cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--aggregate", type=Path,
                        default=Path("certificates/defense-round10/aggregate.json"))
    parser.add_argument("--archive", type=Path,
                        default=Path("certificates/defense-round2/larger/results.jsonl"))
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    expected = make_frontier(args.aggregate, args.archive)
    if args.verify:
        if json.loads(args.output.read_text()) != expected:
            raise ValueError("frontier differs from its independently read parent records")
    else:
        if args.output.exists():
            parser.error("output must be a new file")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(expected, indent=2) + "\n")
    print(json.dumps({"verified": True, "count": expected["count"],
                      "by_area": expected["by_area"],
                      "sha256": digest(args.output.read_bytes())}))


if __name__ == "__main__":
    main()
