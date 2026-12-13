"""Zero-Trust independent WHITE strategy, W(H, S) oracle, private-leaf equivalence,
and infinite Z^2 lattice-orbit Theorem-1 coverage auditor.
"""

from __future__ import annotations

from collections import Counter
from functools import cache
from typing import Iterable, Sequence

RULES_V1_DIRS = ((1, 0), (0, 1), (1, 1), (1, -1))


def mask_to_frozenset(mask: int) -> frozenset[int]:
    out = []
    while mask:
        lsb = mask & -mask
        out.append(lsb.bit_length() - 1)
        mask ^= lsb
    return frozenset(out)


def check_local_raw(hard: Sequence[int], soft: Sequence[int] = ()) -> bool:
    """Zero-pruning set-minimax oracle for W(H, S) (matches tools/audit_response_transfer.py).

    Each soft target gets a unique negative vertex -1, -2, ... that ONLY White may play.
    """
    init = frozenset(
        [mask_to_frozenset(e) for e in hard]
        + [mask_to_frozenset(e) | {-i} for i, e in enumerate(soft, 1)]
    )

    @cache
    def solve(family: frozenset[frozenset[int]]) -> bool:
        if any(all(v < 0 for v in edge) for edge in family):
            return False
        moves = {v for edge in family for v in edge if v >= 0}
        for b in moves:
            after = frozenset(edge - {b} for edge in family)
            if frozenset() in after:
                return False
            replies = {v for edge in after for v in edge}
            if not any(solve(frozenset(e for e in after if w not in e)) for w in replies):
                return False
        return True

    return solve(init)


def verify_pairing_leaf(
    hard_remaining: Sequence[int],
    pairs: Sequence[int],
    soft_remaining: Sequence[int] = (),
    forbidden_mask: int = 0,
) -> bool:
    """Verify a Hales-Jewett disjoint pairing certificate for remaining targets.

    - Each pair mask in `pairs` must have popcount == 2 (for hard/soft cells)
      OR if private leaves are already included in `hard_remaining`, every pair has popcount == 2
      and pairs are pairwise disjoint and disjoint from `forbidden_mask`.
    - For explicit (hard, soft) without private leaves:
      each pair in `pairs` has popcount == 2 (or popcount == 1 exclusively for a single soft target
      not touched by any other pair, since Black playing it lets White transfer that soft target).
    """
    used = forbidden_mask
    two_pairs: list[int] = []
    one_reserves: list[int] = []
    for p in pairs:
        if p & used:
            return False
        pc = p.bit_count()
        if pc == 2:
            two_pairs.append(p)
            used |= p
        elif pc == 1:
            one_reserves.append(p)
            used |= p
        else:
            return False

    for h in hard_remaining:
        if h == 0:
            return False
        if not any((h & p) == p for p in two_pairs):
            return False

    # Each soft target is covered either by a two-pair OR by its own dedicated single-cell reserve
    used_reserves: set[int] = set()
    for s in soft_remaining:
        if s == 0:
            return False
        if any((s & p) == p for p in two_pairs):
            continue
        matched = False
        for idx, r in enumerate(one_reserves):
            if idx not in used_reserves and (s & r) == r:
                used_reserves.add(idx)
                matched = True
                break
        if not matched:
            return False
    return True


def verify_white_strategy_tree(
    hard: Sequence[int],
    soft: Sequence[int],
    strategy_fn,
    *,
    memo: bool = True,
) -> dict:
    """Exhaustively replay an arbitrary White strategy oracle on W(H, S).

    `strategy_fn(hard_rem, soft_rem, black_v)` is called BEFORE applying black_v
    (or on the state with `hard_rem, soft_rem` and Black's move `black_v`), and must return:
      - ("play", w_vertex) where w_vertex != black_v is a non-negative int
      - ("transfer", soft_idx) where 0 <= soft_idx < len(soft_rem)
      - ("pairing", pairs_list) asserting that AFTER black_v + optional white move?
        No: we also allow `strategy_fn(hard_rem, soft_rem, None)` to return
        ("pairing", pairs_list) BEFORE Black moves to terminate immediately!

    Verifies EVERY active Black move with ZERO pruning!
    """
    visited = 0
    pairing_leaves = 0
    max_depth = 0
    seen: set[tuple[tuple[int, ...], tuple[int, ...]]] = set()

    def dfs(h_rem: tuple[int, ...], s_rem: tuple[int, ...], depth: int) -> None:
        nonlocal visited, pairing_leaves, max_depth
        if any(e == 0 for e in h_rem) or any(e == 0 for e in s_rem):
            raise ValueError(f"empty target reached at depth {depth}: h={h_rem}, s={s_rem}")
        if not h_rem and not s_rem:
            return
        state = (h_rem, s_rem)
        if memo and state in seen:
            return
        visited += 1
        if depth > max_depth:
            max_depth = depth

        # Optional pre-move pairing leaf check
        pre = strategy_fn(h_rem, s_rem, None)
        if pre is not None and pre[0] == "pairing":
            if not verify_pairing_leaf(h_rem, pre[1], s_rem):
                raise ValueError(f"invalid pairing leaf at depth {depth}: {pre[1]}")
            pairing_leaves += 1
            if memo:
                seen.add(state)
            return

        # Enumerate ALL active vertices (union of remaining hard & soft targets)
        active = 0
        for e in h_rem:
            active |= e
        for e in s_rem:
            active |= e

        m = active
        while m:
            lsb = m & -m
            b = lsb.bit_length() - 1
            m ^= lsb

            h_after = tuple(e & ~lsb for e in h_rem)
            s_after = tuple(e & ~lsb for e in s_rem)
            if any(e == 0 for e in h_after):
                raise ValueError(f"Black move {b} immediately completed a hard target!")

            act = strategy_fn(h_rem, s_rem, b)
            if act is None:
                raise ValueError(f"strategy returned None for Black move {b} at depth {depth}")
            kind, arg = act
            if kind == "play":
                w = int(arg)
                if w < 0 or w == b:
                    raise ValueError(f"illegal White move {w} vs Black {b}")
                wbit = 1 << w
                h_next = tuple(e for e in h_after if not (e & wbit))
                s_next = tuple(e for e in s_after if not (e & wbit))
                if any(e == 0 for e in s_next):
                    raise ValueError(
                        f"White played {w} leaving an empty soft target after Black {b}"
                    )
                dfs(h_next, s_next, depth + 1)
            elif kind == "transfer":
                idx = int(arg)
                if not (0 <= idx < len(s_after)):
                    raise ValueError(f"invalid soft transfer index {idx}")
                s_next = s_after[:idx] + s_after[idx + 1 :]
                if any(e == 0 for e in s_next):
                    raise ValueError(
                        f"White transferred {idx} but another soft target is still empty after Black {b}"
                    )
                dfs(h_after, s_next, depth + 1)
            else:
                raise ValueError(f"unknown strategy action {act}")

        if memo:
            seen.add(state)

    dfs(tuple(hard), tuple(soft), 0)
    return {
        "verdict": "VERIFIED_WHITE_STRATEGY",
        "visited_states": visited,
        "pairing_leaves": pairing_leaves,
        "max_depth": max_depth,
    }


def _lattice_det_and_reduce(v1: tuple[int, int], v2: tuple[int, int]):
    """Build exact canonical coset representative mod Lambda = Z*v1 + Z*v2.

    Every p = (x, y) in Z^2 decomposes uniquely as:
      p = a * v1 + b * v2 + rep
    Wait: easier via exact integer linear algebra!
    det = v1_x * v2_y - v1_y * v2_x != 0.
    Solving M * [alpha, beta]^T = p gives:
      alpha_num =  v2_y * x - v2_x * y
      beta_num  = -v1_y * x + v1_x * y
    with denominator det (if det < 0, negate v2 first so det > 0).
    Then floor(alpha_num / det), floor(beta_num / det) gives unique lattice shift (u1, u2)
    such that rep = p - u1*v1 - u2*v2 has alpha_rem in [0, det) and beta_rem in [0, det)!
    """
    x1, y1 = v1
    x2, y2 = v2
    det = x1 * y2 - y1 * x2
    if det == 0:
        raise ValueError("singular lattice basis")
    if det < 0:
        x2, y2 = -x2, -y2
        det = -det

    def decompose(x: int, y: int) -> tuple[tuple[int, int], tuple[int, int]]:
        """Return ((u1, u2), (rx, ry)) such that (x, y) = u1*v1 + u2*v2_pos + (rx, ry)."""
        a_num = y2 * x - x2 * y
        b_num = -y1 * x + x1 * y
        u1 = a_num // det
        u2 = b_num // det
        rx = x - u1 * x1 - u2 * x2
        ry = y - u1 * y1 - u2 * y2
        return (u1, u2), (rx, ry)

    return det, (x1, y1), (x2, y2), decompose


def audit_z2_theorem1_coverage(
    v1: tuple[int, int],
    v2: tuple[int, int],
    blocks: Sequence[dict],
) -> dict:
    """Zero-trust infinite Z^2 lattice-orbit & Theorem 1 coverage auditor.

    Each item in `blocks` describes one block type B_i in the fundamental domain:
      {
        "cells": [(x, y), ...],                # exact physical Z^2 coordinates of B_i
        "hard": [[(x, y), ...], ...],          # list of hard target subsets of B_i
        "soft": [                              # list of soft target slots in B_i
          {
            "cells": [(x, y), ...],            # non-empty subset of B_i
            "line_p0": (x0, y0),               # exact physical 7-in-a-row start
            "line_dir": (dx, dy),              # exact direction in RULES_V1_DIRS
          }, ...
        ]
      }
    Note: Every soft target slot in B_i is tied to a SPECIFIC physical 7-in-a-row line
    (and translated by u in Lambda along with B_i). That guarantees:
      1. Zero reuse of a single soft slot across two distinct 7-in-a-row lines!
      2. Exact verification that every soft-covered 7-in-a-row line is backed by
         TWO DISTINCT physical block translates (i1, u1) != (i2, u2)!
      3. Exact enumeration of all 4 * det(Lambda) physical 7-in-a-row translation orbits!
    """
    det, b1, b2, decompose = _lattice_det_and_reduce(v1, v2)

    # 1. Verify block cells are pairwise disjoint across ALL translates in Lambda
    coset_owner: dict[tuple[int, int], tuple[int, tuple[int, int]]] = {}
    block_cell_sets: list[set[tuple[int, int]]] = []
    for bi, blk in enumerate(blocks):
        cset = set()
        for pt in blk["cells"]:
            pt = (int(pt[0]), int(pt[1]))
            if pt in cset:
                raise ValueError(f"block {bi} has duplicate cell {pt}")
            cset.add(pt)
            u, rep = decompose(pt[0], pt[1])
            if rep in coset_owner:
                prev_bi, prev_u = coset_owner[rep]
                raise ValueError(
                    f"blocks overlap modulo Lambda! cell {pt} in block {bi} collides with block {prev_bi}"
                )
            coset_owner[rep] = (bi, u)
        block_cell_sets.append(cset)

    # Map every cell coset rep -> (block_id, offset_from_base_block)
    # If p = u_p * Lambda + rep, and base block bi contains q = u_q * Lambda + rep,
    # then p = q + (u_p - u_q) * Lambda lies in translate (bi, u_p - u_q)!
    def cell_owner(x: int, y: int) -> tuple[int, tuple[int, int], tuple[int, int]] | None:
        u_p, rep = decompose(x, y)
        if rep not in coset_owner:
            return None
        bi, u_q = coset_owner[rep]
        shift = (u_p[0] - u_q[0], u_p[1] - u_q[1])
        local_pt = (x - shift[0] * b1[0] - shift[1] * b2[0], y - shift[0] * b1[1] - shift[1] * b2[1])
        assert local_pt in block_cell_sets[bi]
        return bi, shift, local_pt

    # 2. Validate hard targets and index soft targets per block
    hard_sets: list[list[frozenset[tuple[int, int]]]] = []
    # Map (line_canonical_key) -> list of (block_id, shift_u) holding a soft slot for that exact line
    # Note: a translate B_i + u has soft slot for line (p0 + u*Lambda, d).
    # We index by canonical representative of p0 mod Lambda!
    soft_partners_per_orbit: dict[tuple[tuple[int, int], tuple[int, int]], list[tuple[int, tuple[int, int]]]] = {}

    for bi, blk in enumerate(blocks):
        cset = block_cell_sets[bi]
        hs = []
        for t in blk.get("hard", []):
            ts = frozenset((int(x), int(y)) for x, y in t)
            if not ts or not ts.issubset(cset):
                raise ValueError(f"block {bi} hard target {ts} empty or outside block cells")
            hs.append(ts)
        hard_sets.append(hs)

        for si, s in enumerate(blk.get("soft", [])):
            sc = frozenset((int(x), int(y)) for x, y in s["cells"])
            if not sc or not sc.issubset(cset):
                raise ValueError(f"block {bi} soft slot {si} empty or outside block cells")
            p0 = (int(s["line_p0"][0]), int(s["line_p0"][1]))
            d = (int(s["line_dir"][0]), int(s["line_dir"][1]))
            if d not in RULES_V1_DIRS:
                raise ValueError(f"block {bi} soft slot {si} invalid direction {d}")
            line_pts = {(p0[0] + k * d[0], p0[1] + k * d[1]) for k in range(7)}
            if not sc.issubset(line_pts):
                raise ValueError(f"block {bi} soft slot {si} cells {sc} not subset of 7-line {p0}+{d}")
            # Translate this soft slot so line_p0 lands on its canonical coset rep!
            u_line, rep_p0 = decompose(p0[0], p0[1])
            # The translated block owning this soft slot for the canonical line (rep_p0, d) is (bi, -u_line)
            blk_translate = (bi, (-u_line[0], -u_line[1]))
            soft_partners_per_orbit.setdefault((rep_p0, d), []).append(blk_translate)

    # 3. Enumerate ALL det(Lambda) cosets cleanly
    # Enumerate points in fundamental parallelogram [0, det) x [0, det) via integer coords?
    # Better: find all reps directly by sweeping bounding box of fundamental parallelogram!
    xs = [0, b1[0], b2[0], b1[0] + b2[0]]
    ys = [0, b1[1], b2[1], b1[1] + b2[1]]
    all_reps: set[tuple[int, int]] = set()
    for x in range(min(xs) - 1, max(xs) + 2):
        for y in range(min(ys) - 1, max(ys) + 2):
            _, rep = decompose(x, y)
            all_reps.add(rep)
    if len(all_reps) != det:
        raise ValueError(f"internal error: found {len(all_reps)} cosets != det={det}")

    # 4. Audit EVERY ONE of the 4 * det(Lambda) physical 7-in-a-row orbits!
    total_orbits = 4 * det
    covered_hard = 0
    covered_soft = 0
    uncovered = []

    for rep_p0 in sorted(all_reps):
        for d in RULES_V1_DIRS:
            line_pts = [(rep_p0[0] + k * d[0], rep_p0[1] + k * d[1]) for k in range(7)]
            # Group line points by physical block translate (bi, shift)
            by_block: dict[tuple[int, tuple[int, int]], set[tuple[int, int]]] = {}
            for px, py in line_pts:
                own = cell_owner(px, py)
                if own is not None:
                    bi, shift, local_pt = own
                    by_block.setdefault((bi, shift), set()).add(local_pt)

            # Check hard coverage in any touched block
            is_hard = False
            for (bi, _shift), local_pts in by_block.items():
                if any(ht.issubset(local_pts) for ht in hard_sets[bi]):
                    is_hard = True
                    break
            if is_hard:
                covered_hard += 1
                continue

            # Check Theorem 1 soft pairing across TWO DISTINCT physical block translates
            partners = soft_partners_per_orbit.get((rep_p0, d), [])
            distinct_partners = set(partners)
            if len(distinct_partners) >= 2:
                covered_soft += 1
            else:
                uncovered.append((rep_p0, d, len(distinct_partners)))

    covered_total = covered_hard + covered_soft
    return {
        "det": det,
        "total_orbits": total_orbits,
        "covered_hard": covered_hard,
        "covered_soft": covered_soft,
        "covered_total": covered_total,
        "uncovered_count": len(uncovered),
        "ratio": covered_total / total_orbits,
        "blocks_tile_z2": len(coset_owner) == det,
        "sample_uncovered": uncovered[:10],
    }


if __name__ == "__main__":
    import random
    import subprocess
    from connectplay.response_transfer import safe as rt_safe

    # 1. Self-test check_local_raw vs connectplay.response_transfer.safe AND /tmp/slanted_zone private-leaf encoding!
    rng = random.Random(20261213)
    cases = []
    # Handcrafted tricky edge cases: duplicate soft masks, size-1 soft masks, overlapping hard/soft
    cases.extend([
        ([0b11, 0b110], [0b1]),
        ([0b11], [0b1, 0b1]),
        ([0b111], [0b11, 0b11]),
        ([0b111], [0b1, 0b10, 0b100]),
        ([0b110, 0b101], [0b11, 0b11]),
        ([0b1110, 0b1101], [0b11, 0b100, 0b1000]),
        ([], [0b1, 0b1]),
        ([0b11, 0b1100], [0b101, 0b101]),
        ([0b111, 0b1110], [0b10000, 0b10001]),
        ([0b110, 0b1010, 0b1100], [0b1, 0b10, 0b100]),
    ])
    # 200 random small W(H, S) games on 5..7 vertices
    for _ in range(200):
        nv = rng.randint(5, 7)
        nh = rng.randint(1, 5)
        ns = rng.randint(1, 4)
        hard = []
        for _ in range(nh):
            k = rng.randint(2, min(4, nv))
            m = 0
            for v in rng.sample(range(nv), k):
                m |= 1 << v
            hard.append(m)
        soft = []
        for _ in range(ns):
            k = rng.randint(1, min(3, nv))
            m = 0
            for v in rng.sample(range(nv), k):
                m |= 1 << v
            soft.append(m)
        cases.append((hard, soft))

    # Build batch input for /tmp/slanted_zone with private-leaf encoding
    lines = []
    expected_raw = []
    for idx, (hard, soft) in enumerate(cases):
        r1 = check_local_raw(hard, soft)
        r2 = rt_safe(hard, soft)
        assert r1 == r2, f"raw vs rt_safe mismatch on case {idx}: {hard}, {soft}"
        expected_raw.append(r1)
        # Private leaf encoding: real vertices 0..15, private leaves 20, 21, ...
        enc_edges = list(hard) + [s | (1 << (20 + i)) for i, s in enumerate(soft)]
        parts = [f"case_{idx}", "0", "0", "0", str(len(enc_edges))]
        for e in enc_edges:
            vs = sorted(mask_to_frozenset(e))
            parts.append(str(len(vs)))
            parts.extend(map(str, vs))
        lines.append(" ".join(parts))

    proc = subprocess.run(
        ["/tmp/slanted_zone"],
        input="\n".join(lines) + "\n",
        text=True,
        capture_output=True,
        check=True,
    )
    out_lines = proc.stdout.strip().splitlines()
    assert len(out_lines) == len(cases)
    mismatches = 0
    for idx, (line, exp) in enumerate(zip(out_lines, expected_raw, strict=True)):
        toks = line.split()
        verdict = toks[1]
        got_white = verdict == "WHITE"
        if got_white != exp:
            mismatches += 1
            print(f"MISMATCH case {idx}: hard={cases[idx][0]} soft={cases[idx][1]} raw={exp} cpp={verdict}")
    print(f"PRIVATE-LEAF FUZZ AUDIT: {len(cases)} cases checked, {mismatches} mismatches!")
    assert mismatches == 0
