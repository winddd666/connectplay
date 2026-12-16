#!/usr/bin/env python3
r"""
Zero-trust pure-Python verifier for the SQ16 zero-assumption global defect lower bound (>= 5/11 = 45.4545%).
Independently verifies:
  1. All 11 single-block zero-tempo charging policies P_T and shared pass-penalty policy W_blk
     on SQ16's 14 duties (acyclic, complete over ALL legal White replies including outside/pass).
  2. Geometric stitching of:
       - F1..F4 (four 1-move 3-tile forbidden patterns on lattice L(a,b)=(4a+b,4b))
       - F5 (collinear split-seven 2-move double-6 fork on 5 disjoint tiles: 5B - Q2 - P - Q1 - 5B)
  3. Unimodular shear (u, v) = (a + b, b) (det = 1) mapping F1..F5 to exact 1..3-column constraints,
     and H=6 open-strip transfer automaton (1460 states) dual potential inequality:
       11 * w + pot[u] - pot[v] >= 30  ==>  global defect lower density >= 30 / (11 * 6) = 5/11 = 45.4545%.
"""
import json
import os

CERT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sq16_5_11_cert.json")

SQ16_FULL_14 = {
    61440, 34952, 33825, 17476, 8738, 4369, 3840, 240, 15,
    16912, 2114, 292, 18432, 584
}


def tile_of(x: int, y: int):
    b = y // 4
    y0 = y - 4 * b
    a = (x - b) // 4
    x0 = (x - b) - 4 * a
    return (a, b), 4 * y0 + x0


def is_win(x: int, duties) -> bool:
    for d in duties:
        if (x & d) == d:
            return True
    return False


def main():
    with open(CERT_PATH, "r") as f:
        cert = json.load(f)

    duties = cert["duties_sq16"]
    assert set(duties) == SQ16_FULL_14 and len(duties) == 14
    w_pol = {int(k): int(v) for k, v in cert["w_policy"].items()}
    p_pols = {int(t): {int(k): int(v) for k, v in pol.items()} for t, pol in cert["p_policies"].items()}

    # Part 1: Verify W_blk and all 11 P_T policies (iterative DFS, acyclic, complete)
    w_verified = set()

    def verify_w(start_x: int, start_o: int):
        stack = [(start_x, start_o, 0)]
        in_stack = set()
        while stack:
            x, o, stage = stack.pop()
            key = (x << 16) | o
            if stage == 1:
                in_stack.remove(key)
                w_verified.add(key)
                continue
            if is_win(x, duties) or key in w_verified:
                continue
            assert key not in in_stack, f"Cycle in W_blk at ({x},{o})"
            assert key in w_pol, f"Missing W_blk at ({x},{o})"
            m = w_pol[key]
            assert 0 <= m < 16 and ((x | o) & (1 << m)) == 0
            nx = x | (1 << m)
            if is_win(nx, duties):
                w_verified.add(key)
                continue
            in_stack.add(key)
            stack.append((x, o, 1))
            stack.append((nx, o, 0))  # White pass / outside move
            empty = (~(nx | o)) & 0xFFFF
            for wb in range(16):
                if empty & (1 << wb):
                    stack.append((nx, o | (1 << wb), 0))

    for T, p_pol in sorted(p_pols.items()):
        p_verified = set()
        stack = [(0, 0, 0)]
        in_stack = set()
        while stack:
            x, o, stage = stack.pop()
            key = (x << 16) | o
            if stage == 1:
                in_stack.remove(key)
                p_verified.add(key)
                continue
            if is_win(x, duties) or (x & T) == T or key in p_verified:
                continue
            if o & T:
                verify_w(x, o)
                p_verified.add(key)
                continue
            assert key not in in_stack, f"Cycle in P_{T} at ({x},{o})"
            assert key in p_pol, f"Missing P_{T} at ({x},{o})"
            m = p_pol[key]
            assert 0 <= m < 16 and ((x | o) & (1 << m)) == 0
            nx = x | (1 << m)
            verify_w(nx, o)  # Pass-penalty: White cannot leave block!
            if is_win(nx, duties):
                p_verified.add(key)
                continue
            empty = (~(nx | o)) & 0xFFFF
            assert empty != 0
            in_stack.add(key)
            stack.append((x, o, 1))
            for wb in range(16):
                if empty & (1 << wb):
                    stack.append((nx, o | (1 << wb), 0))

    print(f"[PASS 1/4] All 11 P_T charging policies + {len(w_verified)} W_blk states verified acyclic & complete!")

    # Part 2: Verify F1..F4 (1-move 3-tile) AND F5 (2-move 5-tile collinear double-6 fork)
    def shear(tiles):
        sv = [(a + b, b) for (a, b) in tiles]
        minu = min(u for u, v in sv)
        minv = min(v for u, v in sv)
        return sorted((u - minu, v - minv) for u, v in sv)

    f14_defs = [
        ("F1", (1, 2), (1, 1), 6, [(0, 0), (1, 1), (2, 1)]),
        ("F2", (2, 3), (1, 1), 0, [(0, 0), (1, 0), (2, 1)]),
        ("F3", (2, 1), (1, -1), 5, [(0, 0), (0, 1), (0, 2)]),
        ("F4", (2, 1), (1, -1), 6, [(0, 0), (0, 1), (1, 0)]),
    ]
    for name, (x0, y0), (dx, dy), win_idx, expected_sheared in f14_defs:
        charged = {}
        win_t = None
        for k in range(7):
            t, bit = tile_of(x0 + k * dx, y0 + k * dy)
            if k == win_idx:
                win_t = t
            else:
                charged[t] = charged.get(t, 0) | (1 << bit)
        assert win_t not in charged
        for m in charged.values():
            assert m in p_pols
        assert shear(charged.keys()) == expected_sheared
    print("[PASS 2/4] F1..F4 1-move 3-tile geometric stitching + unimodular shear verified!")

    # F5: Collinear SE line: (-4,9)..(8,-3) = 13 cells: 5B - Q2(1,4) - P(2,3) - Q1(3,2) - 5B
    W2 = [(-4 + k, 9 - k) for k in range(7)]  # ends at Q2=(1,4), P=(2,3)
    W1 = [(2 + k, 3 - k) for k in range(7)]   # starts at P=(2,3), Q1=(3,2)
    P, Q1, Q2 = (2, 3), (3, 2), (1, 4)
    assert P in W1 and Q1 in W1 and Q2 not in W1
    assert P in W2 and Q2 in W2 and Q1 not in W2
    assert len({P, Q1, Q2}) == 3
    charged_f5 = {}
    for cell in W1 + W2:
        if cell in (P, Q1, Q2):
            continue
        t, bit = tile_of(*cell)
        charged_f5[t] = charged_f5.get(t, 0) | (1 << bit)
    for ext_cell in (P, Q1, Q2):
        et, _ = tile_of(*ext_cell)
        assert et not in charged_f5, f"External cell {ext_cell} in tile {et} collides with charged tiles!"
    assert len(charged_f5) == 5
    for t, m in charged_f5.items():
        assert m in p_pols, f"F5 mask {m} for tile {t} not verified!"
    f5_sheared = shear(charged_f5.keys())
    assert f5_sheared == [(0, 0), (0, 2), (0, 3), (1, 0), (1, 1)], f"Unexpected F5 sheared: {f5_sheared}"
    print(f"[PASS 3/4] F5 2-move 5-tile collinear double-6 fork verified! sheared={f5_sheared}")

    # Part 4: Verify sheared H=6 open strip dual potential: 11*w + pot[u] - pot[v] >= 30
    H = 6
    pot = {int(k): int(v) for k, v in cert["sheared_h6_pot"].items()}

    def ok_1col(c0):
        for v in range(H - 2):
            if ((c0 >> v) & 1) and ((c0 >> (v + 1)) & 1) and ((c0 >> (v + 2)) & 1):  # F3
                return False
        return True

    def ok_2col(c0, c1):
        for v in range(H - 1):
            if ((c0 >> v) & 1) and ((c0 >> (v + 1)) & 1) and ((c1 >> v) & 1):  # F4
                return False
        for v in range(H - 3):
            if (((c0 >> v) & 1) and ((c0 >> (v + 2)) & 1) and ((c0 >> (v + 3)) & 1)
                    and ((c1 >> v) & 1) and ((c1 >> (v + 1)) & 1)):  # F5
                return False
        return True

    def ok_3col(c0, c1, c2):
        for v in range(H - 1):
            if ((c0 >> v) & 1) and ((c1 >> (v + 1)) & 1) and ((c2 >> (v + 1)) & 1):  # F1
                return False
            if ((c0 >> v) & 1) and ((c1 >> v) & 1) and ((c2 >> (v + 1)) & 1):  # F2
                return False
        return True

    vc = [c for c in range(1 << H) if ok_1col(c)]
    valid_states = []
    for c0 in vc:
        for c1 in vc:
            if ok_2col(c0, c1):
                key = c0 * 64 + c1
                assert key in pot, f"Missing pot for ({c0},{c1})"
                valid_states.append((c0, c1))
    assert len(valid_states) == len(pot) == 1460

    edges = 0
    for c0, c1 in valid_states:
        u = c0 * 64 + c1
        for c2 in vc:
            if ok_2col(c1, c2) and ok_3col(c0, c1, c2):
                v = c1 * 64 + c2
                w = H - c2.bit_count()
                lhs = 11 * w + pot[u] - pot[v]
                assert lhs >= 30, f"Dual check FAILED on ({c0},{c1})->({c1},{c2}): lhs={lhs} < 30"
                edges += 1

    print(f"[PASS 4/4] Sheared H=6 open strip dual potential verified: {len(valid_states)} states, {edges} edges,")
    print("           ALL edges satisfy 11*w + pot[u] - pot[v] >= 30  ==>  EXACT GLOBAL DEFECT LOWER BOUND >= 5/11 = 45.4545%!")
    print("\nALL SQ16 5/11 ZERO-TRUST CHECKS PASSED 100%!")


if __name__ == "__main__":
    main()
