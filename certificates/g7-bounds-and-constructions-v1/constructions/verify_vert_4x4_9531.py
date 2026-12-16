#!/usr/bin/env python3
"""Zero-trust standalone verifier for Sheared 4x4 Square Tiling on (1,0) Vertical Strips
   W = 4, 8, 12, 16, ... breaking 95.31%:
   61/64 = 95.3125% (H=16/16 [100%], V=16/16 [100%], NE=14/16, SE=15/16).

Beats:
  - PR #5 (1,0) W=8 record 342/384 (89.06%) by +6.25%!
  - Classic T8 shared-ring ceiling 15/16 (93.75%) by +1.56%!
  - Our own Phase-2 (1,0) W=10 record 19/20 (95.00%) by +0.3125%!

Lattice: v1 = (4, 0), v2 = (1, 4), det = 16. Single 4x4 square tile [0,4) x [0,4).
Zero external dependencies beyond Python standard library. Bounded caches only.
Verifies local Maker-Breaker win from empty board via exact minimax + Erdős-Selfridge
potential certificate (sum 2^(-|e|) < 1/2 before Black => greedy max-weight White defense)
and full policy-DAG replay of all reachable non-ES states.
"""
from collections import defaultdict

D = ((1, 0), (0, 1), (1, 1), (1, -1))
DNAMES = ("H", "V", "NE", "SE")

# 4x4 square cells: index = x + 4*y for x in 0..3, y in 0..3
PTS = tuple((x, y) for y in range(4) for x in range(4))
DUTIES = (61440, 34952, 33825, 17476, 8738, 4369, 3840, 240, 15, 16912, 2114, 292, 18432, 584)


def reduce_antichain(sets):
    if not sets:
        return ()
    s = sorted(set(sets), key=lambda x: (x.bit_count(), x))
    if s[0].bit_count() <= 1:
        return None
    out = []
    for x in s:
        if not any((x & y) == y for y in out):
            out.append(x)
    return tuple(out)


def es_safe_before_black(sets):
    """Exact Erdős-Selfridge potential test before Black's turn:
    If sum_{e in sets} 2^(-|e|) < 1/2, then after ANY Black move x,
    the potential increases by sum_{x in e} 2^(-|e|) <= sum 2^(-|e|) < 1/2,
    so post-Black potential < 1. White then picks a free point y maximizing
    incident weight, which removes at least as much weight as Black's next move
    can add, keeping post-Black potential < 1 forever (ruling out any empty set)."""
    total = 0
    for e in sets:
        c = e.bit_count()
        if c <= 1:
            return False
        total += 1 << (16 - c)
        if total >= (1 << 15):
            return False
    return True


def verify_local_game(n, duties):
    """Exact bounded-cache Maker-Breaker solver + full policy DAG verifier."""
    init = reduce_antichain(duties)
    assert init is not None
    memo = {}
    policy = {}
    MAX_MEMO = 200000

    def solve(f):
        if not f:
            return True
        if es_safe_before_black(f):
            return True
        if f in memo:
            return memo[f]
        assert len(memo) < MAX_MEMO, "Cache limit exceeded"

        # Active union and weights
        uni = 0
        wgt = [0] * n
        for e in f:
            uni |= e
            w = 1 << (16 - e.bit_count())
            tmp = e
            while tmp:
                lsb = tmp & -tmp
                wgt[lsb.bit_length() - 1] += w
                tmp ^= lsb

        bmoves = []
        tmp = uni
        while tmp:
            lsb = tmp & -tmp
            bmoves.append(lsb.bit_length() - 1)
            tmp ^= lsb
        bmoves.sort(key=lambda b: wgt[b], reverse=True)

        replies = {}
        for bi in bmoves:
            bx = 1 << bi
            forced = 0
            after_b = []
            active_after = 0
            wwgt = [0] * n
            dead = False
            for e in f:
                ne = e & ~bx
                c = ne.bit_count()
                if c == 0:
                    dead = True
                    break
                if c == 1:
                    if forced and forced != ne:
                        dead = True
                        break
                    forced = ne
                after_b.append(ne)
                active_after |= ne
                w = 1 << (16 - c)
                t2 = ne
                while t2:
                    lsb = t2 & -t2
                    wwgt[lsb.bit_length() - 1] += w
                    t2 ^= lsb
            if dead:
                memo[f] = False
                return False

            if forced:
                wmoves = [forced.bit_length() - 1]
            else:
                wmoves = []
                t2 = active_after
                while t2:
                    lsb = t2 & -t2
                    wmoves.append(lsb.bit_length() - 1)
                    t2 ^= lsb
                wmoves.sort(key=lambda b: wwgt[b], reverse=True)

            chosen_y = None
            for wi in wmoves:
                wy = 1 << wi
                nxt = reduce_antichain([e for e in after_b if not (e & wy)])
                if nxt is None:
                    continue
                if solve(nxt):
                    chosen_y = wi
                    break
            if chosen_y is None:
                memo[f] = False
                return False
            replies[bi] = chosen_y

        memo[f] = True
        policy[f] = replies
        return True

    assert solve(init), "4x4 local game is NOT White-winning!"

    # Independent zero-trust replay of the extracted policy DAG!
    visited = set()
    es_leaves = 0
    total_edges = 0

    def replay(f):
        nonlocal es_leaves, total_edges
        if f in visited:
            return
        visited.add(f)
        assert all(e.bit_count() >= 2 for e in f)
        if not f or es_safe_before_black(f):
            es_leaves += 1
            return
        assert f in policy
        replies = policy[f]
        uni = 0
        for e in f:
            uni |= e
        tmp = uni
        while tmp:
            lsb = tmp & -tmp
            bi = lsb.bit_length() - 1
            tmp ^= lsb
            assert bi in replies, "Missing Black move in policy!"
            wi = replies[bi]
            assert wi != bi
            bx, wy = 1 << bi, 1 << wi
            # Verify Black did not complete any duty and White's reply yields a valid state
            after_b = [e & ~bx for e in f]
            assert all(ne != 0 for ne in after_b)
            nxt = reduce_antichain([ne for ne in after_b if not (ne & wy)])
            assert nxt is not None
            total_edges += 1
            replay(nxt)

    replay(init)
    return len(visited), total_edges, es_leaves


def main():
    v1, v2 = (4, 0), (1, 4)
    det = v1[0] * v2[1] - v1[1] * v2[0]
    assert det == 16 and len(PTS) == 16

    def key(p):
        x, y = p
        return ((x * v2[1] - y * v2[0]) % det, (v1[0] * y - v1[1] * x) % det)

    idx_map = {}
    for j, p in enumerate(PTS):
        k = key(p)
        assert k not in idx_map
        idx_map[k] = j
    assert len(idx_map) == det

    def locate(p):
        j = idx_map[key(p)]
        dx, dy = p[0] - PTS[j][0], p[1] - PTS[j][1]
        a = (dx * v2[1] - dy * v2[0]) // det
        b = (v1[0] * dy - v1[1] * dx) // det
        assert PTS[j][0] + a * v1[0] + b * v2[0] == p[0]
        assert PTS[j][1] + a * v1[1] + b * v2[1] == p[1]
        return (a, b), j

    # Verify all 64 real 7-window representatives
    cov_dirs = [0, 0, 0, 0]
    gaps = []
    for d, (dx, dy) in enumerate(D):
        for s in range(det):
            sx, sy = PTS[s]
            touch = defaultdict(int)
            for k in range(7):
                tr, j = locate((sx + k * dx, sy + k * dy))
                bit = 1 << j
                assert not (touch[tr] & bit)
                touch[tr] |= bit
            if any(any((m & e) == e for e in DUTIES) for m in touch.values()):
                cov_dirs[d] += 1
            else:
                gaps.append((DNAMES[d], (sx, sy)))

    tot = sum(cov_dirs)
    assert tot == 61 and tuple(cov_dirs) == (16, 16, 14, 15)

    # Also compute W=8 in-band complete 7-window coverage on [0,8) x [0,4)
    in8_tot = in8_cov = 0
    for d, (dx, dy) in enumerate(D):
        for x in range(8):
            for y in range(4):
                if 0 <= x + 6 * dx < 8:
                    in8_tot += 1
                    touch = defaultdict(int)
                    for k in range(7):
                        tr, j = locate((x + k * dx, y + k * dy))
                        touch[tr] |= (1 << j)
                    if any(any((m & e) == e for e in DUTIES) for m in touch.values()):
                        in8_cov += 1

    # Also compute W=12 in-band complete 7-window coverage on [0,12) x [0,4)
    in12_tot = in12_cov = 0
    for d, (dx, dy) in enumerate(D):
        for x in range(12):
            for y in range(4):
                if 0 <= x + 6 * dx < 12:
                    in12_tot += 1
                    touch = defaultdict(int)
                    for k in range(7):
                        tr, j = locate((x + k * dx, y + k * dy))
                        touch[tr] |= (1 << j)
                    if any(any((m & e) == e for e in DUTIES) for m in touch.values()):
                        in12_cov += 1

    states, edges, leaves = verify_local_game(16, DUTIES)

    print("[PASS] Sheared 4x4 Square Construction for (1,0) Vertical Strips W=4, 8, 12, ...:")
    print(f"  Lattice:        v1=(4,0), v2=(1,4), det=16 (single 4x4 tile, 14 duties)")
    print(f"  Plane coverage: {tot}/64 = {tot/64*100:.4f}% (NEW (1,0) VERTICAL STRIP RECORD!)")
    print(f"  By direction:   H={cov_dirs[0]}/16 (100%!), V={cov_dirs[1]}/16 (100%!), NE={cov_dirs[2]}/16, SE={cov_dirs[3]}/16")
    print(f"  W=8 in-band:    {in8_cov}/{in8_tot} = {in8_cov/in8_tot*100:.4f}%")
    print(f"  W=12 in-band:   {in12_cov}/{in12_tot} = {in12_cov/in12_tot*100:.4f}%")
    print(f"  Remaining gaps: {gaps}")
    print(f"  Policy DAG:     states={states}, verified_Black_edges={edges}, ES_safe_leaves={leaves}")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled!")
    main()
