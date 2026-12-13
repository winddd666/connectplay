"""Check saved round-one evidence without running a search or minimax solver."""

from __future__ import annotations

import argparse
import json
from itertools import product
from pathlib import Path

from connectplay.game import Player, Position
from connectplay.pairing import pairing_coverage, partner
from connectplay.zetters import (
    FULL,
    TARGETS,
    check_attack_certificate,
    check_certificate,
    coverage,
    locate,
    unlocate,
)


def decode(rows: list) -> dict:
    choices = {}
    for black, white, move in rows:
        if any(type(v) is not int for v in (black, white, move)):
            raise ValueError("certificate entries must be integers")
        if black < 0 or white < 0 or (black | white) & ~FULL or black & white:
            raise ValueError("invalid local state")
        if not 0 <= move < 12 or (black, white) in choices:
            raise ValueError("invalid or duplicate choice")
        choices[black, white] = move
    return choices


def verify(directory: Path) -> dict:
    def read(name: str):
        return json.loads((directory / name).read_text(encoding="ascii"))

    saved = read("g8-local-certificate.json")
    if saved["schema"] != "zetters-breaker-v1":
        raise ValueError("wrong defense certificate schema")
    choices = decode(saved["choices"])
    result = check_certificate(choices)
    report = read("report.json")
    if report["schema"] != "connectplay-defense-round1-v1" or report["rules"] != "rules-v1":
        raise ValueError("wrong report schema/rules")
    if report["g8_local"]["replay"] != result:
        raise ValueError("local replay counts do not match")
    if report["g8_local"]["certificate_choices"] != len(choices):
        raise ValueError("local choice count does not match")
    if report["zetters_targets"] != list(TARGETS):
        raise ValueError("local targets do not match")
    expected = json.loads(json.dumps([coverage(k) for k in (6, 7, 8, 9)]))
    if report["coverage"] != expected or coverage(8)["uncovered"]:
        raise ValueError("global coverage does not match")
    for x in range(8):
        for y in range(8):
            p = x, y
            if partner(p) == p or partner(partner(p)) != p:
                raise ValueError("G9 pairing is not a fixed-point-free involution")
    if report["g9_pairing"] != [pairing_coverage(k) for k in (7, 8, 9)]:
        raise ValueError("pairing report does not match")
    if pairing_coverage(9)["uncovered"]:
        raise ValueError("G9 pairing does not cover all lines")
    obstructions = read("g7-local-obstructions.json")
    if obstructions["schema"] != "zetters-augmented-maker-v1":
        raise ValueError("wrong attack certificate schema")
    targets = {p["mask"] for f in expected[1]["failures"] for p in f["parts"]}
    checked = set()
    for attack in obstructions["attacks"]:
        extra = attack["extra_target"]
        if extra not in targets or extra in checked:
            raise ValueError("unexpected or duplicate extra target")
        replay = check_attack_certificate((*TARGETS, extra), decode(attack["choices"]))
        entry = next(e for e in report["g7_extra_target_tests"] if e["mask"] == extra)
        if entry["breaker_can_defend"] or entry["replay"] != replay:
            raise ValueError("attack replay does not match report")
        checked.add(extra)
    if checked != targets:
        raise ValueError("some uncovered-line intersections were not checked")
    sweep = [
        {
            "slopes": list(slopes),
            "odd_band_phase": phase,
            "uncovered7": coverage(7, slopes=slopes, phase=phase)["uncovered"],
            "uncovered8": coverage(8, slopes=slopes, phase=phase)["uncovered"],
        }
        for slopes in product((1, -1), repeat=2)
        for phase in range(4)
    ]
    if report["two_band_tiling_sweep"] != sweep:
        raise ValueError("tiling sweep report does not match")

    # Position.from_record checks legality and stops at the first normal-game win.
    example = report["g7_policy_counterexample"]
    position = Position.from_record(example["record"])
    if position.winner is not Player.BLACK or position.rules.k != 7:
        raise ValueError("not a normal G7 Black win")
    states = {}
    for ply, point in enumerate(position.moves):
        if ply % 2:
            continue
        tile, index = locate(point)
        black, white = states.get(tile, (0, 0))
        black |= 1 << index
        if ply == len(position.moves) - 1:
            break
        if all(t & white for t in TARGETS):
            free = FULL ^ (black | white)
            reply = (free & -free).bit_length() - 1
        else:
            reply = choices[black, white]
        if unlocate(tile, reply) != position.moves[ply + 1]:
            raise ValueError("counterexample does not follow certified local policy")
        states[tile] = black, white | (1 << reply)
    return {
        "local_defense": result,
        "checked_local_obstructions": len(checked),
        "g7_counterexample_plies": position.ply,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(verify(parser.parse_args().directory), indent=2))
