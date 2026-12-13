"""Exhaust and independently check ECP11's immediate-threat-only opening DAG.

The conclusion is about sequences in which every Maker move creates a singleton
threat. A general Maker attack may contain moves that create no such threat.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from copy import deepcopy
from pathlib import Path

from connectplay.strip_edge_coupled import edge_coupled_pair_targets

SIZE = 88


def build(targets):
    pending = [(0, 0)]
    nodes = {}
    while pending:
        black, white = pending.pop()
        if (black, white) in nodes:
            continue
        live = [target & ~black for target in targets if not target & white]
        if any(rest.bit_count() <= 1 for rest in live):
            raise ValueError("unexpected terminal or unblocked singleton")
        moves = 0
        for rest in live:
            if rest.bit_count() == 2:
                moves |= rest
        children = []
        while moves:
            move = moves & -moves
            moves ^= move
            threats = {rest & ~move for rest in live
                       if (rest & ~move).bit_count() == 1}
            if len(threats) != 1:
                raise ValueError("double threat found; negative closure does not hold")
            reply = next(iter(threats))
            child = (black | move, white | reply)
            children.append({"maker": move.bit_length() - 1,
                             "forced_reply": reply.bit_length() - 1,
                             "child": list(child)})
            pending.append(child)
        nodes[black, white] = {"black": black, "white": white, "moves": children}
    return {"schema": "connectplay-ecp11-immediate-threat-closure-v1",
            "board_size": SIZE, "raw_targets": list(targets),
            "nodes": [nodes[key] for key in sorted(nodes)]}


def cells(mask):
    if type(mask) is not int or mask < 0 or mask >> SIZE:
        raise ValueError("invalid physical mask")
    return frozenset(i for i in range(SIZE) if mask & (1 << i))


def verify(proof, expected_targets):
    """Enumerate every free cell using sets, without reusing the builder logic."""
    if (proof.get("schema") != "connectplay-ecp11-immediate-threat-closure-v1"
            or proof.get("board_size") != SIZE
            or proof.get("raw_targets") != list(expected_targets)):
        raise ValueError("root target identity differs")
    targets = [cells(mask) for mask in expected_targets]
    rows = {}
    for row in proof["nodes"]:
        key = (row["black"], row["white"])
        if key in rows:
            raise ValueError("duplicate state")
        rows[key] = row
    pending, reached = [(0, 0)], set()
    transitions, leaves, max_depth = 0, 0, 0
    while pending:
        key = pending.pop()
        if key in reached:
            continue
        reached.add(key)
        row = rows.get(key)
        if row is None:
            raise ValueError("missing reachable state")
        black, white = map(cells, key)
        if black & white or len(black) != len(white):
            raise ValueError("invalid paired-turn occupancy")
        max_depth = max(max_depth, len(black))
        free = set(range(SIZE)) - black - white
        live = [target for target in targets if not target & white]
        if any(len(target - black) < 2 for target in live):
            raise ValueError("unblocked singleton or completed target")
        expected = {}
        for move in sorted(free):
            after = black | {move}
            if any(target <= after for target in live):
                raise ValueError("immediate Maker win contradicts closure")
            singletons = {next(iter(target - after)) for target in live
                          if len(target - after) == 1}
            if len(singletons) >= 2:
                raise ValueError("fork contradicts closure")
            if len(singletons) == 1:
                reply = next(iter(singletons))
                if reply not in free - {move}:
                    raise ValueError("illegal forced reply")
                child = (sum(1 << x for x in after),
                         sum(1 << x for x in white | {reply}))
                expected[move] = (reply, child)
        actual = {}
        for edge in row["moves"]:
            move = edge["maker"]
            if type(move) is not int or move in actual:
                raise ValueError("duplicate or invalid move")
            actual[move] = (edge["forced_reply"], tuple(edge["child"]))
        if actual != expected:
            raise ValueError("missing or incorrect forced transition")
        transitions += len(expected)
        leaves += not expected
        pending.extend(child for _, child in expected.values())
    if reached != set(rows):
        raise ValueError("unreachable rows")
    return {"states": len(reached), "transitions": transitions,
            "terminal_chain_states": leaves, "max_consecutive_forced_moves": max_depth,
            "forks": 0, "all_legal_immediate_threat_moves_enumerated": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    targets = edge_coupled_pair_targets(11)
    if args.verify_only:
        proof = json.loads((args.output / "proof.json").read_text())
        print(json.dumps(verify(proof, targets), sort_keys=True))
        return
    proof = build(targets)
    counts = verify(proof, targets)
    negatives = {}
    for kind in ("missing_transition", "wrong_forced_reply", "changed_target",
                 "missing_state"):
        bad = deepcopy(proof)
        if kind == "missing_transition":
            bad["nodes"][0]["moves"].pop()
        elif kind == "wrong_forced_reply":
            edge = bad["nodes"][0]["moves"][0]
            edge["forced_reply"] = edge["maker"]
        elif kind == "changed_target":
            bad["raw_targets"][0] ^= 1 << 87
        else:
            bad["nodes"].pop()
        try:
            verify(bad, targets)
        except ValueError:
            negatives[kind] = "rejected"
        else:
            raise AssertionError(kind)
    args.output.mkdir(parents=True, exist_ok=False)
    data = (json.dumps(proof, indent=2, sort_keys=True) + "\n").encode()
    with (args.output / "proof.json").open("xb") as stream:
        stream.write(data)
    report = {"schema": "connectplay-ecp11-immediate-threat-closure-audit-v1",
              "verified": True, **counts, "tamper_controls": negatives,
              "proof_sha256": hashlib.sha256(data).hexdigest(),
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "target_builder_sha256": hashlib.sha256(
                  Path("src/connectplay/strip_edge_coupled.py").read_bytes()).hexdigest(),
              "boundary": "No attack from the empty ECP11 board can consist solely "
              "of consecutive immediate singleton threats. Such chains terminate "
              "after at most four forced replies. A general attack may use quiet "
              "preparatory moves; this does not establish LocalGame safety or G7."}
    with (args.output / "audit.json").open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
