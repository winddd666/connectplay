"""Audit copied joint-defense batches against their frozen cases and parent strategies."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.joint_defense import verify_joint


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("audit output must be new")
    raw_cases = args.cases.read_bytes()
    cases = json.loads(raw_cases)
    root = Path(__file__).resolve().parents[1]
    actual = sorted(p.name for p in args.directory.glob("case-*") if p.is_dir())
    if actual != [f"case-{i:02d}" for i in range(len(cases))]:
        raise ValueError("batch coverage mismatch")
    results, hashes, counts = [], {}, Counter()
    for index, spec in enumerate(cases):
        directory = args.directory / f"case-{index:02d}"
        raw = (directory / "result.json.gz").read_bytes()
        result = json.loads(gzip.decompress(raw))
        summary = json.loads((directory / "summary.json").read_text())
        if result["tiling"] != spec["tiling"] or result["name"] != spec["name"]:
            raise ValueError("case identity mismatch")
        parent_digest = hashlib.sha256((root / spec["parent"]).read_bytes()).hexdigest()
        if (result["parent_sha256"] != parent_digest
                or result["provenance"]["cases_sha256"] != hashlib.sha256(raw_cases).hexdigest()
                or result["k"] != spec["k"]):
            raise ValueError("parent or case digest mismatch")
        if summary["sha256"] != hashlib.sha256(raw).hexdigest():
            raise ValueError("result digest mismatch")
        verify_joint(result)
        observed = dict(Counter(t["status"] for t in result["trials"]))
        if summary["counts"] != observed or summary["processed"] != len(result["trials"]):
            raise ValueError("trial count mismatch")
        if (summary["covered"] != result["recombined"]["coverage"]["covered"]
                or summary["initial"] != result["baseline"]["coverage"]["covered"]
                or summary["total"] != result["baseline"]["coverage"]["total"]
                or summary["planned"] != len(result["planned"])
                or summary["complete"] != result["complete"]):
            raise ValueError("summary coverage or completion mismatch")
        counts.update(observed)
        results.append({"index": index, **summary, "verified": True})
        for name in ("result.json.gz", "summary.json"):
            hashes[f"case-{index:02d}/{name}"] = hashlib.sha256(
                (directory / name).read_bytes()).hexdigest()
        print(json.dumps({"index": index, "verified": True, "counts": observed}), flush=True)
    report = {"cases": len(cases), "counts": counts, "results": results, "hashes": hashes,
              "checker_source_sha256": {
                  str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in (root / "src/connectplay/joint_defense.py",
                            root / "src/connectplay/block_grouped.py",
                            root / "src/connectplay/block_coverage.py")}}
    args.output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
