"""Audit shard coverage and archived replay reports, with portable file digests."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.block_records import open_records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--parent", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check-manifest", type=Path)
    args = parser.parse_args()
    parent_raw = args.parent.read_bytes()
    parent = json.loads(parent_raw)
    run = json.loads((args.directory / "remote-run.json").read_text())
    expected = [r for r in parent["unknown_templates"] if r["area"] == run["area"]]
    counts = Counter()
    hashes = {}
    seen = set()
    cores = seeds = states = 0
    for index in range(run["workers"]):
        directory = args.directory / f"deep-{index:02d}"
        summary = json.loads((directory / "summary.json").read_text())
        verification = json.loads((directory / "verification.json").read_text())
        partition = summary["frontier"].get("partition", {"index": 0, "count": 1})
        assert partition == {"index": index, "count": run["workers"]}
        cases = expected[index::run["workers"]]
        assert summary["frontier"]["cases"] == cases
        assert summary["frontier"]["parent_sha256"] == hashlib.sha256(parent_raw).hexdigest()
        assert summary["completed"] and verification["completed"]
        assert summary["planned"] == summary["processed"] == verification["verified"] == len(cases)
        observed = Counter()
        count = 0
        with open_records(directory) as stream:
            for number, row in enumerate(map(json.loads, stream)):
                assert row["case_index"] == number
                assert row["k"] == cases[number]["k"] and row["tiling"] == cases[number]["tiling"]
                key = json.dumps([row["k"], row["tiling"]], sort_keys=True)
                assert key not in seen
                seen.add(key)
                for flag in ("triple_forks", "centered_forks", "forcing_forks",
                             "recursive_forks", "structural_only"):
                    assert row.get(flag, False) == summary.get(flag, False)
                assert row.get("window") == summary.get("window")
                assert row.get("minimize_states") == summary["limits"].get("minimize_states")
                observed[row["status"]] += 1
                count += 1
                cores += len(row["cores"])
                assert 0 <= row.get("seed_cores", 0) <= len(row["cores"])
                seeds += row.get("seed_cores", 0)
                states += sum(c["checked_states"] for c in row["cores"])
        assert count == len(cases) and observed == summary["counts"] == verification["counts"]
        counts.update(observed)
        for name in ("results.jsonl.gz", "summary.json", "verification.json"):
            path = directory / name
            hashes[str(path.relative_to(args.directory))] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    assert len(seen) == run["templates"] == len(expected)
    if args.check_manifest:
        assert hashes == json.loads(args.check_manifest.read_text())["hashes"]
    report = {"templates": len(seen), "counts": counts, "cores": cores,
              "seed_cores": seeds, "new_cores": cores - seeds, "replayed_states": states,
              "parent_sha256": hashlib.sha256(parent_raw).hexdigest(), "hashes": hashes}
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "hashes"}, indent=2))


if __name__ == "__main__":
    main()
