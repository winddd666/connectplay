"""Check small hypergraph classes and their forced-reply explanations exactly."""

import argparse
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

from connectplay.block_native import NativeLocalGame
from connectplay.block_search import forcing_fork_cores, replay_local


def explain(targets, depth=3):
    """Find a short forced-reply chain ending in two disjoint fork wings."""
    pairs = [t for t in targets if t.bit_count() == 2]
    for a, b in combinations(pairs, 2):
        if a != b and a & b:
            return {"kind": "fork", "targets": [a, b]}
    support = 0
    for target in targets:
        support |= target
    for i in range(support.bit_length()):
        center = 1 << i
        if not center & support:
            continue
        residual = [(t, t & ~center) for t in targets]
        residual_pairs = [(t, r) for t, r in residual if r.bit_count() == 2]
        wings = []
        for (a, ra), (b, rb) in combinations(residual_pairs, 2):
            if ra != rb and ra & rb:
                wings.append((ra | rb, {"kind": "fork", "targets": [a, b]}))
        for t, triple in residual:
            if triple.bit_count() != 3:
                continue
            crossing = [(a, r) for a, r in residual_pairs if (r & triple).bit_count() == 1]
            for (a, ra), (b, rb) in combinations(crossing, 2):
                if not ra & rb:
                    wings.append((ra | rb | triple,
                                  {"kind": "pair_triple", "targets": [t, a, b]}))
        for (left, a), (right, b) in combinations(wings, 2):
            if not left & right:
                return {"kind": "center_split", "move": i, "wings": [a, b]}
    if depth:
        for pair in pairs:
            for i in range(pair.bit_length()):
                move = 1 << i
                if not pair & move:
                    continue
                reply = pair ^ move
                smaller = sorted({t & ~move for t in targets if not t & reply})
                child = explain(smaller, depth - 1)
                if child:
                    return {"kind": "forced_pair", "move": i,
                            "reply": reply.bit_length() - 1, "then": child}
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", type=Path, required=True)
    args = parser.parse_args()
    records = []
    depths = Counter()
    for motif in json.loads(args.analysis.read_text())["small_isomorphism_classes"]:
        vertices = sorted({v for edge in motif["edges"] for v in edge})
        labels = {v: i for i, v in enumerate(vertices)}
        targets = [sum(1 << labels[v] for v in edge) for edge in motif["edges"]]
        size = len(vertices) + len(vertices) % 2
        game = NativeLocalGame(size, targets, 5_000_000, binary=args.native.resolve())
        assert not game.safe()
        attack = game.certificate(False)
        checked = replay_local(size, targets, attack, False)
        deletions = []
        for target in targets:
            smaller = [t for t in targets if t != target]
            game = NativeLocalGame(size, smaller, 5_000_000, binary=args.native.resolve())
            safe = game.safe()
            rows = game.certificate(safe)
            states = replay_local(size, smaller, rows, safe)
            deletions.append({"removed": target, "safe": safe, "strategy": rows,
                              "checked_states": states})
        depth = next((d for d in range(4) if forcing_fork_cores(targets, depth=d)), None)
        depths[str(depth)] += motif["count"]
        records.append({"count": motif["count"], "size": size, "original_vertices": vertices,
                        "targets": targets, "attack": attack, "checked_states": checked,
                        "deletions": deletions, "forcing_depth": depth,
                        "explanation": explain(targets),
                        "minimal": all(d["safe"] for d in deletions)})
    report = {"classes": len(records), "occurrences": sum(r["count"] for r in records),
              "minimal_classes": sum(r["minimal"] for r in records),
              "explained_classes": sum(r["explanation"] is not None for r in records),
              "occurrences_by_forcing_depth": depths, "records": records}
    args.output.write_text(json.dumps(report, separators=(",", ":")) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "records"}, indent=2))


if __name__ == "__main__":
    main()
