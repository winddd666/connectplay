"""Classify short cores not explained by the previous disjoint-wing rule."""

import argparse
import json
from collections import Counter
from pathlib import Path

from analyze_block_cores import small_canonical
from audit_small_cores import explain

from connectplay.block_records import open_records
from connectplay.block_recursive import compile_attack, find_proof, proof_targets
from connectplay.block_search import SearchLimit, replay_local


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--max-targets", type=int, default=6)
    args = parser.parse_args()
    counts = Counter()
    classes = {}
    for directory in sorted(args.source.glob("deep-*")):
        with open_records(directory) as stream:
            for row in map(json.loads, stream):
                for index, core in enumerate(row["cores"]):
                    targets = core["targets"]
                    if len(targets) > args.max_targets:
                        continue
                    counts["short_cores"] += 1
                    if explain(targets, depth=5):
                        counts["old_explained"] += 1
                        continue
                    signature = str((len(targets), small_canonical(targets)))
                    if signature in classes:
                        classes[signature]["count"] += 1
                        continue
                    vertices = sorted({v for t in targets for v in range(24) if t >> v & 1})
                    compact = [sum(1 << i for i, v in enumerate(vertices) if t >> v & 1)
                               for t in targets]
                    size = len(vertices) + len(vertices) % 2
                    proof = find_proof(compact)
                    record = {"count": 1, "targets": compact, "size": size,
                              "source": {"batch": directory.name, "case": row["case_index"],
                                         "core": index}, "proof": proof}
                    if proof:
                        try:
                            rows = compile_attack(size, proof)
                            reduced = proof_targets(proof)
                            checked = replay_local(size, reduced, rows, False)
                            record.update(
                                attack=rows, reduced_targets=reduced, checked_states=checked,
                            )
                        except SearchLimit:
                            record["certificate_limit"] = True
                    classes[signature] = record
        print(json.dumps({"batch": directory.name, **counts, "classes": len(classes)}), flush=True)
    report = {"counts": counts, "classes": list(classes.values()),
              "new_explained_classes": sum(r["proof"] is not None for r in classes.values()),
              "new_explained_occurrences": sum(r["count"] for r in classes.values() if r["proof"])}
    args.output.write_text(json.dumps(report, separators=(",", ":")) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "classes"}))


if __name__ == "__main__":
    main()
