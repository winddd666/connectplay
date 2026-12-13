"""Collect the declared area-20 geometries and certified cores for period-free windows."""

import argparse
import gzip
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from search_blocks import cases

from connectplay.block_records import open_records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    planned = {}
    for preset in ("shapes", "larger"):
        for k, tiling in cases(preset):
            if tiling.size == 20:
                key = json.dumps([k, asdict(tiling)], sort_keys=True)
                planned[key] = {"k": k, "tiling": asdict(tiling), "area": 20,
                                "status": "unknown_window"}
    sources = [
        "defense-round7/remote/final/deep-*",
        "defense-round7/remote/structural-fixed/deep-*",
        "defense-round6/remote/screen/deep-*", "defense-round6/remote/deep/deep-*",
        "defense-round5/frontier20-screen", "defense-round5/deep-*",
        "defense-round2/larger", "defense-round2/shapes-screen", "defense-round2/shapes",
    ]
    args.output.mkdir(parents=True, exist_ok=True)
    seed_dir = args.output / "seeds"
    seed_dir.mkdir(exist_ok=True)
    seeds = {}
    for pattern in sources:
        for directory in sorted(Path("certificates").glob(pattern)):
            with open_records(directory) as stream:
                for row in map(json.loads, stream):
                    key = json.dumps([row["k"], row["tiling"]], sort_keys=True)
                    if (key not in planned or key in seeds
                            or not row["status"].startswith("excluded")):
                        continue
                    name = f"{len(seeds):03d}.json.gz"
                    raw = gzip.compress(json.dumps(row, separators=(",", ":")).encode(),
                                        compresslevel=1, mtime=0)
                    (seed_dir / name).write_bytes(raw)
                    seeds[key] = {"file": name, "sha256": hashlib.sha256(raw).hexdigest(),
                                  "cores": len(row["cores"]), "source": str(directory),
                                  "case_index": row["case_index"]}
    if planned.keys() != seeds.keys():
        raise ValueError(f"missing excluded source records: {planned.keys() - seeds.keys()}")
    (seed_dir / "index.json").write_text(json.dumps(seeds, indent=2) + "\n")
    report = {"schema": "connectplay-window-frontier-v1",
              "unknown_templates": list(planned.values()),
              "scope": "Fixed geometric band tilings; no periodicity imposed on block defenses."}
    (args.output / "frontier.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"geometries": len(planned),
                      "seed_cores": sum(s["cores"] for s in seeds.values())}))


if __name__ == "__main__":
    main()
