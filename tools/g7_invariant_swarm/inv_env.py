"""Z3 Symbolic Finite-Window Inductive Invariant Environment for H_4^* (4 x inf).

Mathematical framework (strictly closable to infinite 4 x inf):
- Consider a local strip of width W=4 and height H_STRIP=11 (rows y = 0..10, center y = 5).
- Every H_4^* hyperedge (H4, D4+, D4-, V7) has vertical span <= 7, so it lies completely
  inside at least one 4 x 7 sliding window W_k (rows k..k+6, for k = 0..4).
- A candidate invariant Phi(W_k) is a finite predicate over the {Black, White, Ledger-Pairs}
  configuration inside a 4 x 7 window.
- Soundness & Infinite Closure:
  1. Base Case: Empty board (B=0, W=0, P=0) satisfies Phi(W_k) for all k.
  2. Safety: Phi(W_k) implies no edge in W_k is all-Black (and ideally no naked rem=1).
  3. Local Inductive Step: For ANY strip state S satisfying ∀k Phi(W_k) and ANY uncommitted
     Black move b on the center row y=5, there EXISTS a White reply w within radius R=3 of b
     and a bounded local ledger update P' (at most `max_rewire` removed pairs, all edited pairs
     within radius R of b) such that the updated strip S' STILL satisfies ∀k Phi(W_k).

If ∀S,b ∃(w, P') holds over the finite strip, then by translation invariance the strategy
closes rigorously on the entire infinite 4 x inf hypergraph H_4^* (proving WhiteNonLoss(7)).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable
import z3


W = 4
H_STRIP = 11
WIN_H = 7
CENTER_Y = 5
N_CELLS = W * H_STRIP  # 44 cells


def cid(x: int, y: int) -> int:
    return y * W + x


def cxy(c: int) -> tuple[int, int]:
    return (c % W, c // W)


@dataclass(frozen=True)
class StripEdge:
    idx: int
    kind: str  # "H4", "D4+", "D4-", "V7"
    cells: tuple[int, ...]
    y_min: int
    y_max: int


class H4StripGeometry:
    """Exact H_4^* edges and 4 x 7 sliding windows on the 4 x 11 local strip."""

    def __init__(self, max_pair_dy: int = 3) -> None:
        self.H = H_STRIP
        self.N = N_CELLS
        self.max_pair_dy = max_pair_dy
        self.edges: list[StripEdge] = []
        self._build_edges()

        # 5 overlapping 4 x 7 windows: k = 0..4 covering rows k..k+6
        self.windows: list[dict[str, Any]] = []
        for k in range(H_STRIP - WIN_H + 1):
            w_cells = [cid(x, y) for y in range(k, k + WIN_H) for x in range(W)]
            w_edges = [e for e in self.edges if e.y_min >= k and e.y_max <= k + WIN_H - 1]
            self.windows.append({"k": k, "cells": w_cells, "edges": w_edges})

        # Candidate disjoint pairs (u, v) with u < v and |y(u) - y(v)| <= max_pair_dy
        # that co-occur in at least one H_4^* edge (so pairing them actually covers an edge!)
        edge_cooccur: set[tuple[int, int]] = set()
        for e in self.edges:
            cs = e.cells
            for i in range(len(cs)):
                for j in range(i + 1, len(cs)):
                    u, v = (cs[i], cs[j]) if cs[i] < cs[j] else (cs[j], cs[i])
                    if abs(u // W - v // W) <= max_pair_dy:
                        edge_cooccur.add((u, v))
        self.cand_pairs: list[tuple[int, int]] = sorted(edge_cooccur)
        self.pair_to_idx: dict[tuple[int, int], int] = {p: i for i, p in enumerate(self.cand_pairs)}

        # Precompute incidence maps
        self.cell_pairs: list[list[int]] = [[] for _ in range(self.N)]
        for pid, (u, v) in enumerate(self.cand_pairs):
            self.cell_pairs[u].append(pid)
            self.cell_pairs[v].append(pid)

        # For each edge: which pairs are completely inside the edge, and which touch exactly 1 cell
        self.edge_cover_pairs: list[list[int]] = []
        self.edge_single_pairs: list[list[int]] = []
        for e in self.edges:
            eset = set(e.cells)
            cov = []
            sin = []
            for pid, (u, v) in enumerate(self.cand_pairs):
                iu = u in eset
                iv = v in eset
                if iu and iv:
                    cov.append(pid)
                elif iu or iv:
                    sin.append(pid)
            self.edge_cover_pairs.append(cov)
            self.edge_single_pairs.append(sin)

    def _add(self, kind: str, coords: list[tuple[int, int]]) -> None:
        cells = tuple(cid(x, y) for x, y in coords)
        ys = [y for _, y in coords]
        self.edges.append(StripEdge(idx=len(self.edges), kind=kind, cells=cells, y_min=min(ys), y_max=max(ys)))

    def _build_edges(self) -> None:
        for y in range(H_STRIP):
            self._add("H4", [(0, y), (1, y), (2, y), (3, y)])
            if y + 3 < H_STRIP:
                self._add("D4+", [(0, y), (1, y + 1), (2, y + 2), (3, y + 3)])
            if y - 3 >= 0:
                self._add("D4-", [(0, y), (1, y - 1), (2, y - 2), (3, y - 3)])
            if y + 6 < H_STRIP:
                for x in range(W):
                    self._add("V7", [(x, y + d) for d in range(7)])


class Z3StripVars:
    """Symbolic Z3 variables and derived edge-status helpers for one 4 x 11 strip."""

    def __init__(self, geom: H4StripGeometry, prefix: str = "s") -> None:
        self.geom = geom
        self.prefix = prefix
        self.B = [z3.Bool(f"{prefix}_B_{c}") for c in range(geom.N)]
        self.W = [z3.Bool(f"{prefix}_W_{c}") for c in range(geom.N)]
        self.P = [z3.Bool(f"{prefix}_P_{i}") for i in range(len(geom.cand_pairs))]

        # Derived boolean expressions
        self.cell_paired: list[z3.BoolRef] = [
            z3.Or([self.P[pid] for pid in geom.cell_pairs[c]]) if geom.cell_pairs[c] else z3.BoolVal(False)
            for c in range(geom.N)
        ]
        # Edge is neutralized if White has a stone in it OR any committed pair is a subset of it
        self.edge_white: list[z3.BoolRef] = [
            z3.Or([self.W[c] for c in e.cells]) for e in geom.edges
        ]
        self.edge_paired: list[z3.BoolRef] = [
            z3.Or([self.P[pid] for pid in geom.edge_cover_pairs[e.idx]])
            if geom.edge_cover_pairs[e.idx]
            else z3.BoolVal(False)
            for e in geom.edges
        ]
        self.edge_live: list[z3.BoolRef] = [
            z3.And(z3.Not(self.edge_white[e.idx]), z3.Not(self.edge_paired[e.idx]))
            for e in geom.edges
        ]
        # Number of Black stones in edge (valid when edge is live -> empty = len(e) - b_cnt)
        self.edge_b_cnt: list[z3.ArithRef] = [
            z3.Sum([z3.If(self.B[c], 1, 0) for c in e.cells]) for e in geom.edges
        ]
        self.edge_rem: list[z3.ArithRef] = [
            len(e.cells) - self.edge_b_cnt[e.idx] for e in geom.edges
        ]
        # Poison exposure: edge is live AND at least one of its empty cells is in a pair whose partner is NOT in e
        self.edge_poisoned: list[z3.BoolRef] = [
            z3.And(
                self.edge_live[e.idx],
                z3.Or([self.P[pid] for pid in geom.edge_single_pairs[e.idx]])
                if geom.edge_single_pairs[e.idx]
                else z3.BoolVal(False),
            )
            for e in geom.edges
        ]
        # Worst-case effective remaining empty cells: counts each single-endpoint paired cell
        # in e as a worst-case Black stone (so retiring any pair u->v NEVER decreases eff_rem!).
        self.edge_single_cnt: list[z3.ArithRef] = [
            z3.Sum([z3.If(self.P[pid], 1, 0) for pid in geom.edge_single_pairs[e.idx]])
            if geom.edge_single_pairs[e.idx]
            else z3.IntVal(0)
            for e in geom.edges
        ]
        self.edge_eff_rem: list[z3.ArithRef] = [
            self.edge_rem[e.idx] - self.edge_single_cnt[e.idx] for e in geom.edges
        ]

    def add_well_formed_constraints(self, solver: z3.Solver) -> None:
        geom = self.geom
        # Disjoint B and W
        for c in range(geom.N):
            solver.add(z3.Not(z3.And(self.B[c], self.W[c])))
        # Pairs must lie on empty cells
        for pid, (u, v) in enumerate(geom.cand_pairs):
            solver.add(
                z3.Implies(
                    self.P[pid],
                    z3.And(z3.Not(self.B[u]), z3.Not(self.W[u]), z3.Not(self.B[v]), z3.Not(self.W[v])),
                )
            )
        # Disjoint ledger: each cell belongs to at most 1 committed pair
        for c in range(geom.N):
            pids = geom.cell_pairs[c]
            if len(pids) > 1:
                solver.add(z3.AtMost(*[self.P[pid] for pid in pids], 1))

    def fix_concrete(self, solver: z3.Solver, B_set: set[int], W_set: set[int], P_set: set[int]) -> None:
        for c in range(self.geom.N):
            solver.add(self.B[c] if c in B_set else z3.Not(self.B[c]))
            solver.add(self.W[c] if c in W_set else z3.Not(self.W[c]))
        for pid in range(len(self.geom.cand_pairs)):
            solver.add(self.P[pid] if pid in P_set else z3.Not(self.P[pid]))


def extract_model_state(model: z3.ModelRef, sv: Z3StripVars) -> tuple[set[int], set[int], set[int]]:
    B_set = {c for c in range(sv.geom.N) if z3.is_true(model.eval(sv.B[c], model_completion=True))}
    W_set = {c for c in range(sv.geom.N) if z3.is_true(model.eval(sv.W[c], model_completion=True))}
    P_set = {pid for pid in range(len(sv.geom.cand_pairs)) if z3.is_true(model.eval(sv.P[pid], model_completion=True))}
    return B_set, W_set, P_set


def render_strip_ascii(geom: H4StripGeometry, B_set: set[int], W_set: set[int], P_set: set[int], black_move: int = -1) -> str:
    plab: dict[int, str] = {}
    alpha = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    for idx, pid in enumerate(sorted(P_set)):
        u, v = geom.cand_pairs[pid]
        ch = alpha[idx % len(alpha)]
        plab[u] = ch
        plab[v] = ch
    lines = ["  y | x=0 x=1 x=2 x=3"]
    for y in range(geom.H):
        row = []
        for x in range(W):
            c = cid(x, y)
            if c == black_move:
                row.append("*B*")
            elif c in B_set:
                row.append(" B ")
            elif c in W_set:
                row.append(" W ")
            elif c in plab:
                row.append(f"({plab[c]})")
            else:
                row.append(" . ")
        mark = " <-- attack row" if y == CENTER_Y else ""
        lines.append(f"{y:3d} | " + " ".join(row) + mark)
    return "\n".join(lines)


def check_base_and_safety(
    geom: H4StripGeometry,
    add_window_invariant_fn: Callable,
    timeout_ms: int = 3000,
) -> tuple[bool, str]:
    """Verify:
    1) Base Case: Empty strip satisfies Phi on all 5 windows.
    2) Safety: Phi(window) mathematically implies NO edge in that window is all-Black.
    """
    # 1. Base case
    s_base = z3.Solver()
    s_base.set("timeout", timeout_ms)
    sv = Z3StripVars(geom, "base")
    sv.add_well_formed_constraints(s_base)
    sv.fix_concrete(s_base, set(), set(), set())
    for win in geom.windows:
        add_window_invariant_fn(s_base, geom, sv, win)
    if s_base.check() != z3.sat:
        return False, "BASE_CASE_FAILED: Empty board does not satisfy invariant Phi!"

    # 2. Safety: check if there exists a window satisfying Phi that still has an all-Black edge
    s_safe = z3.Solver()
    s_safe.set("timeout", timeout_ms)
    sv2 = Z3StripVars(geom, "safe")
    sv2.add_well_formed_constraints(s_safe)
    win_mid = geom.windows[2]  # middle 4x7 window
    add_window_invariant_fn(s_safe, geom, sv2, win_mid)
    all_black_any = z3.Or([z3.And([sv2.B[c] for c in e.cells]) for e in win_mid["edges"]])
    s_safe.add(all_black_any)
    res = s_safe.check()
    if res == z3.sat:
        return False, "SAFETY_FAILED: Invariant Phi allows an already-completed all-Black edge!"
    if res == z3.unknown:
        return False, "SAFETY_TIMEOUT: Z3 timed out checking safety of Phi."

    return True, ""


def check_local_inductive_response(
    geom: H4StripGeometry,
    add_window_invariant_fn: Callable,
    B_set: set[int],
    W_set: set[int],
    P_set: set[int],
    b_move: int,
    radius: int = 3,
    max_rewire: int = 1,
    timeout_ms: int = 2500,
) -> tuple[str, str]:
    """Given concrete legal state (B_set, W_set, P_set) satisfying ∀k Phi(W_k)
    and uncommitted Black move b_move on CENTER_Y:
    Ask Z3 whether there EXISTS a local White reply w (|y(w)-y(b)| <= radius)
    and local ledger update P' (at most max_rewire removed pairs, all edited pairs
    within radius of b_move) such that ALL 5 windows on the 4x11 strip satisfy Phi!

    Returns: ("SAT" | "UNSAT" | "UNKNOWN", detail_msg)
    """
    B_after = B_set | {b_move}
    # Immediate Black win?
    for e in geom.edges:
        if all(c in B_after for c in e.cells):
            return "UNSAT", f"IMMEDIATE_BLACK_WIN on {e.kind} cells={e.cells} after b={b_move}"

    by = b_move // W
    local_cells = {c for c in range(geom.N) if abs(c // W - by) <= radius}
    local_empty = [c for c in local_cells if c not in B_after and c not in W_set]
    if not local_empty:
        return "UNSAT", f"NO_LOCAL_EMPTY_CELL within radius={radius} of b={b_move}"

    s = z3.Solver()
    s.set("timeout", timeout_ms)
    sv = Z3StripVars(geom, "nxt")
    sv.add_well_formed_constraints(s)

    # B' is fixed to B_after
    for c in range(geom.N):
        s.add(sv.B[c] if c in B_after else z3.Not(sv.B[c]))

    # W' = W_set union {exactly one w in local_empty}
    new_w_vars = []
    for c in range(geom.N):
        if c in W_set:
            s.add(sv.W[c])
        elif c in local_empty:
            new_w_vars.append(sv.W[c])
        else:
            s.add(z3.Not(sv.W[c]))
    s.add(z3.PbEq([(v, 1) for v in new_w_vars], 1))

    # Ledger locality: any pair NOT completely inside local_cells MUST keep its old value
    removed_flags = []
    for pid, (u, v) in enumerate(geom.cand_pairs):
        in_loc = (u in local_cells) and (v in local_cells)
        was_on = pid in P_set
        if not in_loc:
            s.add(sv.P[pid] if was_on else z3.Not(sv.P[pid]))
        else:
            if was_on:
                removed_flags.append(z3.Not(sv.P[pid]))
    if removed_flags:
        s.add(z3.AtMost(*removed_flags, max_rewire))

    # All 5 windows must satisfy Phi after the move!
    for win in geom.windows:
        add_window_invariant_fn(s, geom, sv, win)

    res = s.check()
    if res == z3.sat:
        return "SAT", ""
    if res == z3.unsat:
        return "UNSAT", f"NO_LOCAL_CLOSURE (radius={radius}, max_rewire={max_rewire}) after b={b_move}{cxy(b_move)}"
    return "UNKNOWN", f"Z3_TIMEOUT checking local closure after b={b_move}"
