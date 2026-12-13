"""Verify saved searches: replay local certificates and recheck exclusion clauses."""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from search_blocks import cases

from connectplay.block_records import open_records
from connectplay.block_search import BandTiling, verify_result


def verify(directory: Path, parent: Path | None = None, progress_every: int = 0):
    summary = json.loads((directory / "summary.json").read_text(encoding="ascii"))
    if summary["preset"] == "frontier":
        partition = summary["frontier"].get("partition", {"index": 0, "count": 1})
        if partition["count"] < 1 or not 0 <= partition["index"] < partition["count"]:
            raise ValueError("invalid frontier partition")
        if parent is not None:
            raw = parent.read_bytes()
            if hashlib.sha256(raw).hexdigest() != summary["frontier"]["parent_sha256"]:
                raise ValueError("frontier parent digest mismatch")
            expected = [
                r
                for r in json.loads(raw)["unknown_templates"]
                if r["area"] == summary["frontier"]["area"]
            ]
            expected = expected[partition["index"] :: partition["count"]]
            if expected != summary["frontier"]["cases"]:
                raise ValueError("frontier does not match parent unresolved cases")
        planned = [
            (r["k"], BandTiling.from_dict(r["tiling"])) for r in summary["frontier"]["cases"]
        ]
        if len(set(planned)) != len(planned):
            raise ValueError("duplicate frontier templates")
        if any(t.size != summary["frontier"]["area"] for _, t in planned):
            raise ValueError("frontier contains a different block size")
    else:
        planned = list(cases(summary["preset"]))
    counts = Counter()
    count = 0
    with open_records(directory) as stream:
        for index, line in enumerate(stream):
            result = json.loads(line)
            if result["case_index"] != index:
                raise ValueError("missing, duplicate, or out-of-order experiment")
            k, tiling = planned[index]
            if k != result["k"] or tiling != BandTiling.from_dict(result["tiling"]):
                raise ValueError("experiment does not match declared search family")
            for flag in ("triple_forks", "centered_forks", "forcing_forks",
                         "recursive_forks", "structural_only"):
                if result.get(flag, False) != summary.get(flag, False):
                    raise ValueError("experiment rule flags disagree with summary")
            if result.get("window") != summary.get("window"):
                raise ValueError("experiment window disagrees with summary")
            verify_result(result)
            counts[result["status"]] += 1
            count += 1
            if progress_every > 0 and count % progress_every == 0:
                print(
                    json.dumps({"verified": count, "expected": summary["processed"]}),
                    file=sys.stderr,
                    flush=True,
                )
    if count != summary["processed"] or len(planned) != summary["planned"]:
        raise ValueError("experiment counts mismatch")
    if summary["completed"] != (count == len(planned)) or counts != summary["counts"]:
        raise ValueError("summary does not match verified experiments")
    return {"verified": count, "completed": summary["completed"], "counts": counts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--parent", type=Path)
    parser.add_argument("--progress-every", type=int, default=10)
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, args.parent, args.progress_every), indent=2))
