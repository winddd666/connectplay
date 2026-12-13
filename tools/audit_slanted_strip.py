"""Verify or regenerate the finite open-strip attacks. No search needed to verify."""

import argparse
import subprocess
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from connectplay.slanted_strip import COMPACT, label, models, reflect, targets

BUNDLE = Path(__file__).resolve().parents[1] / "certificates/g7-slanted-strip-v1/attacks.txt"
# A sufficient subset of the 40 open L=7 targets, obtained by deletion.
CORE = 0x54F5FDEBF8


@dataclass(frozen=True)
class Plan:
    black: int  # must already be Black
    free: int  # must still be empty
    depth: int
    edges: int


def verify(edges: list[int], rows: list[list[int]]) -> Plan:
    """Check local implications bottom up. No move ordering or game reductions."""
    plans = []
    for row in rows:
        if len(row) < 2 or not 0 <= row[0] < 64:
            raise ValueError("invalid move")
        x = 1 << row[0]
        if row[1] < 0:
            j = -1 - row[1]
            if len(row) != 2 or j >= len(edges) or not edges[j] & x:
                raise ValueError("invalid terminal target")
            plans.append(Plan(edges[j] ^ x, x, 1, 1 << j))
            continue

        required = used = 0
        free = x
        common = -1
        depth = 0
        for j in row[1:]:
            if not 0 <= j < len(plans):
                raise ValueError("invalid child")
            child = plans[j]
            if child.free & x:
                raise ValueError("cell reused")
            common &= child.free
            required |= child.black
            free |= child.free
            used |= child.edges
            depth = max(depth, child.depth)
        if common:
            raise ValueError("a White reply hits all children")
        if required & ~x & free:
            raise ValueError("conflicting cell requirements")
        plans.append(Plan(required & ~x, free, depth + 1, used))
    if not plans or plans[-1].black:
        raise ValueError("no attack from the empty position")
    return plans[-1]


def representatives():
    cases = models()
    for model, cost in cases.items():
        other = reflect(model)
        if cases.get(other) != cost:
            raise ValueError("reflection mismatch")
        if label(model) <= label(other):
            yield model, cost


def instance(model, length):
    if model == COMPACT:
        if length != 7:
            raise ValueError("expected open L=7 for the compact family")
        return [e for i, e in enumerate(targets(model, 7)) if CORE & (1 << i)]
    return targets(model, length, shift=True)


def search(binary, edges, limit=0, *, proof=True):
    data = " ".join(map(str, (limit, int(proof), *edges)))
    result = subprocess.run(
        [str(binary)], input=data + "\n", text=True, capture_output=True, check=True
    )
    status, *lines = result.stdout.splitlines()
    return status, [list(map(int, line.split())) for line in lines]


def build(binary):
    blocks = []
    for model, _ in sorted(representatives(), key=lambda pair: label(pair[0])):
        trials = [(7, 0)] if model == COMPACT else [(4, 3), (5, 3), (6, 3), (7, 4)]
        for length, limit in trials:
            edges = instance(model, length)
            status, rows = search(binary, edges, limit)
            if status == "BLACK":
                verify(edges, rows)
                lines = [f"{label(model)} {length}", *(" ".join(map(str, r)) for r in rows)]
                blocks.append("\n".join(lines))
                break
        else:
            raise ValueError(f"no proof for {label(model)}")
    return "\n\n".join(blocks) + "\n"


def audit(text):
    pending = {label(m): m for m, _ in representatives()}
    results = {}
    for block in text.strip().split("\n\n"):
        header, *lines = block.splitlines()
        key, length = header.split()
        if key not in pending:
            raise ValueError("duplicate or unexpected family")
        model = pending.pop(key)
        rows = [list(map(int, line.split())) for line in lines]
        plan = verify(instance(model, int(length)), rows)
        results[model] = results[reflect(model)] = plan
    if pending:
        raise ValueError("incomplete family coverage")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", type=Path, metavar="BINARY")
    parser.add_argument("--matrix", type=Path, metavar="BINARY")
    args = parser.parse_args()
    if args.rebuild:
        text = build(args.rebuild)
        audit(text)
        BUNDLE.write_text(text)
    results = audit(BUNDLE.read_text())
    counts = Counter(models().values())
    print(f"Verified {len(results)} families ({counts[0]} full, {counts[1]} additional relaxed)")
    plan = results[COMPACT]
    print(
        f"Compact: {plan.edges.bit_count()} targets, {plan.free.bit_count()} cells, "
        f"at most {plan.depth} Black moves"
    )
    if args.matrix:
        for cyclic in (False, True):
            for length in range(4, 9):
                edges = targets(COMPACT, length, cyclic=cyclic)
                status, _ = search(args.matrix, edges, proof=False)
                print(f"cyclic={cyclic} L={length} edges={len(edges)} {status}", flush=True)


if __name__ == "__main__":
    main()
