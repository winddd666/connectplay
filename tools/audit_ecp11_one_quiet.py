"""Build and set-replay a refutation of ECP11 attacks using at most one quiet move.

A quiet Maker move neither wins immediately nor leaves an unblocked singleton.
This restricted-game certificate does not prove unrestricted defensive safety.
"""

import argparse
import hashlib
import json
import time
from copy import deepcopy
from functools import cache
from pathlib import Path

from connectplay.strip_edge_coupled import edge_coupled_pair_targets

SIZE = 88


def build(targets):
    all_cells = (1 << SIZE) - 1
    rejected, count, started = {}, 0, time.monotonic()

    @cache
    def attack(black, white, quiet):
        nonlocal count
        count += 1
        if count > 200_000 or time.monotonic() - started > 40:
            raise RuntimeError("search budget exceeded; no conclusion")
        live = [target & ~black for target in targets if not target & white]
        if any(rest.bit_count() <= 1 for rest in live):
            return True
        free = all_cells & ~(black | white)
        moves = free if quiet else 0
        if not quiet:
            for rest in live:
                if rest.bit_count() == 2:
                    moves |= rest
        replies = []
        while moves:
            move = moves & -moves
            moves ^= move
            threats = {rest & ~move for rest in live
                       if (rest & ~move).bit_count() == 1}
            if len(threats) > 1:
                return True
            if threats:
                reply = next(iter(threats))
                child = (black | move, white | reply, quiet)
                if attack(*child):
                    return True
            else:
                options = [1 << x for x in range(SIZE) if (free ^ move) & (1 << x)]
                options.sort(key=lambda bit: -sum(bool(bit & rest) for rest in live))
                for reply in options:
                    child = (black | move, white | reply, quiet - 1)
                    if not attack(*child):
                        break
                else:
                    return True
            replies.append([move.bit_length() - 1, reply.bit_length() - 1, list(child)])
        rejected[black, white, quiet] = replies
        return False

    if attack(0, 0, 1):
        raise RuntimeError("restricted attack exists; refutation certificate unavailable")
    pending, reached = [(0, 0, 1)], set()
    while pending:
        state = pending.pop()
        if state in reached:
            continue
        reached.add(state)
        pending.extend(tuple(edge[2]) for edge in rejected[state])
    proof = {"schema": "connectplay-ecp11-one-quiet-refutation-v1", "board_size": SIZE,
             "raw_targets": list(targets), "quiet_budget": 1,
             "nodes": [{"state": list(key), "replies": rejected[key]}
                       for key in sorted(reached)]}
    return proof, {"searched_states": count, "cache_hits": attack.cache_info().hits,
                   "search_seconds": time.monotonic() - started}


def verify(proof, expected_targets):
    """Check one defensive reply to every budget-permitted Maker move using sets."""
    if (proof.get("schema") != "connectplay-ecp11-one-quiet-refutation-v1"
            or proof.get("board_size") != SIZE or proof.get("quiet_budget") != 1
            or proof.get("raw_targets") != list(expected_targets)):
        raise ValueError("root binding differs")

    def cells(mask):
        if type(mask) is not int or mask < 0 or mask >> SIZE:
            raise ValueError("invalid physical mask")
        return frozenset(x for x in range(SIZE) if mask & (1 << x))

    targets = [cells(mask) for mask in expected_targets]
    rows = {tuple(row["state"]): row["replies"] for row in proof["nodes"]}
    if len(rows) != len(proof["nodes"]):
        raise ValueError("duplicate states")
    pending, seen = [(0, 0, 1)], set()
    transitions, quiet_transitions, max_depth = 0, 0, 0
    while pending:
        key = pending.pop()
        if key in seen:
            continue
        seen.add(key)
        if key not in rows:
            raise ValueError("missing state")
        black, white = cells(key[0]), cells(key[1])
        quiet = key[2]
        if type(quiet) is not int or quiet not in (0, 1) or black & white:
            raise ValueError("invalid state")
        if len(black) != len(white):
            raise ValueError("wrong side to move")
        max_depth = max(max_depth, len(black))
        live = [target - black for target in targets if not target & white]
        if any(len(rest) < 2 for rest in live):
            raise ValueError("Maker already wins or can win immediately")
        free = set(range(SIZE)) - black - white
        pairs = [rest for rest in live if len(rest) == 2]
        actual = {edge[0]: edge for edge in rows[key]}
        if len(actual) != len(rows[key]):
            raise ValueError("duplicate Maker transition")
        required = set()
        for move in sorted(free):
            threats = {next(iter(pair - {move})) for pair in pairs if move in pair}
            if len(threats) > 1:
                raise ValueError("Maker fork invalidates refutation")
            is_quiet = not threats
            if is_quiet and not quiet:
                continue
            required.add(move)
            edge = actual.get(move)
            if edge is None or len(edge) != 3:
                raise ValueError("missing Maker response")
            reply = edge[1]
            if type(reply) is not int or reply not in free - {move}:
                raise ValueError("illegal Defender reply")
            if threats and reply not in threats:
                raise ValueError("singleton threat not blocked")
            child = (sum(1 << x for x in black | {move}),
                     sum(1 << x for x in white | {reply}), quiet - int(is_quiet))
            if tuple(edge[2]) != child:
                raise ValueError("wrong successor or quiet accounting")
            transitions += 1
            quiet_transitions += is_quiet
            pending.append(child)
        if set(actual) != required:
            raise ValueError("illegal or missing Maker alternatives")
    if seen != set(rows):
        raise ValueError("extraneous unreachable states")
    return {"certificate_states": len(seen), "transitions": transitions,
            "quiet_transitions": quiet_transitions, "max_maker_moves_in_certificate": max_depth}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    targets = edge_coupled_pair_targets(11)
    if args.verify_only:
        print(json.dumps(verify(json.loads((args.output / "proof.json").read_text()), targets)))
        return
    proof, search = build(targets)
    counts = verify(proof, targets)
    controls = {}
    for name in ("missing_reply", "illegal_reply", "quiet_counter", "target_mask"):
        bad = deepcopy(proof)
        if name == "missing_reply":
            bad["nodes"][0]["replies"].pop()
        elif name == "illegal_reply":
            edge = bad["nodes"][0]["replies"][0]
            edge[1] = edge[0]
        elif name == "quiet_counter":
            edge = next(e for n in bad["nodes"] for e in n["replies"]
                        if n["state"][2] == 1 and e[2][2] == 0)
            edge[2][2] = 1
        else:
            bad["raw_targets"][0] ^= 1 << 87
        try:
            verify(bad, targets)
        except ValueError:
            controls[name] = "rejected"
        else:
            raise AssertionError(name)
    args.output.mkdir(parents=True, exist_ok=False)
    data = (json.dumps(proof, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with (args.output / "proof.json").open("xb") as stream:
        stream.write(data)
    audit = {"schema": "connectplay-ecp11-one-quiet-refutation-audit-v1", "verified": True,
             **counts, **search, "tamper_controls": controls,
             "proof_sha256": hashlib.sha256(data).hexdigest(),
             "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
             "target_builder_sha256": hashlib.sha256(
                 Path("src/connectplay/strip_edge_coupled.py").read_bytes()).hexdigest(),
             "boundary": "Defender can refute every ECP11 attack using at most one "
             "nonwinning Maker move that creates no immediate singleton threat. "
             "Any unrestricted winning Maker strategy must allow at least two "
             "such preparatory moves on some branch. This is not full LocalGame safety."}
    with (args.output / "audit.json").open("x") as stream:
        json.dump(audit, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(audit, sort_keys=True))


if __name__ == "__main__":
    main()
