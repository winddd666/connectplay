"""Reproduce G9/G8 defenses and bounded G7 template obstructions.

Run: python tools/defense_round1.py --output certificates/defense-round1
Only explicit --output writes files. No network, GPU, or Lean required.
"""

from __future__ import annotations

import argparse
import gc
import json
from collections import deque
from itertools import permutations, product
from pathlib import Path

from connectplay.game import Player, Position, Rules
from connectplay.pairing import pairing_coverage
from connectplay.zetters import (
    CELLS,
    FULL,
    TARGETS,
    LocalSolver,
    ZettersDefense,
    bits,
    check_attack_certificate,
    check_certificate,
    coverage,
    unlocate,
)


def encode(choices: dict) -> list[list[int]]:
    return [[black, white, move] for (black, white), move in sorted(choices.items())]


def acquire(solver: LocalSolver, target: int) -> tuple[int, ...] | None:
    """Shortest local Black sequence against the particular deterministic policy."""
    queue = deque([(0, 0, ())])
    seen = {(0, 0)}
    while queue:
        black, white, moves = queue.popleft()
        if black & target == target:
            return moves
        for b in bits(FULL ^ (black | white)):
            after = black | b
            w = solver.reply(after, white)
            state = after, white | w
            if not state[1] & target and state not in seen:
                seen.add(state)
                queue.append((*state, (*moves, b.bit_length() - 1)))
    return None


def policy_counterexample(solver: LocalSolver, gaps: list[dict]) -> dict:
    for gap in gaps:
        plans = []
        for part in gap["parts"]:
            moves = acquire(solver, part["mask"])
            if moves is None:
                break
            plans.append((part["tile"], moves))
        else:
            for order in permutations(plans):
                position = Position.empty(Rules(7))
                defense = ZettersDefense(solver)
                for tile, moves in order:
                    for move in moves:
                        point = unlocate(tile, move)
                        position = position.place(point)
                        if position.is_terminal:
                            break
                        position = position.place(defense.respond(point))
                        if position.is_terminal:
                            break
                    if position.is_terminal:
                        break
                if position.winner is Player.BLACK:
                    return {
                        "scope": "one deterministic G8 local policy used at k=7",
                        "outcome": position.outcome.value,
                        "record": position.to_record(),
                        "winning_run": position.winning_run,
                    }
    return {"scope": "bounded attack construction", "outcome": "not_found"}


def run(output: Path | None) -> dict:
    solver = LocalSolver()
    defense = solver.certificate()
    local_check = check_certificate(defense)
    covers = [coverage(k) for k in (6, 7, 8, 9)]
    gaps = covers[1]["failures"]
    extensions = []
    attacks = []
    for target in sorted({p["mask"] for g in gaps for p in g["parts"]}):
        augmented = (*TARGETS, target)
        candidate = LocalSolver(augmented)
        safe = candidate.safe(0, 0)
        result = {
            "mask": target,
            "cells": [i for i in range(12) if target >> i & 1],
            "breaker_can_defend": safe,
        }
        if not safe:
            attack = candidate.attack_certificate()
            result["replay"] = check_attack_certificate(augmented, attack)
            attacks.append({"extra_target": target, "choices": encode(attack)})
        extensions.append(result)
        candidate.safe.cache_clear()
    sweep = [
        {
            "slopes": slopes,
            "odd_band_phase": phase,
            "uncovered7": coverage(7, slopes=slopes, phase=phase)["uncovered"],
            "uncovered8": coverage(8, slopes=slopes, phase=phase)["uncovered"],
        }
        for slopes in product((1, -1), repeat=2)
        for phase in range(4)
    ]
    report = {
        "schema": "connectplay-defense-round1-v1",
        "rules": "rules-v1",
        "source": {
            "url": "https://www.austms.org.au/wp-content/uploads/Gazette/2005/Jul05/"
            "mathellaneous.pdf",
            "pages": [154, 155],
            "sha256": "5d4d423b1b34df362500310b56329b764cffc6dad2aea134229b71500c6a7f54",
        },
        "g9_pairing": [pairing_coverage(k) for k in (7, 8, 9)],
        "zetters_cells": CELLS,
        "zetters_targets": TARGETS,
        "g8_local": {
            "breaker_safe": True,
            "certificate_choices": len(defense),
            "replay": local_check,
        },
        "coverage": covers,
        "g7_extra_target_tests": extensions,
        "two_band_tiling_sweep": sweep,
        "g7_policy_counterexample": policy_counterexample(solver, gaps),
        "limits": [
            "G6 and G7 remain unresolved",
            "Local attack certificates concern augmented Maker-Breaker games",
            "The tiling sweep retains the original nine local targets",
            "Python checks are not Lean kernel proofs",
        ],
    }
    if output is not None:
        output.mkdir(parents=True, exist_ok=True)
        artifacts = {
            "report.json": report,
            "g8-local-certificate.json": {
                "schema": "zetters-breaker-v1",
                "choices": encode(defense),
            },
            "g7-local-obstructions.json": {
                "schema": "zetters-augmented-maker-v1",
                "attacks": attacks,
            },
        }
        for name, value in artifacts.items():
            (output / name).write_text(
                json.dumps(value, separators=(",", ":")) + "\n", encoding="ascii"
            )
    gc.collect()
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run(args.output)
    print(
        json.dumps(
            {
                "g8_local": report["g8_local"],
                "coverage": [
                    {k: row[k] for k in ("k", "checked", "uncovered")} for row in report["coverage"]
                ],
                "g7_defendable_extensions": sum(
                    r["breaker_can_defend"] for r in report["g7_extra_target_tests"]
                ),
                "g7_policy_counterexample": report["g7_policy_counterexample"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
