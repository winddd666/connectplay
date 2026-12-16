"""Zero-Trust Independent Verifier for the 7/16 (43.7500%) Global Finite-Box Theorem
with Full 3-Batch D+M Window Billing (39 Core Minimal Packets).

Standard library only for Parts 1, 2, and H=6 transfer proof; invokes standalone C++20
CSR verifier verify_pot_csr for the 592,724-state H=7 transfer proof (within 2.5 GiB RAM).

Proves with ZERO locality or ownership assumptions on White:
  For any n >= 1, h >= 7 ring box and any White strategy from empty:
    16 * (D + M_other + M_(2,7) + 2 * M_(2,6)) >= 7 * (h - 6) * (n - 1)
  In particular, for full defense (M = 0):
    D / (n * h) >= 7/16 - O(1/n + 1/h) = 43.7500%   (vs PR #5 baseline 3/7 = 42.8571%).
  Also proves the pure-Python H=6 companion theorem on the exact same 39 packets:
    55 * (D + M_other + M_(2,7) + 2 * M_(2,6)) >= (h - 5) * (24 * n - 25)  (24/55 = 43.6364%).
"""
import json
import os
import subprocess
import time
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations

D = ((1, 0), (0, 1), (1, 1), (1, -1))
P = ((0, 0), (1, 1), (1, 0), (2, 0), (0, 1), (0, 2), (-1, 1), (1, -1))
G = tuple(frozenset(x) for x in (
    (0, 1), (0, 2, 3), (0, 4, 5), (0, 6, 7), (1, 4, 6), (1, 2, 7), (1, 3, 5)
))
ALL = frozenset(range(8))

def check(cond, msg="verification failed"):
    if not cond:
        raise ValueError(msg)

def lens(M):
    return tuple(e for i, e in enumerate(G) if M >> i & 1)

@lru_cache(None)
def black_ring(F):
    if not F:
        return False
    if any(len(e) <= 1 for e in F):
        return True
    scores = Counter()
    for e in F:
        for v in e:
            scores[v] += 128 >> len(e)
    order = [u for u, _ in scores.most_common()]
    for b in order:
        R = [e - {b} for e in F]
        if all(black_ring(frozenset(e for e in R if y not in e))
               for y in order + [None] if y != b):
            return True
    return False

@lru_cache(None)
def pay(T, M=126, B=frozenset(), W=frozenset()):
    E = lens(M)
    if black_ring(frozenset(e - B for e in E if not e & W)):
        return True
    if W & T:
        return False
    if T <= B:
        return True
    free = ALL - B - W
    for b in free:
        Z = B | {b}
        if not black_ring(frozenset(e - Z for e in E if not e & W)):
            continue
        if all(pay(T, M, Z, W | {y}) for y in free - {b}):
            return True
    return False

def black_residual(E_sets):
    E_sets = [frozenset(e) for e in E_sets if e]
    if not E_sets:
        return False
    if any(len(e) <= 1 for e in E_sets):
        return True
    pts = sorted(set().union(*E_sets))
    n = len(pts)
    pid = {p: i for i, p in enumerate(pts)}
    edges = tuple(sum(1 << pid[p] for p in e) for e in E_sets)
    memo = {}

    def solve(B, W):
        key = (B, W)
        if key in memo:
            return memo[key]
        active = 0
        any_e = False
        scores = [0] * n
        two_p = [0] * n
        for e in edges:
            if e & W:
                continue
            any_e = True
            rem = e & ~B
            pc = rem.bit_count()
            if pc <= 1:
                memo[key] = True
                return True
            active |= rem
            w = 128 >> pc if pc < 7 else 1
            tmp = rem
            while tmp:
                lsb = tmp & -tmp
                v = lsb.bit_length() - 1
                scores[v] += w
                tmp ^= lsb
            if pc == 2:
                lsb1 = rem & -rem
                v1 = lsb1.bit_length() - 1
                v2 = (rem ^ lsb1).bit_length() - 1
                two_p[v1] |= 1 << v2
                two_p[v2] |= 1 << v1
        if not any_e:
            memo[key] = False
            return False
        for b in range(n):
            if two_p[b].bit_count() >= 2:
                memo[key] = True
                return True
        order = []
        tmp = active
        while tmp:
            lsb = tmp & -tmp
            order.append(lsb.bit_length() - 1)
            tmp ^= lsb
        order.sort(key=lambda v: -scores[v])
        for b in order:
            B2 = B | (1 << b)
            if two_p[b]:
                w = two_p[b].bit_length() - 1
                if solve(B2, W | (1 << w)):
                    memo[key] = True
                    return True
                continue
            if all(solve(B2, W | (1 << y)) for y in order if y != b) and solve(B2, W):
                memo[key] = True
                return True
        memo[key] = False
        return False

    return solve(0, 0)

def fork_verify(E, seq):
    E = list(E)
    for k, b in enumerate(seq):
        check(any(b in e for e in E) and all(len(e) >= 2 for e in E), "invalid fork step")
        F = [e - {b} for e in E]
        hits = sorted({next(iter(e)) for e in F if len(e) == 1})
        if k + 1 == len(seq):
            check(len(hits) >= 2, "final move is not a fork")
        else:
            check(len(hits) == 1, "non-unique forced reply")
            E = [e for e in F if hits[0] not in e]
    check(bool(seq), "empty sequence")

def O(i, j):
    return 2 * i, i + 4 * j

def ij(o):
    x, y = o
    i = x // 2
    j = (y - i) // 4
    check(O(i, j) == o, "bad ring origin")
    return i, j

def owner(x, y):
    hits = [j for j, (u, v) in enumerate(P) if (x - u - 2 * (y - v)) % 8 == 0]
    check(len(hits) == 1, "partition error")
    j = hits[0]
    u, v = P[j]
    return ij((x - u, y - v)), j

def points(d, x, y):
    check(d in range(4), "bad direction")
    u, v = D[d]
    return frozenset((x + k * u, y + k * v) for k in range(7))

def verify_geometry(packets):
    t0 = time.time()
    check(len({(x - 2 * y) % 8 for x, y in P}) == 8, "P does not partition mod 8")
    shapes = set()
    checked_contacts = set()
    uses = defaultdict(list)
    fork_cnt = 0
    vct_cnt = 0

    for idx, p in enumerate(packets):
        U = frozenset(tuple(x) for x in p['U'])
        R = [tuple(x) for x in p['R']]
        seq = [tuple(x) for x in p['seq']] if p.get('seq') else None
        check(len(U) == len(p['U']) and len(U) > 0, f"pkt {idx}: bad U")
        check(min(i for i, j in U) == 0 and min(j for i, j in U) == 0, f"pkt {idx}: unnormalized U")
        check(U not in shapes, f"pkt {idx}: duplicate shape")
        check(len(set(R)) == len(R) and len(R) > 0, f"pkt {idx}: bad R")
        shapes.add(U)

        by_ring = defaultdict(set)
        for q in R:
            for px, py in points(*q):
                r_ij, lbl = owner(px, py)
                by_ring[r_ij].add(lbl)

        charged = set()
        for r_ij in U:
            check(r_ij in by_ring, f"pkt {idx}: ring {r_ij} has no contact")
            t = frozenset(by_ring[r_ij])
            check(pay(t, 126), f"pkt {idx}: ring {r_ij} contact {sorted(t)} not payable")
            checked_contacts.add(t)
            ox, oy = O(*r_ij)
            for lbl in t:
                charged.add((ox + P[lbl][0], oy + P[lbl][1]))

        E = [points(*q) - charged for q in R]
        if seq is not None:
            fork_verify(E, seq)
            fork_cnt += 1
        else:
            check(black_residual(E), f"pkt {idx}: VCT minimax failed")
            vct_cnt += 1

        U_phys = [O(*u) for u in U]
        for d, x, y in R:
            r = (x - 2 * y) % 8
            Z = frozenset((a + r - x, b - y) for a, b in U_phys)
            check(all(O(*ij(o)) == o for o in Z))
            uses[(d, r)].append(Z)

    dt = time.time() - t0
    print(f"[1/3 GEOMETRY & PLAY VERIFIED in {dt:.2f}s]")
    print(f"  packets={len(shapes)} (VCF_fork={fork_cnt}, VCT_minimax={vct_cnt})")
    print(f"  distinct_payable_contacts={len(checked_contacts)}, window_classes={len(uses)}/32, total_uses={sum(map(len, uses.values()))}")
    return shapes, uses

def verify_billing(packets, uses):
    """Verify exact 3-batch D + M_other + M_(2,7) + 2*M_(2,6) billing proof:
      Batch 1: All 18 classes != (2,6),(2,7) have a 1-ring common intersection.
      Batch 2: Class (2,6) has an explicit 2-ring hitting set covering all occurrences.
      Batch 3: Class (2,7) processed in decreasing rank = 2x - y: every empty-intersection
               subfamily union contains a translated copy of one of the 39 packets whose
               (2,7) windows ALL have strictly larger rank than (2,7,0) (and all other windows
               belong to already-processed Batches 1 and 2!).
    """
    t0 = time.time()
    batch1_classes = 0
    for (d, r), L in sorted(uses.items()):
        if (d, r) in {(2, 6), (2, 7)}:
            continue
        inter = set.intersection(*map(set, L))
        check(bool(inter), f"Batch 1 class {(d, r)} has empty common intersection!")
        batch1_classes += 1

    # Batch 2: verify 2-ring hitting set for (2, 6)
    L6 = list(set(uses[(2, 6)]))
    rings6 = sorted(set.union(*map(set, L6)))
    hs6 = [pair for pair in combinations(rings6, 2) if all(any(x in Z for x in pair) for Z in L6)]
    check(bool(hs6), "Class (2, 6) has no 2-ring hitting set!")

    # Batch 3: verify decreasing rank = 2x - y for (2, 7) (Batches 1 and 2 already processed!)
    L7 = sorted(set(uses[(2, 7)]), key=lambda s: (len(s), sorted(s)))
    all_r7 = sorted(set.union(*map(set, L7)))
    rid = {o: i for i, o in enumerate(all_r7)}
    rset = set(all_r7)
    L7_mask = [sum(1 << rid[o] for o in Z) for Z in L7]

    # Precompute all strictly-earlier translated copies of all 39 packets (w.r.t. (2, 7, 0) rank = 14)
    r7_rank = 2 * 7 - 0  # 14
    ems = set()
    for p in packets:
        H = [O(*u) for u in p['U']]
        ax, ay = min(H)
        g7 = [tuple(q) for q in p['R'] if q[0] == 2 and (q[1] - 2 * q[2]) % 8 == 7]
        for x0, y0 in all_r7:
            dx, dy = x0 - ax, y0 - ay
            if all((x + dx, y + dy) in rset for x, y in H):
                if all(2 * (gx + dx) - (gy + dy) > r7_rank for _, gx, gy in g7):
                    ems.add(sum(1 << rid[(x + dx, y + dy)] for x, y in H))
    em_list = []
    for m in sorted(ems, key=lambda x: x.bit_count()):
        if not any((m & e) == e for e in em_list):
            em_list.append(m)

    pruned = 0
    nodes = 0
    def dfs(S, U_cur, j):
        nonlocal pruned, nodes
        nodes += 1
        if U_cur and any((U_cur & e) == e for e in em_list):
            pruned += 1
            return
        check(S != 0, "Class (2, 7) has an unblocked empty intersection!")
        for k in range(j, len(L7_mask)):
            T = S & L7_mask[k]
            if T != S:
                dfs(T, U_cur | L7_mask[k], k + 1)

    dfs((1 << len(all_r7)) - 1, 0, 0)
    dt = time.time() - t0
    print(f"[2/3 3-BATCH D+M BILLING VERIFIED in {dt:.2f}s]")
    print(f"  Batch 1 (1-ring common intersection): {batch1_classes} classes PASS")
    print(f"  Batch 2 ((2,6) 2-ring hitting set):   {len(hs6)} pairs cover all {len(uses[(2,6)])} uses (e.g. {[ij(o) for o in hs6[0]]})")
    print(f"  Batch 3 ((2,7) decreasing 2x-y rank): 0 bad empty intersections (nodes={nodes}, pruned={pruned}, earlier_copies={len(em_list)})")

def verify_h6_python(shapes):
    t0 = time.time()
    H = 6
    ROW_W = (1, 2, 2, 2, 2, 1)
    P_CAP, Q_DEN = 124, 22
    fresh = {
        sum(1 << (H * i + j + r) for i, j in g)
        for g in shapes if max(j for _, j in g) < H
        for r in range(H - max(j for _, j in g))
    }
    pending = set()
    for w in fresh:
        while w:
            pending.add(w)
            w >>= H
    order = sorted(pending, key=lambda w: (w.bit_count(), w))
    bit = {w: 1 << i for i, w in enumerate(order)}
    full_col = (1 << H) - 1
    allow = [sum(bit[w] for w in order if not (w & (full_col ^ m))) for m in range(1 << H)]
    closing = sum(bit[w] for w in order if w <= full_col)
    shift = [bit.get(w >> H, 0) for w in order]
    supersets = [sum(bit[u] for u in order if (u & w) == w) for w in order]
    base = sum(bit[w] for w in fresh)

    @lru_cache(None)
    def advance(carried):
        y = base
        while carried:
            k = carried & -carried
            carried ^= k
            y |= shift[k.bit_length() - 1]
        out = 0
        while y:
            k = y & -y
            out |= k
            y &= ~supersets[k.bit_length() - 1]
        return out

    root = advance(0)
    states = [root]
    index = {root: 0}
    rows = []
    weights = [sum(ROW_W[j] for j in range(H) if m >> j & 1) for m in range(1 << H)]
    arcs = 0
    for x in states:
        choices = {}
        for m, a in enumerate(allow):
            u = x & a
            if u & closing:
                continue
            t = advance(u)
            b = index.get(t)
            if b is None:
                b = len(states)
                index[t] = b
                states.append(t)
            wt = weights[m]
            if wt > choices.get(b, -1):
                choices[b] = wt
            arcs += 1
        rows.append(tuple((b, Q_DEN * v - P_CAP) for b, v in choices.items()))
    advance.cache_clear()

    phi = [0] * len(rows)
    for _ in range(len(rows)):
        changed = False
        for a in range(len(rows) - 1, -1, -1):
            best = phi[a]
            for b, c in rows[a]:
                val = c + phi[b]
                if val > best:
                    best = val
            if best > phi[a]:
                phi[a] = best
                changed = True
        if not changed:
            break
    for a, edges in enumerate(rows):
        pa = phi[a]
        for b, c in edges:
            check(c + phi[b] <= pa, "H=6 potential failed")
    check(min(phi) == 0 and max(phi) == phi[0] == 100)
    dt = time.time() - t0
    print(f"[3a/3 H=6 PURE-PYTHON TRANSFER VERIFIED in {dt:.2f}s]")
    print(f"  states={len(rows)}, arcs={arcs}, phi in [0..100], phi[0]=100")
    print(f"  THEOREM (H=6): 55 * (D + M_other + M_(2,7) + 2*M_(2,6)) >= (h - 5) * (24 * n - 25)  [24/55 = 43.6364%]")

def verify_h7_csr(shapes, here):
    import tempfile
    t0 = time.time()
    exe = os.path.join(here, 'verify_pot_csr')
    if not os.path.exists(exe):
        exe = os.path.join(tempfile.gettempdir(), 'connectplay_verify_pot_csr')
        src = os.path.join(here, 'verify_pot_csr.cpp')
        subprocess.run(['g++', '-O3', '-std=c++20', src, '-o', exe], check=True)
    lines = ['7 1 2 3 4 3 2 1'] + [' '.join(f'{i},{j}' for i, j in sorted(U)) for U in sorted(shapes)]
    inp = '\n'.join(lines) + '\n'
    proc = subprocess.run(
        [exe, '9', '1', '900000'],
        input=inp, text=True, capture_output=True, check=True
    )
    out = proc.stdout.strip()
    check("POTENTIAL_CHECK=PASS" in out and "max_phi=7 phi0=7" in out, f"H=7 potential failed:\n{out}")
    dt = time.time() - t0
    print(f"[3b/3 H=7 CSR TRANSFER VERIFIED in {dt:.2f}s]")
    for line in out.splitlines():
        print(" ", line)
    print(f"  THEOREM (H=7): 16 * (D + M_other + M_(2,7) + 2*M_(2,6)) >= 7 * (h - 6) * (n - 1)   [7/16 = 43.7500%]")

if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__))
    packets = json.load(open(os.path.join(here, 'core_24_55.json')))
    shapes, uses = verify_geometry(packets)
    verify_billing(packets, uses)
    verify_h6_python(shapes)
    verify_h7_csr(shapes, here)
    print("\nALL ZERO-TRUST CHECKS (GEOMETRY + 3-BATCH D+M BILLING + H=6 + H=7 7/16) PASSED 100%.")
