"""Analysis and red-team evaluation of using the 15/16 shared ring as a chassis.

Implements:
- Gap segment geometry along positive diagonals d=(1,1).
- Exact local game solvers for debt-1 (black +1 stone) and surplus-1 (white +1 stone)
  8-cell shared-ring blocks.
- Real 7-in-a-row spillover analysis when a single block loses one short target.
- Deterministic 2-mine 17-move crossing attack against conservative K=6 gap interception.
- Potential-guided (Erdos-Selfridge + white live-window) chassis prototype and
  adaptive red-team attacker.
"""

from collections import defaultdict

from connectplay.shared_ring import MATCHINGS, POINTS, TARGETS, first_response, locate

DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))
TARGET_MASKS = tuple(sum(1 << i for i in t) for t in TARGETS)


def has_k_in_a_row(stones, k=7):
    """Return True if stones contain a k-in-a-row under rules-v1."""
    for x, y in stones:
        for dx, dy in DIRECTIONS:
            if all((x + j * dx, y + j * dy) in stones for j in range(k)):
                return True
    return False


def find_win_line(stones, k=7):
    """Return (direction_index, points) if stones contain a k-in-a-row, else None."""
    for x, y in stones:
        for d, (dx, dy) in enumerate(DIRECTIONS):
            pts = tuple((x + j * dx, y + j * dy) for j in range(k))
            if all(p in stones for p in pts):
                return d, pts
    return None


def gap_segment(x, y):
    """Return the 8-cell positive-diagonal gap segment [1_A, 4, 6, 5, 7, 3, 2, 0_B]
    containing (x, y), together with its 6-cell common core C = seg[1:7].
    """
    r = (x - 2 * y) % 8
    offset = (7 - r) % 8
    sx, sy = x - offset, y - offset
    seg = tuple((sx + j, sy + j) for j in range(8))
    return seg, seg[1:7]


def analyze_debt_block(init_black_label):
    """Exact minimax on an 8-cell shared-ring block starting with one black stone
    (debt=1, black to move next, alternating until all 8 cells are filled: 5B/3W).

    Returns (lost_01, min_max_lost_targets, example_lost_target_indices).
    """
    memo = {}

    def minimax(b_mask, w_mask, turn_black):
        occ = b_mask | w_mask
        if occ == 0xFF:
            done = tuple(i for i, tm in enumerate(TARGET_MASKS) if (b_mask & tm) == tm)
            return (1 if 0 in done else 0, len(done), done)
        key = (b_mask, w_mask, turn_black)
        if key in memo:
            return memo[key]
        best = None
        for p in range(8):
            if occ & (1 << p):
                continue
            if turn_black:
                val = minimax(b_mask | (1 << p), w_mask, False)
                if best is None or (val[0], val[1]) > (best[0], best[1]):
                    best = val
            else:
                val = minimax(b_mask, w_mask | (1 << p), True)
                if best is None or (val[0], val[1]) < (best[0], best[1]):
                    best = val
        memo[key] = best
        return best

    return minimax(1 << init_black_label, 0, True)


def analyze_surplus_block(init_white_label):
    """Exact check on an 8-cell shared-ring block starting with one white stone
    (surplus=1, black to move next).

    Returns (white_can_choose_1_skip, survive_black_forced_1_skip).
    """
    def can_white_defend(b_mask, w_mask, skips_left, turn_black, black_chooses_skip, memo):
        if any((b_mask & tm) == tm for tm in TARGET_MASKS):
            return False
        occ = b_mask | w_mask
        if occ == 0xFF:
            return True
        key = (b_mask, w_mask, skips_left, turn_black)
        if key in memo:
            return memo[key]
        if turn_black:
            for p in range(8):
                if occ & (1 << p):
                    continue
                nb = b_mask | (1 << p)
                if any((nb & tm) == tm for tm in TARGET_MASKS):
                    memo[key] = False
                    return False
                if (nb | w_mask) == 0xFF:
                    continue
                if not can_white_defend(nb, w_mask, skips_left, False, black_chooses_skip, memo):
                    memo[key] = False
                    return False
                if (
                    black_chooses_skip
                    and skips_left > 0
                    and not can_white_defend(nb, w_mask, skips_left - 1, True, True, memo)
                ):
                    memo[key] = False
                    return False
            memo[key] = True
            return True
        if (
            not black_chooses_skip
            and skips_left > 0
            and can_white_defend(b_mask, w_mask, skips_left - 1, True, False, memo)
        ):
            memo[key] = True
            return True
        for p in range(8):
            if occ & (1 << p):
                continue
            if can_white_defend(
                b_mask, w_mask | (1 << p), skips_left, True, black_chooses_skip, memo
            ):
                memo[key] = True
                return True
        memo[key] = False
        return False

    w_skip = can_white_defend(0, 1 << init_white_label, 1, True, False, {})
    b_skip = can_white_defend(0, 1 << init_white_label, 1, True, True, {})
    return w_skip, b_skip


def healthy_block_can_black_take(subset_labels):
    """Return True if black can occupy all of subset_labels inside a healthy 8-cell
    block defended by shared_ring.first_response + pair replies.
    """
    target_set = set(subset_labels)
    memo = {}

    def dfs(b_mask, w_mask, pairs):
        if target_set <= {i for i in range(8) if b_mask & (1 << i)}:
            return True
        if any(w_mask & (1 << i) for i in target_set):
            return False
        key = (b_mask, w_mask, pairs)
        if key in memo:
            return memo[key]
        occ = b_mask | w_mask
        for b in range(8):
            if occ & (1 << b):
                continue
            nb = b_mask | (1 << b)
            if target_set <= {i for i in range(8) if nb & (1 << i)}:
                memo[key] = True
                return True
            if b_mask == 0:
                w, rest = first_response(b)
            else:
                (pair,) = [p for p in pairs if b in p]
                w = pair[0] if pair[1] == b else pair[1]
                rest = tuple(p for p in pairs if p != pair)
            if dfs(nb, w_mask | (1 << w), rest):
                memo[key] = True
                return True
        memo[key] = False
        return False

    return dfs(0, 0, ())


def single_target_spillover(target):
    """For a short target in anchor block (0,0), return (total_lines, leaked_lines)
    counting real 7-in-a-row lines through target that are not automatically blocked
    by any neighboring healthy shared-ring block.
    """
    t_coords = {POINTS[i] for i in target}
    lines = set()
    for x, y in t_coords:
        for d, (dx, dy) in enumerate(DIRECTIONS):
            for j in range(7):
                sx, sy = x - j * dx, y - j * dy
                pts = {(sx + k * dx, sy + k * dy) for k in range(7)}
                if t_coords <= pts:
                    lines.add((sx, sy, d))
    leaked = []
    for sx, sy, d in sorted(lines):
        dx, dy = DIRECTIONS[d]
        pts = tuple((sx + k * dx, sy + k * dy) for k in range(7))
        by_block = defaultdict(set)
        for x, y in pts:
            sh, lbl = locate(x, y)
            by_block[sh].add(lbl)
        blocked = any(
            not healthy_block_can_black_take(lbls)
            for sh, lbls in by_block.items()
            if sh != (0, 0)
        )
        if not blocked:
            leaked.append((sx, sy, d, pts))
    return len(lines), leaked


def live_windows_near(stones_self, stones_opp, focus_points, k=7):
    """Enumerate all unblocked k-in-a-row windows intersecting focus_points
    that contain at least one stone of stones_self.
    """
    seen = set()
    res = []
    for x, y in focus_points:
        for d, (dx, dy) in enumerate(DIRECTIONS):
            for j in range(k):
                sx, sy = x - j * dx, y - j * dy
                key = (sx, sy, d)
                if key in seen:
                    continue
                seen.add(key)
                pts = tuple((sx + t * dx, sy + t * dy) for t in range(k))
                if any(p in stones_opp for p in pts):
                    continue
                cnt = sum(1 for p in pts if p in stones_self)
                if cnt > 0:
                    res.append((cnt, pts))
    return res


def max_live_window_count(stones_self, stones_opp, k=7):
    wins = live_windows_near(stones_self, stones_opp, stones_self, k)
    return max((cnt for cnt, _ in wins), default=0)


def is_window_protected_by_healthy_block(pts, block_debt):
    """Return True if pts contains a full short target inside some debt-0 block."""
    by_block = defaultdict(int)
    for x, y in pts:
        sh, lbl = locate(x, y)
        by_block[sh] |= 1 << lbl
    for sh, bmask in by_block.items():
        if block_debt.get(sh, 0) == 0 and any((bmask & tm) == tm for tm in TARGET_MASKS):
            return True
    return False


def two_mine_attack_sequence():
    """Return a 17-move black attack sequence (mines1 + mines0 + H) that defeats
    the 15/16 shared-ring chassis augmented with conservative K=6 gap interception,
    regardless of whether white picks center 0 or 1 on outer-cell openings.
    """
    _seg0, com0 = gap_segment(0, 0)
    seg1, com1 = gap_segment(1, 0)
    mines1 = [seg1[0], *com1[:4]]
    mines0 = list(com0[:5])
    horizontal = [(c, 0) for c in range(7)]
    return mines1 + mines0 + horizontal


def simulate_two_mine_vs_gap_k6(white_pick_center=0):
    """Replay the 17-move 2-mine attack against chassis + K=6 positive-diagonal
    gap interception. Returns (outcome, moves_played, max_white_live).
    """
    seq = two_mine_attack_sequence()
    block_state = {}
    black, white = set(), set()
    max_wt = 0
    for step, bm in enumerate(seq, 1):
        if bm in black or bm in white:
            return "BLACK_BLOCKED", step, max_wt
        black.add(bm)
        if has_k_in_a_row(black, 7):
            return "BLACK_WINS", step, max_wt
        occ = black | white
        seg, _ = gap_segment(*bm)
        wm = None
        for win in (seg[:7], seg[1:]):
            if not any(p in white for p in win) and sum(1 for p in win if p in black) == 6:
                wm = next(p for p in win if p not in occ)
                break
        if wm is None:
            sh, lbl = locate(*bm)
            st = block_state.get(sh)
            if st is None:
                w = 1 if lbl == 0 else (0 if lbl == 1 else white_pick_center)
                hub = 1 - w
                pairs = tuple(
                    tuple(hub if cell == lbl else cell for cell in pair)
                    for pair in MATCHINGS[hub]
                )
                cand = (sh[0] + POINTS[w][0], sh[1] + POINTS[w][1])
                if cand not in occ:
                    wm = cand
                    block_state[sh] = pairs
            else:
                for p in st:
                    if lbl in p:
                        w = p[0] if p[1] == lbl else p[1]
                        cand = (sh[0] + POINTS[w][0], sh[1] + POINTS[w][1])
                        if cand not in occ:
                            wm = cand
                            block_state[sh] = tuple(q for q in st if q != p)
                            break
        if wm is None:
            sh, _ = locate(*bm)
            for i in range(8):
                cand = (sh[0] + POINTS[i][0], sh[1] + POINTS[i][1])
                if cand not in occ:
                    wm = cand
                    break
        white.add(wm)
        if has_k_in_a_row(white, 7):
            return "WHITE_WINS", step, 7
        max_wt = max(max_wt, max_live_window_count(white, black, 7))
    return "UNFINISHED", len(seq), max_wt


class PotentialChassisWhite:
    """15/16 shared-ring chassis augmented with:
    1) immediate white win-in-1,
    2) all-direction 6/7 urgent block,
    3) Erdos-Selfridge potential interception on unprotected live windows,
    4) shared-ring chassis reply with 0/1 center selection.
    """

    def __init__(self, danger_cnt=5, trigger_weight=None, white_weight=0.1):
        self.danger_cnt = danger_cnt
        self.trigger_weight = trigger_weight if trigger_weight is not None else (2**danger_cnt)
        self.white_weight = white_weight
        self.block_pairs = {}
        self.block_debt = defaultdict(int)

    def _white_score(self, p, black, white):
        if self.white_weight <= 0:
            return 0.0
        wins = live_windows_near(white | {p}, black, [p], 7)
        return sum(2**cnt for cnt, _ in wins)

    def reply(self, last_black, black, white):
        occ = black | white
        if white:
            for cnt, pts in live_windows_near(white, black, white, 7):
                if cnt == 6:
                    for p in pts:
                        if p not in occ:
                            return p, "white_win"
        b_wins_all = live_windows_near(black, white, black, 7)
        urgent6 = [pts for cnt, pts in b_wins_all if cnt == 6]
        if urgent6:
            score = defaultdict(int)
            for pts in urgent6:
                for p in pts:
                    if p not in occ:
                        score[p] += 1
            best_p = max(score, key=lambda p: (score[p], self._white_score(p, black, white)))
            sh, _ = locate(*last_black)
            if locate(*best_p)[0] != sh:
                self.block_debt[sh] += 1
            return best_p, "block_6"

        unprotected = [
            (cnt, pts)
            for cnt, pts in b_wins_all
            if not is_window_protected_by_healthy_block(pts, self.block_debt)
        ]
        pt_gain = defaultdict(float)
        max_unprot_cnt = 0
        for cnt, pts in unprotected:
            if cnt > max_unprot_cnt:
                max_unprot_cnt = cnt
            w_val = 2**cnt
            for p in pts:
                if p not in occ:
                    pt_gain[p] += w_val

        if pt_gain:
            best_ic = max(
                pt_gain,
                key=lambda p: pt_gain[p] + self.white_weight * self._white_score(p, black, white),
            )
            if max_unprot_cnt >= self.danger_cnt or pt_gain[best_ic] >= self.trigger_weight:
                sh_b, _ = locate(*last_black)
                sh_w, _ = locate(*best_ic)
                if sh_w != sh_b:
                    self.block_debt[sh_b] += 1
                return best_ic, "potential_ic"

        sh, lbl = locate(*last_black)
        if self.block_debt[sh] == 0:
            pairs = self.block_pairs.get(sh)
            if pairs is None:
                cand_ws = [1] if lbl == 0 else ([0] if lbl == 1 else [0, 1])
                opts = []
                for w in cand_ws:
                    hub = 1 - w
                    new_pairs = tuple(
                        tuple(hub if cell == lbl else cell for cell in pair)
                        for pair in MATCHINGS[hub]
                    )
                    wp = (sh[0] + POINTS[w][0], sh[1] + POINTS[w][1])
                    if wp not in occ:
                        sc = pt_gain.get(wp, 0.0) + self.white_weight * self._white_score(
                            wp, black, white
                        )
                        opts.append((sc, wp, new_pairs))
                if opts:
                    _, wp, new_pairs = max(opts, key=lambda x: x[0])
                    self.block_pairs[sh] = new_pairs
                    return wp, "chassis"
            else:
                for p in pairs:
                    if lbl in p:
                        w = p[0] if p[1] == lbl else p[1]
                        wp = (sh[0] + POINTS[w][0], sh[1] + POINTS[w][1])
                        if wp not in occ:
                            self.block_pairs[sh] = tuple(q for q in pairs if q != p)
                            return wp, "chassis"

        for c in (0, 1):
            cp = (sh[0] + POINTS[c][0], sh[1] + POINTS[c][1])
            if cp not in occ:
                return cp, "debt_center"
        if pt_gain:
            return max(pt_gain, key=lambda p: pt_gain[p]), "debt_potential"
        for i in range(8):
            cp = (sh[0] + POINTS[i][0], sh[1] + POINTS[i][1])
            if cp not in occ:
                return cp, "debt_local"
        for r in range(1, 5):
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    cp = (last_black[0] + dx, last_black[1] + dy)
                    if cp not in occ:
                        return cp, "fallback"
        raise RuntimeError("no legal reply found")


def smart_red_black_move(black, white, block_debt, start_pt=(0, 0)):
    """Heuristic red-team attacker targeting unprotected lines and 1-move double-6 forks."""
    occ = black | white
    if not black:
        return start_pt
    b_wins = live_windows_near(black, white, black, 7)
    for cnt, pts in b_wins:
        if cnt == 6:
            for p in pts:
                if p not in occ:
                    return p
    for cnt, pts in live_windows_near(white, black, white, 7):
        if cnt == 6:
            for p in pts:
                if p not in occ:
                    return p
    cands = {p for _, pts in b_wins for p in pts if p not in occ}
    for p in cands:
        nb = black | {p}
        forced = set()
        for cnt, pts in live_windows_near(nb, white, [p], 7):
            if cnt == 6:
                empties = [q for q in pts if q not in (nb | white)]
                if len(empties) == 1:
                    forced.add(empties[0])
        if len(forced) >= 2:
            return p
    score = defaultdict(float)
    for cnt, pts in b_wins:
        unprot = not is_window_protected_by_healthy_block(pts, block_debt)
        val = (8.0 if unprot else 1.0) * (4.0**cnt)
        for p in pts:
            if p not in occ:
                score[p] += val
    return max(cands, key=lambda p: score[p])


def run_potential_duel(start_pt=(0, 0), danger_cnt=5, max_moves=120):
    """Run smart_red_black_move vs PotentialChassisWhite from start_pt."""
    wa = PotentialChassisWhite(danger_cnt=danger_cnt)
    black, white = set(), set()
    for step in range(1, max_moves + 1):
        bm = smart_red_black_move(black, white, wa.block_debt, start_pt=start_pt)
        black.add(bm)
        wl = find_win_line(black, 7)
        if wl is not None:
            return {
                "outcome": "BLACK_WINS",
                "move": step,
                "debts": sum(wa.block_debt.values()),
                "debt_blocks": sum(1 for v in wa.block_debt.values() if v > 0),
                "win_line": wl,
            }
        wm, _ = wa.reply(bm, black, white)
        white.add(wm)
        wl_w = find_win_line(white, 7)
        if wl_w is not None:
            return {
                "outcome": "WHITE_WINS",
                "move": step,
                "debts": sum(wa.block_debt.values()),
                "debt_blocks": sum(1 for v in wa.block_debt.values() if v > 0),
                "win_line": wl_w,
            }
    return {
        "outcome": "SURVIVED",
        "move": max_moves,
        "debts": sum(wa.block_debt.values()),
        "debt_blocks": sum(1 for v in wa.block_debt.values() if v > 0),
        "win_line": None,
    }
