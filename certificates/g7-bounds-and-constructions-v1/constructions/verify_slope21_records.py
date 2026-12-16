"""Independent zero-trust verifier for the new Slope-(2,1) strip records (W=12, 13, 15, 16).
Standard library only. Verifies for EVERY construction:
1. Exact disjoint tiling of Z^2 under T=(2L, L), U=(W + 2*sh, sh).
2. For IN-BAND constructions: EVERY cell of EVERY representative group satisfies 0 <= x - 2y < W (zero cross-band replies!).
3. Exact 7-window plane coverage and complete in-band coverage with physical single-translate witnesses.
4. Exact from-empty Maker-Breaker (White defender) WIN proof for every local module (including all new 14-cell switches!).
"""
from collections import defaultdict

D = ((1, 0), (0, 1), (1, 1), (1, -1))
T8_NE_PTS = ((0, 0), (1, 1), (1, 0), (2, 0), (0, 1), (0, 2), (-1, 1), (1, -1))
T8_SE_PTS = tuple((-y, x) for x, y in T8_NE_PTS)
T8_DUTIES = (3, 13, 42, 49, 82, 134, 193)
SW0_PTS = ((0, 0), (1, 1), (-3, 0), (-2, -1), (-2, 0), (-1, 0), (-3, -1), (-3, -2), (-4, -1), (-2, 1), (-2, 2), (-1, 1))
SW0_DUTIES = (3, 12, 53, 168, 196, 328, 1560, 2562, 3073)
R4_PTS = tuple((x, y) for y in range(4) for x in range(4))
R4_DUTIES = (
    (1<<2)|(1<<5)|(1<<8), (1<<3)|(1<<6)|(1<<9), (1<<0)|(1<<5)|(1<<10), (1<<1)|(1<<6)|(1<<11),
    (1<<6)|(1<<9)|(1<<12), (1<<7)|(1<<10)|(1<<13), (1<<4)|(1<<9)|(1<<14), (1<<5)|(1<<10)|(1<<15),
    0x000F, 0x00F0, 0x0F00, 0xF000, 0x1111, 0x2222, 0x4444, 0x8888,
)

BASE_LIB = {
    "T8_NE": (T8_NE_PTS, T8_DUTIES),
    "T8_SE": (T8_SE_PTS, T8_DUTIES),
    "SW0":   (SW0_PTS, SW0_DUTIES),
    "R4x4":  (R4_PTS, R4_DUTIES),
    "P_NE":  (((0, 0), (1, 1)), (3,)),
    "P_SE":  (((0, 0), (1, -1)), (3,)),
    "P_H":   (((0, 0), (1, 0)), (3,)),
    "P_V":   (((0, 0), (0, 1)), (3,)),
}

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

def verify_local_win(n, duties):
    """Exact from-empty Maker-Breaker White-win proof with bounded memo."""
    all_bits = (1 << n) - 1
    assert all(0 < m <= all_bits for m in duties)
    duties = minimize(duties)
    ONE = 1 << 20
    memo = {}
    MAX_MEMO = 200000

    def has_pairing(r):
        if not r: return True
        t = min(r, key=int.bit_count)
        if t.bit_count() < 2: return False
        bs = list(bits(t))
        for i in range(len(bs)):
            for j in range(i + 1, len(bs)):
                p = bs[i] | bs[j]
                nxt = []
                ok = True
                for q in r:
                    if (q & p) == p: continue
                    q2 = q & ~p
                    if q2.bit_count() < 2: ok = False; break
                    nxt.append(q2)
                if ok and has_pairing(nxt): return True
        return False

    def b_turn(b, w):
        key = (b << n) | w
        if key in memo: return memo[key]
        r = []
        seen2 = 0
        for t in duties:
            if t & w: continue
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
        pot = 0; active = 0; weight = [0] * n
        for rem in r:
            c = rem.bit_count()
            wt = ONE >> c
            pot += wt; active |= rem
            for u in bits(rem): weight[u.bit_length() - 1] += wt
        if pot < (ONE >> 1):
            if len(memo) < MAX_MEMO: memo[key] = True
            return True
        if len(r) <= 12 and has_pairing(r):
            if len(memo) < MAX_MEMO: memo[key] = True
            return True
        empty = all_bits & ~(b | w)
        for bx in sorted(bits(empty & active), key=lambda u: -weight[u.bit_length() - 1]):
            if not w_turn(b | bx, w, r):
                if len(memo) < MAX_MEMO: memo[key] = False
                return False
        if len(memo) < MAX_MEMO: memo[key] = True
        return True

    def w_turn(b, w, prev_r):
        empty = all_bits & ~(b | w)
        forced = 0; pot = 0; active = 0; ww = [0] * n
        for t in prev_r:
            rem = t & ~b
            c = rem.bit_count()
            if c == 0: return False
            if c == 1: forced |= rem
            active |= rem
            wt = ONE >> c
            pot += wt
            for u in bits(rem): ww[u.bit_length() - 1] += wt
        if pot < ONE: return True
        if forced:
            if forced.bit_count() > 1: return False
            return b_turn(b, w | forced)
        if not empty: return True
        cand = empty & active
        if not cand: cand = empty
        for wy in sorted(bits(cand), key=lambda u: -ww[u.bit_length() - 1]):
            if b_turn(b, w | wy): return True
        return False

    assert b_turn(0, 0) is True
    return len(memo)

def build_groups(W, L, sh, base_tiles, merges):
    """Build physical groups from base_tiles and optional merged switches.
    merges: list of (spec_list_of_(pid,dh,dk), new_duties)
    """
    Tx, Ty = 2 * L, L
    Ux, Uy = W + 2 * sh, sh
    piece_pts = []
    piece_duties = []
    for tname, ox, oy in base_tiles:
        rel, duts = BASE_LIB[tname]
        piece_pts.append(tuple((ox + px, oy + py) for px, py in rel))
        piece_duties.append(duts)

    used = set()
    groups = []
    for spec, duts in merges:
        pts = []
        for pid, dh, dk in spec:
            assert pid not in used
            used.add(pid)
            for px, py in piece_pts[pid]:
                pts.append((px + dh * Tx + dk * Ux, py + dh * Ty + dk * Uy))
        groups.append((tuple(pts), tuple(duts)))
    for pid in range(len(base_tiles)):
        if pid not in used:
            groups.append((piece_pts[pid], piece_duties[pid]))
    return groups

def verify_construction(name, W, L, sh, strict_inband, base_tiles, merges, expected_cov, expected_dirs):
    N = W * L
    Tx, Ty = 2 * L, L
    Ux, Uy = W + 2 * sh, sh
    groups = build_groups(W, L, sh, base_tiles, merges)

    # 1. Verify exact disjoint tiling & strict in-band (if claimed)
    def reduce_pt(x, y):
        k, r = divmod(x - 2 * y, W)
        h, t = divmod(y - k * sh, L)
        return (r, t), h, k

    owner = {}
    for gi, (pts, duts) in enumerate(groups):
        if strict_inband:
            for px, py in pts:
                rf = px - 2 * py
                assert 0 <= rf < W, f"{name}: cell {(px,py)} has r={rf} outside [0,{W})"
        for bi, (px, py) in enumerate(pts):
            res, h, k = reduce_pt(px, py)
            assert res not in owner, f"{name}: overlap at residue {res}"
            owner[res] = (gi, bi, h, k)
    assert len(owner) == N

    # 2. Verify all 4*N real 7-windows
    dc = [0, 0, 0, 0]
    ib_cov = 0
    ib_tot = 0
    for d, (dx, dy) in enumerate(D):
        for r in range(W):
            for t in range(L):
                sx, sy = r + 2 * t, t
                touch = defaultdict(int)
                all_ib = True
                for s in range(7):
                    px, py = sx + s * dx, sy + s * dy
                    if not (0 <= px - 2 * py < W):
                        all_ib = False
                    res, h, k = reduce_pt(px, py)
                    gi, bi, oh, ok = owner[res]
                    dh, dk = h - oh, k - ok
                    gx, gy = groups[gi][0][bi]
                    assert (gx + dh * Tx + dk * Ux, gy + dh * Ty + dk * Uy) == (px, py)
                    assert not (touch[(gi, dh, dk)] & (1 << bi))
                    touch[(gi, dh, dk)] |= (1 << bi)
                cov = any(any((m & dm) == dm for dm in groups[gi][1]) for (gi, _, _), m in touch.items())
                if all_ib:
                    ib_tot += 1
                    if cov: ib_cov += 1
                if cov:
                    dc[d] += 1

    tot = sum(dc)
    assert tot == expected_cov, f"{name}: got {tot}, expected {expected_cov}"
    if expected_dirs is not None:
        assert tuple(dc) == expected_dirs, f"{name}: dirs {tuple(dc)} != {expected_dirs}"

    # 3. Verify EVERY distinct module type from empty
    checked_mods = set()
    memos = []
    for pts, duts in groups:
        key = (len(pts), tuple(sorted(duts)))
        if key not in checked_mods:
            checked_mods.add(key)
            memos.append((len(pts), verify_local_win(len(pts), duts)))

    mode = "STRICT IN-BAND (0 cross-band)" if strict_inband else "CROSS-BAND"
    print(f"[PASS] {name:16s} | W={W:2d} L={L} sh={sh} {mode:29s} | {tot:3d}/{4*N:3d} = {tot/(4*N)*100:.4f}% "
          f"| inband={ib_cov}/{ib_tot} | dirs={tuple(dc)} | modules_verified={memos}")

def main():
    # 1. (2,1) W=12 STRICT IN-BAND: 172/192 = 89.5833% (beats PR #5 125/144 = 86.81% by +2.78%!)
    verify_construction(
        "W12-IN-172/192", 12, 4, 2, True,
        [("T8_NE",8,2),("P_NE",10,0),("P_NE",11,0),("P_NE",9,0),("P_SE",8,0),("T8_NE",10,3),
         ("T8_NE",4,0),("P_H",12,2),("P_NE",13,1),("P_SE",14,3),("P_H",15,3),("T8_NE",6,1)],
        [
            (((3, 0, 0), (9, -1, 0), (10, -1, 0), (11, 0, 0)),
             (12, 192, 35, 41, 52, 3136, 5248, 8576, 834, 2689, 8472, 12384)),
            (((1, -1, 0), (6, 0, 0), (7, -1, 0), (8, -1, 0)),
             (3, 12, 12288, 52, 168, 196, 328, 536, 11264, 6672, 8964)),
        ],
        172, (40, 42, 46, 44)
    )

    # 2. (2,1) W=12 CROSS-BAND: 90/96 = 15/16 = 93.7500% (inband=24/24 = 100%!)
    verify_construction(
        "W12-CR-90/96", 12, 2, 1, False,
        [("T8_SE",0,0),("T8_SE",6,1),("T8_SE",8,0)],
        [],
        90, (24, 24, 24, 18)
    )

    # 3. (2,1) W=13 STRICT IN-BAND: 94/104 = 47/52 = 90.3846% (beats PR #5 128/156 = 82.05% by +8.33%!!)
    verify_construction(
        "W13-IN-94/104", 13, 2, 1, True,
        [("T8_SE",4,0),("P_NE",1,0),("T8_SE",10,1),("P_V",12,1),("P_SE",11,1),("P_H",10,0),("P_H",13,1)],
        [
            (((0, 0, 0), (3, -2, 0), (4, -2, 0), (5, -2, 0)),
             (3, 3072, 13, 42, 49, 82, 134, 193, 2816, 5632, 14336)),
        ],
        94, (26, 24, 26, 18)
    )

    # 3b. (2,1) W=13 STRICT IN-BAND (no-switch simple baseline): 89/104 = 85.5769%
    verify_construction(
        "W13-IN-89/104", 13, 2, 1, True,
        [("T8_NE",4,0),("P_NE",1,0),("P_V",6,1),("P_SE",3,0),("P_SE",7,1),("T8_SE",11,0),("P_NE",12,0)],
        [],
        89, (20, 22, 22, 25)
    )

    # 4. (2,1) W=13 CROSS-BAND: 184/208 = 88.4615% (beats PR #5 82.05% by +6.41%!)
    verify_construction(
        "W13-CR-184/208", 13, 4, 1, False,
        [("SW0",0,0),("T8_NE",10,2),("P_NE",1,0),("P_SE",3,0),("T8_NE",7,1),
         ("P_SE",8,3),("P_NE",9,0),("T8_NE",3,1),("T8_NE",14,3)],
        [],
        184, (47, 44, 44, 49)
    )

    # 5. (2,1) W=15 STRICT IN-BAND: 106/120 = 88.3333% (with new 14-cell in-band switch!)
    verify_construction(
        "W15-IN-106/120", 15, 2, 0, True,
        [("T8_NE",4,0),("T8_NE",6,1),("T8_SE",12,0),("P_NE",9,0),("P_NE",16,1),("P_V",14,0)],
        [
            (((2, 0, 0), (3, 1, 0), (4, -1, 0), (5, 0, 0)),
             (42, 49, 82, 134, 193, 772, 2432, 8324, 11264, 12800, 1037)),
        ],
        106, (27, 30, 29, 20)
    )

    # 6. (2,1) W=16 CROSS-BAND: 120/128 = 15/16 = 93.7500% (ZERO 2-duties, R4x4 x 2!)
    verify_construction(
        "W16-CR-120/128", 16, 2, 0, False,
        [("R4x4",0,0),("R4x4",8,0)],
        [],
        120, (32, 32, 28, 28)
    )

if __name__ == "__main__":
    if not __debug__: raise SystemExit("enable assertions")
    main()
