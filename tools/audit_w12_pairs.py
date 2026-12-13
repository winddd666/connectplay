"""Check cyclic L=3 vertical-pair counterfactuals against the W12_TRUE opening log."""

import gzip
import json
import re
from pathlib import Path

from tools.audit_slanted_strip import verify
from tools.replay_w12 import TRUE, bits

BASE = Path(__file__).resolve().parents[1] / "certificates/g7-w12-replay"


def mate(cell):
    y, r = divmod(cell, 12)
    if r not in (4, 5, 6, 7):
        return None
    dy = -1 if r < 6 else 1
    return 12 * ((y + dy) % 3) + r - 2 * dy


def canonical(black, white):
    def transform(group, shift, flip):
        return tuple(
            sorted(
                12 * ((shift + (-y if flip else y)) % 3) + (11 - r if flip else r)
                for y, r in map(lambda v: divmod(v, 12), group)
            )
        )

    return min(
        (transform(black, s, f), transform(white, s, f)) for s in range(3) for f in (False, True)
    )


def analyze():
    text = (BASE / "first-two-rounds.txt").read_text()
    entries = re.findall(r"\[r=([45]) w0=(\d+)\] b2=(\d+) WHITE\(w2=(\d+)\)", text)
    groups = {}
    for line in entries:
        a, w, b, v = map(int, line)
        if mate(b) is None:
            continue
        if w != mate(a) or len({a, w, b, v}) != 4:
            raise ValueError("invalid opening")
        key = canonical([a, b], [w, mate(b)])
        groups.setdefault(key, []).append((a, b, v))
    # Solver returns are evidence only. Every BLACK result also needs a proof.
    labels = {}
    for line in (BASE / "pair-search.txt").read_text().splitlines():
        b, w, label, *_ = line.split()
        key = canonical(list(bits(int(b))), list(bits(int(w))))
        if key not in groups or label not in ("BLACK", "WHITE"):
            raise ValueError("unexpected search case")
        if label == "BLACK":
            rows = json.loads(gzip.decompress((BASE / f"pair-{b}.json.gz").read_bytes()))
            # Preserve the target indices, invalidating terminals already hit by White.
            es = [0 if e & int(w) else e & ~int(b) for e in TRUE]
            plan = verify(es, rows)
            if plan.free & (int(b) | int(w)):
                raise ValueError("occupied cell in attack")
            print(
                "verified",
                list(bits(int(b))),
                "Black continues",
                rows[-1][0],
                "nodes",
                len(rows),
                "depth",
                plan.depth,
            )
        labels[key] = label
    records = []
    for key, group in groups.items():
        result = "WHITE" if any(mate(b) == v for _, b, v in group) else labels[key]
        records.extend((a, b, v, mate(b), result) for a, b, v in group)
    if len({r[:2] for r in records}) != 20:
        raise ValueError("missing second move")
    return sorted(records)


if __name__ == "__main__":
    print("B1 B2 logged-W2 paired-W2 result-if-paired")
    for row in analyze():
        print(*row)
