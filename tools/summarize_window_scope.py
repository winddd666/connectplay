"""Merge only period-free geometric/window exclusions on the declared shape family."""

import argparse
import json
from collections import Counter
from pathlib import Path

from connectplay.block_records import open_records


def key(row):
    return json.dumps([row["k"], row["tiling"]], sort_keys=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geometry", type=Path, required=True)
    parser.add_argument("--windows", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = {}
    with (args.geometry / "results.jsonl").open() as stream:
        for index, row in enumerate(map(json.loads, stream)):
            identity = key(row)
            if identity in rows:
                raise ValueError("duplicate geometry")
            rows[identity] = {
                **row, "evidence": [{"directory": str(args.geometry), "case_index": index,
                                     "status": row["status"]}],
            }
    batches = []
    for batch in args.windows:
        seen = set()
        counts = Counter()
        zero_round_timeouts = recursive_hits = local_calls = 0
        for directory in sorted(batch.glob("deep-*")):
            with open_records(directory) as stream:
                for row in map(json.loads, stream):
                    if row.get("window") is None:
                        raise ValueError("periodic-strategy records cannot certify this scope")
                    identity = key(row)
                    if identity not in rows or identity in seen:
                        raise ValueError("unexpected or duplicate window geometry")
                    seen.add(identity)
                    counts[row["status"]] += 1
                    zero_round_timeouts += (
                        row["status"] == "unknown_template_time" and row["rounds"] == 0
                    )
                    recursive_hits += row.get("recursive_hits", 0)
                    local_calls += row.get("local_calls", 0)
                    target = rows[identity]
                    target["evidence"].append({
                        "directory": str(directory), "case_index": row["case_index"],
                        "status": row["status"], "window": row["window"],
                    })
                    if not target["status"].startswith("excluded"):
                        target["status"] = row["status"]
        run = json.loads((batch / "remote-run.json").read_text())
        if len(seen) != run["templates"]:
            raise ValueError("window batch coverage mismatch")
        batches.append({"directory": str(batch), "templates": len(seen), "counts": counts,
                        "zero_round_timeouts": zero_round_timeouts,
                        "recursive_hits": recursive_hits, "local_calls": local_calls})
    counts = Counter(row["status"] for row in rows.values())
    by_width = {}
    unknown = []
    for row in rows.values():
        state = "excluded" if row["status"].startswith("excluded") else "unknown"
        by_width.setdefault(row["tiling"]["width"], Counter())[state] += 1
        if state == "unknown":
            unknown.append({k: row[k] for k in ("k", "area", "tiling", "status", "evidence")})
    result = {
        "schema": "connectplay-window-scope-v1",
        "scope": json.loads((args.geometry / "summary.json").read_text())["scope"],
        "templates": len(rows), "excluded": len(rows) - len(unknown), "unknown": len(unknown),
        "counts": counts, "by_width": by_width, "batches": batches,
        "unknown_templates": unknown,
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    evidence = args.output.with_suffix(".jsonl")
    with evidence.open("w") as stream:
        for row in rows.values():
            stream.write(json.dumps(row, separators=(",", ":")) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "unknown_templates"}, indent=2))


if __name__ == "__main__":
    main()
