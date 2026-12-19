"""Exact H_4^* (4 x L y-torus) environment and persistent pairing-ledger verifier.

Hypergraph H_4^* on a 4 x L y-torus (width W=4, height L, wrap-around in y):
- Cells: c = y * 4 + x, x in {0,1,2,3}, y in {0..L-1}
- Edges (zero 2-edges, zero 3-edges; exact ES/cell = 7/128 = 0.0546875):
  * Horizontal 4-edges: {(0,y), (1,y), (2,y), (3,y)}
  * Diag-down 4-edges:  {(0,y), (1,y+1), (2,y+2), (3,y+3)} mod L
  * Diag-up 4-edges:    {(0,y), (1,y-1), (2,y-2), (3,y-3)} mod L
  * Vertical 7-edges:   {(x,y+k) mod L : k=0..6} for each x in {0..3}
"""

from __future__ import annotations

from dataclasses import dataclass, field
import random
from typing import Callable


W = 4


def cell_id(x: int, y: int, L: int) -> int:
    return (y % L) * W + x


def cell_xy(c: int) -> tuple[int, int]:
    return (c % W, c // W)


def torus_dy(y1: int, y2: int, L: int) -> int:
    d = abs(y1 - y2) % L
    return min(d, L - d)


def cell_dy(c1: int, c2: int, L: int) -> int:
    return torus_dy(c1 // W, c2 // W, L)


@dataclass
class EdgeInfo:
    idx: int
    kind: str  # "H4", "D4+", "D4-", "V7"
    cells: tuple[int, ...]
    mask: int
    center_y: int


class H4Torus:
    """Immutable hypergraph structure for H_4^* on a 4 x L y-torus."""

    def __init__(self, L: int = 20) -> None:
        if L < 8:
            raise ValueError("L must be >= 8 for H_4^* y-torus")
        self.L = L
        self.N = W * L
        self.edges: list[EdgeInfo] = []
        self.cell_edges: list[list[int]] = [[] for _ in range(self.N)]
        self._build_edges()

    def _add_edge(self, kind: str, coords: list[tuple[int, int]], center_y: int) -> None:
        cells = tuple(cell_id(x, y, self.L) for x, y in coords)
        mask = 0
        for c in cells:
            mask |= 1 << c
        idx = len(self.edges)
        self.edges.append(EdgeInfo(idx=idx, kind=kind, cells=cells, mask=mask, center_y=center_y % self.L))
        for c in cells:
            self.cell_edges[c].append(idx)

    def _build_edges(self) -> None:
        L = self.L
        for y in range(L):
            self._add_edge("H4", [(0, y), (1, y), (2, y), (3, y)], y)
            self._add_edge("D4+", [(0, y), (1, y + 1), (2, y + 2), (3, y + 3)], (y + 1) % L)
            self._add_edge("D4-", [(0, y), (1, y - 1), (2, y - 2), (3, y - 3)], (y - 1) % L)
            for x in range(W):
                self._add_edge("V7", [(x, y + k) for k in range(7)], (y + 3) % L)

    def window_cells(self, center_y: int, radius: int) -> list[int]:
        out: list[int] = []
        for dy in range(-radius, radius + 1):
            y = (center_y + dy) % self.L
            base = y * W
            out.extend((base, base + 1, base + 2, base + 3))
        return out


@dataclass
class GameState:
    torus: H4Torus
    black: int = 0
    white: int = 0
    # Persistent disjoint pairing ledger: maps cell -> partner cell (symmetric)
    ledger: dict[int, int] = field(default_factory=dict)
    history: list[tuple[int, int]] = field(default_factory=list)  # (b_move, w_move)

    def is_empty(self, c: int) -> bool:
        return ((self.black | self.white) & (1 << c)) == 0

    def pairs(self) -> list[tuple[int, int]]:
        out: list[tuple[int, int]] = []
        for u, v in self.ledger.items():
            if u < v:
                out.append((u, v))
        return out

    def check_black_win(self) -> EdgeInfo | None:
        b = self.black
        for e in self.torus.edges:
            if (e.mask & b) == e.mask:
                return e
        return None

    def uncovered_edge_stats(self) -> tuple[float, float, int, int, int]:
        """Compute residual Erdős–Selfridge potential on edges NOT dead by White
        AND NOT completely containing any committed pair {u, v} in ledger.

        Returns:
          (total_es, max_window8_es, size1_threats, size2_threats, worst_window_y)
        """
        b = self.black
        w = self.white
        L = self.torus.L
        pair_masks = [(1 << u) | (1 << v) for u, v in self.pairs()]

        row_es = [0.0] * L
        total_es = 0.0
        size1 = 0
        size2 = 0

        for e in self.torus.edges:
            if e.mask & w:
                continue  # already killed by White
            # If any committed pair {u, v} is a subset of e, Breaker is guaranteed
            # to get at least one stone in e -> edge is neutralized by the ledger.
            covered = False
            for pm in pair_masks:
                if (e.mask & pm) == pm:
                    covered = True
                    break
            if covered:
                continue
            rem = (e.mask & ~b).bit_count()
            if rem == 0:
                weight = 1.0
            else:
                weight = 0.5 ** rem
                if rem == 1:
                    size1 += 1
                elif rem == 2:
                    size2 += 1
            total_es += weight
            row_es[e.center_y] += weight

        max_win = 0.0
        worst_y = 0
        win_len = min(8, L)
        for y in range(L):
            s = sum(row_es[(y + k) % L] for k in range(win_len))
            if s > max_win:
                max_win = s
                worst_y = y
        return total_es, max_win, size1, size2, worst_y

    def render_ascii(self, focus_y: int | None = None, radius: int = 6) -> str:
        L = self.torus.L
        if focus_y is None:
            ys = list(range(L))
        else:
            ys = [(focus_y + dy) % L for dy in range(-radius, radius + 1)]
        pair_labels: dict[int, str] = {}
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        for idx, (u, v) in enumerate(self.pairs()):
            ch = alphabet[idx % len(alphabet)]
            pair_labels[u] = ch
            pair_labels[v] = ch

        lines = ["  y | x=0 x=1 x=2 x=3"]
        for y in ys:
            row_str = []
            for x in range(W):
                c = y * W + x
                if self.black & (1 << c):
                    row_str.append(" B ")
                elif self.white & (1 << c):
                    row_str.append(" W ")
                elif c in pair_labels:
                    row_str.append(f"({pair_labels[c]})")
                else:
                    row_str.append(" . ")
            lines.append(f"{y:3d} | " + " ".join(row_str))
        return "\n".join(lines)


def validate_and_apply_breaker(
    state: GameState,
    black_move: int,
    policy_fn: Callable,
    max_radius: int = 4,
    max_rewire: int = 2,
) -> tuple[bool, str, int, int, int]:
    """Apply Black move, enforce persistent ledger contract, and invoke Breaker policy.

    Returns:
      (ok, error_msg, white_move, used_radius, rewired_pairs)
    """
    torus = state.torus
    L = torus.L
    if not (0 <= black_move < torus.N) or not state.is_empty(black_move):
        return False, f"Invalid black move {black_move}", -1, 0, 0

    state.black |= 1 << black_move

    # Immediate Black win check before Breaker moves
    win_edge = state.check_black_win()
    if win_edge is not None:
        return False, f"BLACK_WINS on {win_edge.kind} cells={win_edge.cells}", -1, 0, 0

    # HARD CONTRACT 1: If Black played on a committed ledger cell, Breaker MUST
    # immediately reply with its partner and retire the pair (zero double-borrowing).
    if black_move in state.ledger:
        partner = state.ledger.pop(black_move)
        state.ledger.pop(partner, None)
        if not state.is_empty(partner):
            return False, f"Corrupted ledger: partner {partner} not empty", -1, 0, 0
        state.white |= 1 << partner
        state.history.append((black_move, partner))
        return True, "", partner, cell_dy(black_move, partner, L), 0

    # Uncommitted Black move: call evolved Breaker policy
    old_pairs = set(state.pairs())
    ledger_copy = dict(state.ledger)
    try:
        res = policy_fn(torus, state.black, state.white, ledger_copy, black_move, max_radius, max_rewire)
    except Exception as exc:
        return False, f"Policy exception: {type(exc).__name__}: {exc}", -1, 0, 0

    if not isinstance(res, tuple) or len(res) != 2:
        return False, "Policy must return (white_move, new_ledger_pairs)", -1, 0, 0

    w_move, new_pairs_raw = res
    if not isinstance(w_move, int) or not (0 <= w_move < torus.N):
        return False, f"Invalid white_move={w_move}", -1, 0, 0
    if not state.is_empty(w_move):
        return False, f"White move {w_move} is occupied", -1, 0, 0

    used_radius = cell_dy(black_move, w_move, L)
    if used_radius > max_radius:
        return False, f"White move {w_move} exceeds max_radius={max_radius} (dy={used_radius})", -1, used_radius, 0

    # Validate new_pairs_raw
    new_pairs: set[tuple[int, int]] = set()
    used_in_ledger: set[int] = set()
    occupied_after = state.black | state.white | (1 << w_move)
    try:
        for pair in new_pairs_raw:
            u, v = int(pair[0]), int(pair[1])
            if u == v or not (0 <= u < torus.N) or not (0 <= v < torus.N):
                return False, f"Invalid pair ({u}, {v})", -1, used_radius, 0
            if (occupied_after & (1 << u)) or (occupied_after & (1 << v)):
                return False, f"Pair ({u}, {v}) touches occupied cell", -1, used_radius, 0
            if u in used_in_ledger or v in used_in_ledger:
                return False, f"Overlapping pair ({u}, {v}) in ledger", -1, used_radius, 0
            used_in_ledger.add(u)
            used_in_ledger.add(v)
            p_norm = (u, v) if u < v else (v, u)
            new_pairs.add(p_norm)
    except Exception as exc:
        return False, f"Malformed new_ledger_pairs: {exc}", -1, used_radius, 0

    removed_pairs = old_pairs - new_pairs
    added_pairs = new_pairs - old_pairs

    # Enforce bounded rewiring & locality on all removed/added pairs
    if len(removed_pairs) > max_rewire:
        return False, f"Rewired {len(removed_pairs)} pairs > max_rewire={max_rewire}", -1, used_radius, len(removed_pairs)

    for u, v in removed_pairs | added_pairs:
        du = cell_dy(black_move, u, L)
        dv = cell_dy(black_move, v, L)
        used_radius = max(used_radius, du, dv)
        if du > max_radius or dv > max_radius:
            return (
                False,
                f"Ledger edit ({u},{v}) outside max_radius={max_radius} from b={black_move} (du={du}, dv={dv})",
                -1,
                used_radius,
                len(removed_pairs),
            )
        if cell_dy(u, v, L) > max_radius + 2:
            return (
                False,
                f"Pair ({u},{v}) span dy={cell_dy(u, v, L)} too wide (> {max_radius + 2})",
                -1,
                used_radius,
                len(removed_pairs),
            )

    # Commit move and updated ledger
    state.white |= 1 << w_move
    new_ledger: dict[int, int] = {}
    for u, v in new_pairs:
        new_ledger[u] = v
        new_ledger[v] = u
    state.ledger = new_ledger
    state.history.append((black_move, w_move))
    return True, "", w_move, used_radius, len(removed_pairs)


# ---------------------------------------------------------------------------
# Strong Adversarial Makers (Targeting Track 45 Dual-Center & Uncovered Edges)
# ---------------------------------------------------------------------------

def _score_black_candidates(
    state: GameState,
    focus_ys: list[int] | None = None,
    prefer_uncommitted: float = 1.15,
    vertical_bonus: float = 1.0,
    ledger_burn_bonus: float = 0.0,
    rng: random.Random | None = None,
) -> int:
    torus = state.torus
    L = torus.L
    b = state.black
    w = state.white
    occ = b | w
    pair_masks = [(1 << u) | (1 << v) for u, v in state.pairs()]

    # Precompute live edge weights (uncovered vs ledger-covered)
    edge_weight = [0.0] * len(torus.edges)
    immediate_win_move = -1

    for e in torus.edges:
        if e.mask & w:
            continue
        rem_mask = e.mask & ~b
        rem = rem_mask.bit_count()
        if rem == 1:
            immediate_win_move = rem_mask.bit_length() - 1
            return immediate_win_move
        covered = any((e.mask & pm) == pm for pm in pair_masks)
        base = 0.5 ** (rem - 1)  # potential after Black plays in this edge
        if e.kind == "V7":
            base *= vertical_bonus
        if not covered:
            base *= 3.5  # strongly prefer uncovered edges!
        else:
            base *= 0.35
        edge_weight[e.idx] = base

    best_c = -1
    best_sc = -1e18
    for c in range(torus.N):
        if occ & (1 << c):
            continue
        sc = 0.0
        for eidx in torus.cell_edges[c]:
            sc += edge_weight[eidx]
        if c in state.ledger:
            sc = sc * 0.85 + ledger_burn_bonus
        else:
            sc *= prefer_uncommitted
        if focus_ys is not None:
            cy = c // W
            min_d = min(torus_dy(cy, fy, L) for fy in focus_ys)
            sc *= 1.0 / (1.0 + 0.18 * min_d)
        if rng is not None:
            sc += rng.uniform(0.0, 0.03)
        if sc > best_sc:
            best_sc = sc
            best_c = c
    return best_c


def run_match(
    torus: H4Torus,
    policy_fn: Callable,
    scenario: str,
    max_plies: int = 40,
    max_radius: int = 4,
    max_rewire: int = 2,
    seed: int = 0,
) -> dict:
    """Run one adversarial Maker vs Breaker match on 4 x L y-torus."""
    state = GameState(torus=torus)
    rng = random.Random(seed)
    L = torus.L

    max_win_es = 0.0
    max_used_radius = 0
    total_rewires = 0
    ledger_sizes: list[int] = []
    worst_s1 = 0
    worst_s2 = 0
    fail_reason = ""
    fail_ply = -1

    for ply in range(max_plies):
        if (state.black | state.white).bit_count() >= torus.N - 2:
            break

        if scenario == "dual_center_atk2":
            # Track 45 style: alternate between two centers separated by L//2
            focus = [3] if (ply % 2 == 0) else [(3 + L // 2) % L]
            b_move = _score_black_candidates(state, focus_ys=focus, prefer_uncommitted=1.25, vertical_bonus=1.2)
        elif scenario == "dual_center_shift":
            # Two centers at distance L//2 - 2 (tests boundary interaction between windows)
            focus = [2] if (ply % 2 == 0) else [(2 + L // 2 - 2) % L]
            b_move = _score_black_candidates(state, focus_ys=focus, prefer_uncommitted=1.3, vertical_bonus=1.1)
        elif scenario == "tri_center_stretch":
            centers = [0, L // 3, (2 * L) // 3]
            focus = [centers[ply % 3]]
            b_move = _score_black_candidates(state, focus_ys=focus, prefer_uncommitted=1.2, vertical_bonus=1.0)
        elif scenario == "greedy_uncovered":
            b_move = _score_black_candidates(state, focus_ys=None, prefer_uncommitted=1.35, vertical_bonus=1.15)
        elif scenario == "ledger_burn_v7":
            # Alternately burn committed pairs and build vertical 7-lines
            burn = 0.45 if (ply % 3 == 1) else 0.0
            b_move = _score_black_candidates(state, focus_ys=None, prefer_uncommitted=1.05, vertical_bonus=1.6, ledger_burn_bonus=burn)
        else:  # randomized strong threat
            focus = [rng.randrange(L)] if (ply % 4 == 0) else None
            b_move = _score_black_candidates(state, focus_ys=focus, prefer_uncommitted=1.2, vertical_bonus=1.1, rng=rng)

        if b_move < 0:
            break

        ok, err, _w_move, u_rad, rew = validate_and_apply_breaker(
            state, b_move, policy_fn, max_radius=max_radius, max_rewire=max_rewire
        )
        max_used_radius = max(max_used_radius, u_rad)
        total_rewires += rew
        if not ok:
            fail_reason = err
            fail_ply = ply + 1
            break

        _, win_es, s1, s2, _ = state.uncovered_edge_stats()
        max_win_es = max(max_win_es, win_es)
        worst_s1 = max(worst_s1, s1)
        worst_s2 = max(worst_s2, s2)
        ledger_sizes.append(len(state.ledger) // 2)

    survived = max_plies if fail_ply < 0 else fail_ply - 1
    avg_pairs = (sum(ledger_sizes) / len(ledger_sizes)) if ledger_sizes else 0.0
    _, final_win_es, final_s1, final_s2, worst_y = state.uncovered_edge_stats()

    diag = ""
    if fail_reason:
        focus_y = (state.history[-1][0] // W) if state.history else worst_y
        recent = state.history[-6:]
        diag = (
            f"Scenario={scenario} FAILED at ply {fail_ply}/{max_plies}: {fail_reason}\n"
            f"Recent moves (b,w): {recent}\n"
            f"max_window8_es={max_win_es:.4f}, worst_s1={worst_s1}, worst_s2={worst_s2}, avg_pairs={avg_pairs:.1f}\n"
            f"{state.render_ascii(focus_y=focus_y, radius=5)}"
        )

    return {
        "scenario": scenario,
        "survived": survived,
        "max_plies": max_plies,
        "passed": fail_ply < 0,
        "fail_reason": fail_reason,
        "max_window8_es": max_win_es,
        "final_window8_es": final_win_es,
        "worst_s1": worst_s1,
        "worst_s2": worst_s2,
        "max_used_radius": max_used_radius,
        "avg_pairs": avg_pairs,
        "total_rewires": total_rewires,
        "diag": diag,
    }
