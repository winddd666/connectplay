"""Describe all states of the eight replayed residual Maker strategies.

Reported maximum depth belongs to the stored strategy; it is not a lower bound
on the best possible Maker strategy.
"""

from __future__ import annotations

import argparse
from collections import Counter
from functools import cache
from pathlib import Path

from connectplay.block_residual import _family, _normalize, _validated_targets
from connectplay.block_search import replay_search_certificate
from connectplay.immutable_records import read_record, write_record
from tools.analyze_paired_full_union_survivors import BASE, digest, stats


def profile(certificate):
    choices = {(empty, tuple(edges)): move for empty, edges, move in certificate["choices"]}
    counts = Counter()

    @cache
    def visit(empty, edges):
        if 0 in edges:
            return 0
        family = _family(edges)
        active = set().union(*family)
        maker = empty % 2 == 0
        moves = (
            [choices[empty, edges]]
            if maker
            else sorted(active) + ([-1] if len(active) < empty else [])
        )
        counts["maker_states" if maker else "breaker_states"] += 1
        if not maker and min(map(len, family)) == 1:
            counts["breaker_states_with_immediate_threat"] += 1
        depths = []
        for move in moves:
            child = (
                [edge - {move} for edge in family]
                if maker
                else [edge for edge in family if move not in edge]
            )
            depths.append(visit(empty - 1, _normalize(child)))
        return int(maker) + max(depths)

    depth = visit(24, _validated_targets(24, certificate["targets"]))
    return {"maximum_maker_moves_in_stored_strategy": depth, **dict(counts)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = []
    directory = BASE / "full-union-raw24-refinement-v1/core-audits"
    for path in sorted(directory.glob("*.json.gz")):
        proof, sha = read_record(path)
        attack = proof["attack"]
        states = replay_search_certificate(24, proof["binding"]["source"]["targets"], attack, False)
        if states != proof["checked_states"]:
            raise ValueError("source attack replay differs")
        rows.append(
            {
                "core": path.stem.removesuffix(".json"),
                "proof_sha256": sha,
                "stats": stats(proof["abstract_targets"]),
                "strategy": profile(attack),
            }
        )
    result = {
        "schema": "connectplay-paired-raw-eight-chain-profile-v1",
        "rows": rows,
        "tool_sha256": digest(Path(__file__)),
        "boundary": "Stored strategy depths are upper bounds only, not optimality claims.",
    }
    sha = write_record(args.output, result)
    print({"profile_sha256": sha}, flush=True)


if __name__ == "__main__":
    main()
