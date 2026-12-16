"""Independent zero-trust verifier for the 0-two-duty sheared 4x4 tiling (60/64 = 15/16 = 93.75%).
Standard library only. Verifies:
1. Exact disjoint tiling of Z^2 under v1=(4,0), v2=(2,4).
2. Exact 7-window plane coverage: 60/64 (H=16, V=16, NE=14, SE=14) with 16 duties (8 size-3, 8 size-4, ZERO size-2).
3. Exact from-empty Maker-Breaker (White defender) win proof with bounded cache and Erdős-Selfridge/pairing leaves.
"""
from collections import defaultdict
from itertools import combinations

V1 = (4, 0)
V2 = (2, 4)
D = ((1, 0), (0, 1), (1, 1), (1, -1))
DNAMES = ("H", "V", "NE", "SE")

CELLS = tuple((x, y) for y in range(4) for x in range(4))

# 8 size-3 diagonal duties + 8 size-4 row/col duties (ZERO size-2 duties!)
DUTIES = (
    # 8 size-3 diagonals
    (1 << 2) | (1 << 5) | (1 << 8),
    (1 << 3) | (1 << 6) | (1 << 9),
    (1 << 0) | (1 << 5) | (1 << 10),
    (1 << 1) | (1 << 6) | (1 << 11),
    (1 << 6) | (1 << 9) | (1 << 12),
    (1 << 7) | (1 << 10) | (1 << 13),
    (1 << 4) | (1 << 9) | (1 << 14),
    (1 << 5) | (1 << 10) | (1 << 15),
    # 4 rows (H)
    0x000F, 0x00F0, 0x0F00, 0xF000,
    # 4 cols (V)
    0x1111, 0x2222, 0x4444, 0x8888,
)

def reduce_pt(x, y):
    q2, ry = divmod(y, 4)
    q1, rx = divmod(x - 2 * q2, 4)
    return (rx, ry), q1, q2

def verify_geometry():
    owner = {}
    for idx, (x, y) in enumerate(CELLS):
        res, q1, q2 = reduce_pt(x, y)
        assert res not in owner
        assert (q1, q2) == (0, 0)
        owner[res] = idx
    assert len(owner) == 16

    assert len(DUTIES) == 16
    assert all(m.bit_count() in (3, 4) for m in DUTIES)
    assert sum(m.bit_count() == 3 for m in DUTIES) == 8
    assert sum(m.bit_count() == 4 for m in DUTIES) == 8

    dir_cov = [0, 0, 0, 0]
    gaps = []
    for d, (dx, dy) in enumerate(D):
        for y0 in range(4):
            for x0 in range(4):
                touch = defaultdict(int)
                for s in range(7):
                    px, py = x0 + s * dx, y0 + s * dy
                    res, q1, q2 = reduce_pt(px, py)
                    idx = owner[res]
                    # Verify inverse coordinate reconstruction
                    cx, cy = CELLS[idx]
                    assert (cx + q1 * V1[0] + q2 * V2[0], cy + q1 * V1[1] + q2 * V2[1]) == (px, py)
                    assert not (touch[(q1, q2)] & (1 << idx))
                    touch[(q1, q2)] |= (1 << idx)
                covered = any(any((m & dm) == dm for dm in DUTIES) for m in touch.values())
                if covered:
                    dir_cov[d] += 1
                else:
                    gaps.append((DNAMES[d], x0, y0))

    assert sum(dir_cov) == 60
    assert dir_cov == [16, 16, 14, 14]
    assert len(gaps) == 4
    print(f"[PASS] Geometry: exact 16-cell tiling, coverage = {sum(dir_cov)}/64 = {sum(dir_cov)/64*100:.4f}%")
    print(f"       Per-direction (H, V, NE, SE) = {tuple(dir_cov)}, gaps = {gaps}")

def bits(x):
    while x:
        lsb = x & -x
        yield lsb
        x ^= lsb

def minimize(ms):
    ms = sorted(set(ms), key=lambda m: (m.bit_count(), m))
    res = []
    for m in ms:
        if not any((m & e) == e for e in res):
            res.append(m)
    return tuple(res)

def verify_local_game():
    all_bits = (1 << 16) - 1
    ONE = 1 << 16
    memo = {}
    MAX_MEMO = 200000
    nodes = [0]

    def has_pairing(r):
        if not r:
            return True
        t = min(r, key=int.bit_count)
        if t.bit_count() < 2:
            return False
        bs = list(bits(t))
        for i in range(len(bs)):
            for j in range(i + 1, len(bs)):
                p = bs[i] | bs[j]
                nxt = []
                ok = True
                for q in r:
                    if (q & p) == p:
                        continue
                    q2 = q & ~p
                    if q2.bit_count() < 2:
                        ok = False
                        break
                    nxt.append(q2)
                if ok and has_pairing(nxt):
                    return True
        return False

    def b_turn(b, w):
        key = (b << 16) | w
        if key in memo:
            return memo[key]
        nodes[0] += 1

        r = []
        seen2 = 0
        for t in DUTIES:
            if t & w:
                continue
            rem = t & ~b
            c = rem.bit_count()
            if c <= 1:
                if len(memo) < MAX_MEMO: memo[key] = False
                return False
            if c == 2:
                if seen2 & rem:
                    if len(memo) < MAX_MEMO: memo[key] = False
                    return False
                seen2 |= rem
            r.append(rem)
        if not r:
            if len(memo) < MAX_MEMO: memo[key] = True
            return True
        r = minimize(r)

        pot = 0
        active = 0
        weight = [0] * 16
        for rem in r:
            c = rem.bit_count()
            wt = ONE >> c
            pot += wt
            active |= rem
            for u in bits(rem):
                weight[u.bit_length() - 1] += wt

        # Exact Erdős-Selfridge on Black's turn: pot < 1/2 guarantees after any Black move pot < 1
        if pot < (ONE >> 1):
            if len(memo) < MAX_MEMO: memo[key] = True
            return True
        if len(r) <= 12 and has_pairing(r):
            if len(memo) < MAX_MEMO: memo[key] = True
            return True

        empty = all_bits & ~(b | w)
        cand_b = sorted(bits(empty & active), key=lambda u: -weight[u.bit_length() - 1])
        for bx in cand_b:
            if not w_turn(b | bx, w, r):
                if len(memo) < MAX_MEMO: memo[key] = False
                return False
        if len(memo) < MAX_MEMO: memo[key] = True
        return True

    def w_turn(b, w, prev_r):
        empty = all_bits & ~(b | w)
        forced = 0
        pot = 0
        active = 0
        ww = [0] * 16
        for t in prev_r:
            rem = t & ~b
            c = rem.bit_count()
            if c == 0:
                return False
            if c == 1:
                forced |= rem
            active |= rem
            wt = ONE >> c
            pot += wt
            for u in bits(rem):
                ww[u.bit_length() - 1] += wt
        # Exact Erdős-Selfridge on White's turn: pot < 1 guarantees White wins by max-weight greedy!
        if pot < ONE:
            return True
        if forced:
            if forced.bit_count() > 1:
                return False
            return b_turn(b, w | forced)
        if not empty:
            return True
        cand_w = sorted(bits(empty & active) if (empty & active) else bits(empty),
                        key=lambda u: -ww[u.bit_length() - 1])
        for wy in cand_w:
            if b_turn(b, w | wy):
                return True
        return False

    assert b_turn(0, 0) is True
    print(f"[PASS] Local game: 16-cell 0-two-duty module is 100% EXACT White WIN from empty (nodes={nodes[0]}, memo={len(memo)})")

if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    verify_geometry()
    verify_local_game()
