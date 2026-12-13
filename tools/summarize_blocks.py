"""Merge overlapping search batches without counting retries as new templates."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.block_records import open_records


def summarize(root: Path, parent: Path | None = None):
    best = {}
    batches = []
    for directory in sorted(root.iterdir()):
        if not directory.is_dir() or not (directory / "summary.json").exists():
            continue
        summary = json.loads((directory / "summary.json").read_text(encoding="ascii"))
        batches.append(
            {
                "directory": directory.name,
                "planned": summary["planned"],
                "processed": summary["processed"],
                "completed": summary["completed"],
                "counts": summary["counts"],
            }
        )
        with open_records(directory) as stream:
            for line in stream:
                row = json.loads(line)
                key = row["k"], json.dumps(row["tiling"], sort_keys=True)
                record = {
                    "k": row["k"],
                    "tiling": row["tiling"],
                    "status": row["status"],
                    "batch": directory.name,
                    "case_index": row["case_index"],
                    "area": row["tiling"]["width"] * len(row["tiling"]["profile"]),
                    "max_local_states": summary["limits"]["max_local_states"],
                }
                previous = best.get(key)
                if previous and {previous["status"].split("_")[0], row["status"].split("_")[0]} == {
                    "candidate",
                    "excluded",
                }:
                    raise ValueError("contradictory results for the same template")
                if previous is None or (
                    previous["status"].startswith("unknown_")
                    and (
                        not record["status"].startswith("unknown_")
                        or record["max_local_states"] >= previous["max_local_states"]
                    )
                ):
                    best[key] = record
    g7 = [r for r in best.values() if r["k"] == 7]
    unresolved = sorted(
        (r for r in g7 if r["status"].startswith("unknown_")),
        key=lambda r: (r["area"], json.dumps(r["tiling"], sort_keys=True)),
    )
    by_area = {}
    for area in sorted({r["area"] for r in g7}):
        rows = [r for r in g7 if r["area"] == area]
        by_area[area] = {
            "examined": len(rows),
            "excluded": sum(r["status"].startswith("excluded_") for r in rows),
            "unknown": sum(r["status"].startswith("unknown_") for r in rows),
            "candidate": sum(r["status"] == "candidate" for r in rows),
        }
    report = {
        "schema": "connectplay-block-search-aggregate-v1",
        "batches": batches,
        "g7_distinct_parameter_templates": len(g7),
        "g7_status_counts": dict(Counter(r["status"] for r in g7)),
        "g7_by_area": by_area,
        "unknown_templates": unresolved,
        "note": "Exact parameter duplicates merged; geometric isomorphisms not factored out.",
    }
    if parent is not None:
        raw = parent.read_bytes()
        combined = json.loads(raw)
        pending = []
        updated = 0
        for old in combined["unknown_templates"]:
            key = old["k"], json.dumps(old["tiling"], sort_keys=True)
            new = best.get(key)
            if new is None or new["status"].startswith("unknown_"):
                pending.append(old)
                continue
            counts = combined["g7_status_counts"]
            counts[old["status"]] -= 1
            counts[new["status"]] = counts.get(new["status"], 0) + 1
            area = combined["g7_by_area"][str(old["area"])]
            area["unknown"] -= 1
            area["candidate" if new["status"] == "candidate" else "excluded"] += 1
            updated += 1
        combined["g7_status_counts"] = {k: v for k, v in combined["g7_status_counts"].items() if v}
        combined["unknown_templates"] = pending
        for batch in combined["batches"]:
            batch.setdefault("archive_root", str(parent.parent))
        combined["batches"].extend({**b, "archive_root": str(root)} for b in batches)
        combined["refinement"] = {
            "parent": str(parent),
            "parent_sha256": hashlib.sha256(raw).hexdigest(),
            "newly_decided": updated,
        }
        report = combined
    (root / "aggregate.json").write_text(json.dumps(report, indent=2) + "\n", encoding="ascii")
    print(json.dumps({k: v for k, v in report.items() if k != "unknown_templates"}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--parent", type=Path)
    args = parser.parse_args()
    summarize(args.directory, args.parent)
