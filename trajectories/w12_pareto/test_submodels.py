#!/usr/bin/env python3
"""Test universal sub-model refutations (single 2-cell / 3-cell targets + D-, etc.)."""

import subprocess
import sys
from explore_pareto import (
    DIRECTIONS,
    DIR_NAMES,
    W,
    dir_states,
    fam_str,
    model_str,
    pat_str,
    reflect_fam,
)

SOLVER = "/tmp/w12_pareto/slanted_zone"
D_MINUS = frozenset(
    (frozenset((0, 3, 6, 9)), frozenset((1, 4, 7, 10)), frozenset((2, 5, 8, 11)))
)


def targets12(model, length: int, *, shift: bool = True, cyclic: bool = False) -> list[list[int]]:
    edges = []
    for y in range(-6, length + 7):
        if cyclic and not (0 <= y < length):
            continue
        for (dx, dy), family in zip(DIRECTIONS, model, strict=True):
            for part in sorted(map(sorted, family)):
                verts = []
                for i, r in enumerate(part):
                    if r != part[0] + i * (dx - 2 * dy):
                        raise ValueError(f"nonconsecutive strip intersection: {part} for {(dx,dy)}")
                    t = y + i * dy + (r // 2 if shift else 0)
                    if cyclic:
                        t %= length
                    if not (0 <= t < length):
                        break
                    verts.append(W * t + r)
                else:
                    edges.append(verts)
    return edges


def run_batch(jobs: list[tuple[str, int, int, int, list[list[int]]]]):
    """Run slanted_zone on a batch of (label, limit_k, node_limit, emit_proof, edges)."""
    lines = []
    for label, limit_k, node_limit, emit_proof, edges in jobs:
        if len(edges) > 512:
            raise ValueError(f"{label}: too many edges ({len(edges)} > 512)")
        parts = [label, str(limit_k), str(node_limit), str(emit_proof), str(len(edges))]
        for e in edges:
            parts.append(str(len(e)))
            parts.extend(str(v) for v in e)
        lines.append(" ".join(parts))
    inp = "\n".join(lines) + "\n"
    res = subprocess.run([SOLVER], input=inp, text=True, capture_output=True, check=True)
    out = {}
    for line in res.stdout.splitlines():
        if line.startswith("DAG "):
            continue
        toks = line.split()
        out[toks[0]] = toks[1:]
    return out


def main():
    fams = {name: dir_states(d, 2) for name, d in zip(DIR_NAMES, DIRECTIONS)}
    pats_by_dir = {}
    for name in ("H", "D+", "V"):
        ps = sorted({p for f in fams[name] for p in f if len(p) <= 3}, key=lambda p: (len(p), sorted(p)))
        pats_by_dir[name] = ps
        print(f"{name} patterns of len<=3 ({len(ps)}): {[pat_str(p) for p in ps]}")

    print("\n=== Testing single pattern + D- (open shift=True, L=4..12) ===")
    for di, name in enumerate(("H", "D+", "V")):
        print(f"\n--- Direction {name} ---")
        for p in pats_by_dir[name]:
            # Only test canonical half under reflection
            pr = frozenset(W - 1 - r for r in p)
            if pat_str(p) > pat_str(pr):
                continue
            m = [frozenset(), frozenset(), frozenset(), D_MINUS]
            m[di] = frozenset((p,))
            m = tuple(m)
            found = None
            for L in (4, 5, 6, 7, 8, 9, 10, 12):
                edges = targets12(m, L, shift=True)
                if len(edges) > 512:
                    break
                # First try exact (limit_k=0) with 200k node limit, or limit_k=6
                res = run_batch([(f"{name}_{pat_str(p)}_L{L}", 0, 200000, 0, edges)])
                st = res[f"{name}_{pat_str(p)}_L{L}"]
                if st[0] == "BLACK":
                    found = (L, len(edges), st)
                    break
                elif st[0] == "BUDGET_EXCEEDED":
                    # Try heuristic k=6
                    res2 = run_batch([(f"{name}_{pat_str(p)}_L{L}", 6, 200000, 0, edges)])
                    st2 = res2[f"{name}_{pat_str(p)}_L{L}"]
                    if st2[0] == "BLACK":
                        found = (L, len(edges), st2)
                        break
            if found:
                L, ne, st = found
                print(f"  {name}:{pat_str(p)} (len={len(p)}) + D- => BLACK at L={L} (edges={ne}) {st}")
            else:
                print(f"  {name}:{pat_str(p)} (len={len(p)}) + D- => NOT broken (last L={L}, st={st})")


if __name__ == "__main__":
    main()
