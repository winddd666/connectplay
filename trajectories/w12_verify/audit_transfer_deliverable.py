"""Zero-Trust Independent Audit of @transfer-1d deliverables in /tmp/w12_transfer/.

Imports ZERO code from /tmp/w12_transfer/.
Uses only /tmp/w12_verify/ + connectplay.response_transfer + z3.
"""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from collections import Counter, defaultdict

import z3

sys.path.insert(0, "/tmp/w12_verify")
sys.path.insert(0, "/home/xzq/projects/connectplay/src")

import connectplay.response_transfer as rt
from verify_black import mask_to_vertices, verify_dag
from verify_white import check_local_raw

# Rules-v1 canonical directions oriented toward increasing r = x - 2y
DIRS = (
    ("H", (1, 0)),
    ("D+", (-1, -1)),
    ("V", (0, -1)),
    ("D-", (1, -1)),
)

W12_TRUE = {
    "H": [(0, 1, 2, 3), (1, 2, 3, 4, 5, 6, 7), (2, 3, 4, 5, 6, 7, 8),
          (3, 4, 5, 6, 7, 8, 9), (4, 5, 6, 7, 8, 9, 10), (8, 9, 10, 11)],
    "D+": [(0, 1, 2, 3), (1, 2, 3, 4, 5, 6, 7), (2, 3, 4, 5, 6, 7, 8),
           (3, 4, 5, 6, 7, 8, 9), (4, 5, 6, 7, 8, 9, 10), (8, 9, 10, 11)],
    "V": [(0, 2, 4, 6), (1, 3, 5, 7), (4, 6, 8, 10), (5, 7, 9, 11)],
    "D-": [(0, 3, 6, 9), (1, 4, 7, 10), (2, 5, 8, 11)],
}

PROOF_FILES = [
    "/tmp/w12_transfer/L2_s0_nosoft.json",
    "/tmp/w12_transfer/res_full_L2_s5_nosoft.json",
    "/tmp/w12_transfer/b2_full_L2_s0_m3s2.json",
    "/tmp/w12_transfer/b2_full_L2_s5_m3s2_ms10.json",
    "/tmp/w12_transfer/b2_w12_P1_L2_s0_m3s2.json",
    "/tmp/w12_transfer/b2_w12_P2_L2_s0_m3s2.json",
    "/tmp/w12_transfer/res_w12_P1_L4_s0.json",
    "/tmp/w12_transfer/b2_w12_P2_L4_s0_m3s2.json",
    "/tmp/w12_transfer/s1d_P1_L2_s0_exact.json",
    "/tmp/w12_transfer/s1d_P1_L2_s5_m3s2.json",
    "/tmp/w12_transfer/s1d_P2_L2_s11_m3s2.json",
    "/tmp/w12_transfer/s1d_P1_L3_s0_m3s2.json",
    "/tmp/w12_transfer/s1d_P2_L3_s0_m3s2.json",
    "/tmp/w12_transfer/s1d_P1_L4_s0_m3s2.json",
    "/tmp/w12_transfer/s1d_P2_L4_s0_m3s2.json",
    "/tmp/w12_transfer/s1d_P1_L5_s0_m3s2.json",
    "/tmp/w12_transfer/s1d_P2_L5_s0_m3s2.json",
    "/tmp/w12_transfer/s1d_P1_L6_s0_m3s2.json",
    "/tmp/w12_transfer/s1d_P1_L8_s0_m3s2.json",
    "/tmp/w12_transfer/s1d_P2_L8_s0_m3s2.json",
    "/tmp/w12_transfer/s1d_P1_L10_s0_m3s2.json",
    "/tmp/w12_transfer/s1d_P2_L10_s0_m3s2.json",
]


def xy_to_block_tr(x: int, y: int, L: int) -> tuple[tuple[int, int], tuple[int, int]]:
    """Exact Lambda = Z(12,0) + Z(2L,L) covariant block coordinates."""
    m, r = divmod(x - 2 * y, 12)
    k, t = divmod(y + r // 2, L)
    return (m, k), (t, r)


def block_tr_to_xy(m: int, k: int, t: int, r: int, L: int) -> tuple[int, int]:
    y = k * L + t - r // 2
    x = 12 * m + r + 2 * y
    return (x, y)


def half_turn_block_mask(mask: int, L: int) -> int:
    """Exact Z^2 half-turn (x, y) -> (2L-1-x, L-6-y), i.e., (t, r) -> (L-1-t, 11-r)."""
    out = 0
    for v in mask_to_vertices(mask):
        t, r = divmod(v, 12)
        out |= 1 << (12 * (L - 1 - t) + (11 - r))
    return out


def parse_dag_rows(dag_lines: list) -> list[list[int]]:
    rows = []
    for line in dag_lines:
        if isinstance(line, str):
            toks = line.split()
            if toks and toks[0] == "DAG":
                toks = toks[1:]
            rows.append([int(x) for x in toks])
        else:
            rows.append([int(x) for x in line])
    return rows


def verify_whs_dag_strict(H: list[int], S: list[int], dag_lines: list, N: int):
    """Zero-trust bottom-up (B, F) verifier for W(H, S) with strict private-leaf enforcement:
    - Every real vertex in H and S must be in [0, N).
    - Private leaves are N + 0, N + 1, ..., N + len(S) - 1.
    - Every INTERNAL node move MUST be a real block vertex 0 <= v < N (Black NEVER plays a private leaf internally!).
    - Every LEAF node on a soft edge j = len(H) + i must play p_i = N + i (meaning B = S[i], F = {p_i}:
      Black already filled S[i] and White failed to cancel it!).
    """
    real_mask = (1 << N) - 1
    for h in H:
        if h <= 0 or (h & ~real_mask):
            raise ValueError(f"hard target {h:#x} outside [0, {N})")
    for s in S:
        if s <= 0 or (s & ~real_mask):
            raise ValueError(f"soft target {s:#x} outside [0, {N})")
    edges = list(H) + [s | (1 << (N + i)) for i, s in enumerate(S)]
    rows = parse_dag_rows(dag_lines)
    n_hard = len(H)
    for ridx, row in enumerate(rows):
        if len(row) < 2:
            raise ValueError(f"row {ridx} too short: {row}")
        v = row[0]
        if row[1] >= 0:
            # Internal node: Black MUST play a real block cell!
            if not (0 <= v < N):
                raise ValueError(f"ILLEGAL INTERNAL PRIVATE-LEAF MOVE: row {ridx} move {v} >= N={N}")
        else:
            j = -1 - row[1]
            if j < n_hard:
                if not (0 <= v < N):
                    raise ValueError(f"hard leaf move {v} >= N={N}")
            else:
                expected_leaf = N + (j - n_hard)
                if v != expected_leaf:
                    raise ValueError(f"soft leaf move {v} != private leaf {expected_leaf}")
    plan = verify_dag(edges, rows)
    return plan


def enumerate_physical_orbits(L: int, period: int = 1, w12_base: bool = False):
    """Independently enumerate ALL 48*L*period physical 7-in-a-row orbits mod Z(12,0) + Z(2*period*L, period*L)."""
    orbits = []
    # Verify det(Lambda) = 12 * period * L and exact bijection on fundamental domain
    seen_starts = set()
    for dname, (dx, dy) in DIRS:
        pats = [frozenset(p) for p in W12_TRUE[dname]] if w12_base else []
        for k0 in range(period):
            for t0 in range(L):
                for r0 in range(12):
                    x0, y0 = block_tr_to_xy(0, k0, t0, r0, L)
                    assert xy_to_block_tr(x0, y0, L) == ((0, k0), (t0, r0))
                    seen_starts.add((x0, y0))
                    pts = [(x0 + i * dx, y0 + i * dy) for i in range(7)]
                    by_strip = defaultdict(list)
                    by_block = defaultdict(list)
                    for px, py in pts:
                        bk, tr = xy_to_block_tr(px, py, L)
                        by_strip[bk[0]].append((bk, tr))
                        by_block[bk].append(tr)

                    internal_cover = None
                    if w12_base:
                        for m_s, items in by_strip.items():
                            r_map = {tr[1]: (bk, tr) for bk, tr in items}
                            rs = frozenset(r_map.keys())
                            for pat in pats:
                                if pat <= rs:
                                    bks = {r_map[pr][0] for pr in pat}
                                    if len(bks) == 1:
                                        bk = next(iter(bks))
                                        bt = bk[1] % period
                                        mask = sum(1 << (12 * r_map[pr][1][0] + pr) for pr in pat)
                                        if internal_cover is None or mask.bit_count() > internal_cover[1].bit_count():
                                            internal_cover = (bt, mask)

                    pieces = []
                    for bk, trs in sorted(by_block.items()):
                        bt = bk[1] % period
                        mask = sum(1 << (12 * lt + lr) for lt, lr in trs)
                        pieces.append((bk, bt, mask, len(trs)))
                    orbits.append({
                        "id": len(orbits),
                        "pieces": pieces,
                        "internal_cover": internal_cover,
                    })
    assert len(seen_starts) == 12 * L * period
    assert len(orbits) == 48 * L * period
    return orbits


def test_cpp_private_leaf_equivalence():
    print("[1/4] Independent fuzz audit of /tmp/w12_transfer/slanted_zone_wh vs raw set-minimax...")
    rng = random.Random(2026121399)
    cases = [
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
    ]
    for _ in range(300):
        nv = rng.randint(5, 7)
        nh = rng.randint(0, 5)
        ns = rng.randint(0, 4)
        if nh + ns == 0:
            nh = 1
        H = []
        for _ in range(nh):
            k = rng.randint(2, min(4, nv))
            H.append(sum(1 << v for v in rng.sample(range(nv), k)))
        S = []
        for _ in range(ns):
            k = rng.randint(1, min(3, nv))
            S.append(sum(1 << v for v in rng.sample(range(nv), k)))
        cases.append((H, S))

    N_TEST = 16
    inp_lines = []
    expected = []
    for idx, (H, S) in enumerate(cases):
        r_raw = check_local_raw(H, S)
        r_rt = rt.safe(H, S)
        assert r_raw == r_rt
        expected.append(r_raw)
        enc = list(H) + [s | (1 << (N_TEST + i)) for i, s in enumerate(S)]
        toks = [f"c{idx}", "0", "0", "1", str(len(enc))]
        for e in enc:
            vs = mask_to_vertices(e)
            toks.append(str(len(vs)))
            toks.extend(map(str, vs))
        inp_lines.append(" ".join(toks))

    proc = subprocess.run(
        ["/tmp/w12_transfer/slanted_zone_wh"],
        input="\n".join(inp_lines) + "\n",
        text=True,
        capture_output=True,
        check=True,
    )
    out = proc.stdout.splitlines()
    # Parse verdicts and DAGs
    idx = 0
    li = 0
    verified_black = 0
    while li < len(out):
        parts = out[li].split()
        assert parts[0] == f"c{idx}", f"parse desync at {parts}"
        verdict = parts[1]
        li += 1
        dag = []
        while li < len(out) and out[li].startswith("DAG "):
            dag.append(out[li])
            li += 1
        exp_white = expected[idx]
        assert (verdict == "WHITE") == exp_white, f"MISMATCH case {idx}: H={cases[idx][0]} S={cases[idx][1]} raw={exp_white} cpp={verdict}"
        if verdict == "BLACK":
            verify_whs_dag_strict(cases[idx][0], cases[idx][1], dag, N_TEST)
            verified_black += 1
        idx += 1
    assert idx == len(cases)
    print(f"  OK: {len(cases)}/{len(cases)} exact matches vs raw zero-pruning minimax ({verified_black} BLACK DAGs strict-verified)!")


def test_lt4_invariant():
    print("[2/4] Independently verifying exact lt4 = 28 crossing invariant for L in {2,3,4,5,6,8,10,12}...")
    for L in (2, 3, 4, 5, 6, 8, 10, 12):
        orbits = enumerate_physical_orbits(L, period=1, w12_base=False)
        lt4 = sum(1 for o in orbits if max(p[3] for p in o["pieces"]) < 4)
        assert lt4 == 28, f"L={L}: lt4={lt4} != 28"
    print("  OK: lt4 == 28 (ge4 = 48L - 28) independently confirmed across all L in {2,3,4,5,6,8,10,12}!")


def audit_single_proof(path: str) -> tuple[int, dict]:
    d = json.load(open(path))
    assert d["status"] == "UNSAT", f"{path}: status={d['status']}"
    L = int(d["L"])
    N = int(d["N"])
    assert N == 12 * L
    period = int(d.get("period", 1))
    base_name = d.get("base", None)
    assert base_name in (None, "W12_TRUE"), f"unexpected base {base_name} in {path}"
    max_skips = int(d["max_skips"])
    min_hard = int(d.get("min_hard", 2))
    min_soft = int(d.get("min_soft", 1))
    strip_only = bool(d.get("strip_only", False))
    no_soft = bool(d.get("no_soft", False))
    max_soft_orbits = int(d.get("max_soft_orbits", -1))
    cores = d["cores"]

    # 1. Strict bottom-up (B, F) verification of EVERY core DAG
    for ci, c in enumerate(cores):
        plan = verify_whs_dag_strict(c["H"], c["S"], c["dag"], N)
        assert plan.edges != 0, f"{path} core {ci}: empty used edges"

    # 2. Independently build exact Z3 coverage problem & verify UNSAT using ONLY verified cores!
    orbits = enumerate_physical_orbits(L, period=period, w12_base=(base_name == "W12_TRUE"))
    assert len(orbits) == d["orbits"] == 48 * L * period

    s = z3.Solver()
    hard_sources = [defaultdict(list) for _ in range(period)]
    soft_sources = [defaultdict(list) for _ in range(period)]
    fixed_H = [set() for _ in range(period)]
    skip_vars = []
    soft_opt_vars = []

    soft_max_piece = 3 if (base_name is None and "m3s2" in os.path.basename(path)) else 7
    free_count = 0
    for o in orbits:
        if o["internal_cover"] is not None:
            bt, m = o["internal_cover"]
            fixed_H[bt].add(m)
            continue
        free_count += 1
        oid = o["id"]
        pieces = o["pieces"]
        o_opts = []
        seen_h = set()
        for idx, (bk, bt, mask, plen) in enumerate(pieces):
            if plen >= min_hard and (bt, mask) not in seen_h:
                seen_h.add((bt, mask))
                v = z3.Bool(f"o{oid}_H{idx}")
                o_opts.append(v)
                hard_sources[bt][mask].append(v)
        max_p = max(p[3] for p in pieces)
        if not no_soft and max_p <= soft_max_piece:
            seen_s = set()
            for i in range(len(pieces)):
                if pieces[i][3] < min_soft:
                    continue
                for j in range(i + 1, len(pieces)):
                    if pieces[j][3] < min_soft:
                        continue
                    if strip_only and pieces[i][0][0] != pieces[j][0][0]:
                        continue
                    # Note: i < j guarantees pieces[i][0] != pieces[j][0] (two DISTINCT physical blocks!)
                    assert pieces[i][0] != pieces[j][0]
                    bt1, m1 = pieces[i][1], pieces[i][2]
                    bt2, m2 = pieces[j][1], pieces[j][2]
                    key = tuple(sorted([(bt1, m1), (bt2, m2)]))
                    if key in seen_s:
                        continue
                    seen_s.add(key)
                    v = z3.Bool(f"o{oid}_S{i}_{j}")
                    o_opts.append(v)
                    soft_opt_vars.append(v)
                    if bt1 == bt2 and m1 == m2:
                        soft_sources[bt1][m1].append((v, 2))
                    else:
                        soft_sources[bt1][m1].append((v, 1))
                        soft_sources[bt2][m2].append((v, 1))
        sv = z3.Bool(f"o{oid}_SKIP")
        skip_vars.append(sv)
        s.add(z3.Or(o_opts + [sv]))

    if "free_orbits" in d:
        assert free_count == d["free_orbits"], f"{path}: free_orbits {free_count} != {d['free_orbits']}"

    if max_skips == 0:
        for sv in skip_vars:
            s.add(z3.Not(sv))
    else:
        s.add(z3.AtMost(*skip_vars, max_skips))

    if max_soft_orbits == 0:
        for v in soft_opt_vars:
            s.add(z3.Not(v))
    elif max_soft_orbits > 0 and soft_opt_vars:
        s.add(z3.AtMost(*soft_opt_vars, max_soft_orbits))

    use_H = [{} for _ in range(period)]
    for bt in range(period):
        for fm in fixed_H[bt]:
            use_H[bt][fm] = z3.BoolVal(True)
        for m, vs in hard_sources[bt].items():
            if m in use_H[bt]:
                continue
            uh = z3.Bool(f"H{bt}_{m:x}")
            for v in vs:
                s.add(z3.Implies(v, uh))
            use_H[bt][m] = uh
        # Exact 1-step Black win: sharing a vertex across >=2 edges of (hard size 2 OR soft size 1)
        for v_idx in range(N):
            vb = 1 << v_idx
            h2s = [uh for hm, uh in use_H[bt].items() if hm.bit_count() == 2 and (hm & vb)]
            s1s = []
            for v, mult in soft_sources[bt].get(vb, []):
                if mult >= 2:
                    s.add(z3.Not(v))
                else:
                    s1s.append(v)
            comb = h2s + s1s
            if len(comb) > 1:
                s.add(z3.AtMost(*comb, 1))

    hard_sub_cache = [{} for _ in range(period)]

    def has_hard_sub(bt: int, mask: int):
        if mask not in hard_sub_cache[bt]:
            subs = [uh for hm, uh in use_H[bt].items() if (hm & mask) == hm]
            if any(z3.is_true(x) for x in subs):
                hard_sub_cache[bt][mask] = z3.BoolVal(True)
            else:
                hard_sub_cache[bt][mask] = z3.Or(subs) if subs else z3.BoolVal(False)
        return hard_sub_cache[bt][mask]

    def has_soft_ge(bt: int, mask: int, k: int):
        terms = soft_sources[bt].get(mask, [])
        if not terms:
            return z3.BoolVal(False)
        if k == 1:
            return z3.Or([v for v, _ in terms])
        if all(w == 1 for _, w in terms):
            return z3.AtLeast(*[v for v, _ in terms], k)
        return z3.PbGe(terms, k)

    # Half-turn (t, r) -> (L-1-t, 11-r) is an exact Z^2 isometry of the single block for period=1
    use_sym = (period == 1)
    for c in cores:
        bt = int(c.get("block", 0))
        H_m, S_m = c["H"], c["S"]
        conj = [has_hard_sub(bt, hm) for hm in H_m]
        for sm, cnt in Counter(S_m).items():
            conj.append(has_soft_ge(bt, sm, cnt))
        s.add(z3.Not(z3.And(conj)))
        if use_sym:
            H_s = [half_turn_block_mask(hm, L) for hm in H_m]
            S_s = [half_turn_block_mask(sm, L) for sm in S_m]
            conj2 = [has_hard_sub(bt, hm) for hm in H_s]
            for sm, cnt in Counter(S_s).items():
                conj2.append(has_soft_ge(bt, sm, cnt))
            s.add(z3.Not(z3.And(conj2)))

    res = s.check()
    assert res == z3.unsat, f"{path}: independent Z3 check returned {res} != UNSAT!"
    return len(cores), d


def main():
    test_cpp_private_leaf_equivalence()
    test_lt4_invariant()

    print("[3/4] Zero-trust audit of ALL 22 UNSAT proof files (strict W(H,S) DAGs + independent Z3 UNSAT)...")
    total_dags = 0
    for p in PROOF_FILES:
        nc, d = audit_single_proof(p)
        total_dags += nc
        print(f"  [PASS] {os.path.basename(p):34s} | {nc:4d} strict-verified DAGs + independent Z3 UNSAT")
    print(f"  OK: 22/22 proof files verified, {total_dags} total strict W(H,S) attack DAGs!")

    print("[4/4] Verifying Universal Boundary Locality (L=8, L=10) & cand1 refutation...")
    for p in ("/tmp/w12_transfer/s1d_P1_L8_s0_m3s2.json", "/tmp/w12_transfer/s1d_P1_L10_s0_m3s2.json"):
        d = json.load(open(p))
        L = d["L"]
        bot, top = {0, 1, 2}, {L - 3, L - 2, L - 1}
        for ci, c in enumerate(d["cores"]):
            rows = {v // 12 for m in c["H"] + c["S"] for v in mask_to_vertices(m)}
            assert rows <= bot or rows <= top, f"{p} core {ci} leaks outside 3-row bands: {rows}"
        print(f"  [PASS] {os.path.basename(p)}: {len(d['cores'])}/{len(d['cores'])} cores strictly in 3-row boundary bands!")

    # Verify L10 cand1 actually fails (and emit+verify its attack DAG on boundary rows 0..2!)
    cand = json.load(open("/tmp/w12_transfer/b2_w12_P1_L10_s0_m3s2.json.cand1.json"))
    L = cand["L"]
    N = 12 * L
    H_all = cand["H"]
    S_all = cand["S"]
    # Restrict to edges wholly inside rows 0..2 (strict subset -> if BLACK wins here, BLACK wins on full cand1!)
    band_mask = (1 << 36) - 1
    H_b = [m for m in H_all if (m & ~band_mask) == 0]
    S_b = [m for m in S_all if (m & ~band_mask) == 0]
    enc = list(H_b) + [m | (1 << (N + i)) for i, m in enumerate(S_b)]
    toks = ["cand1_band", "0", "100000", "1", str(len(enc))]
    for e in enc:
        vs = mask_to_vertices(e)
        toks.append(str(len(vs)))
        toks.extend(map(str, vs))
    proc = subprocess.run(
        ["/tmp/w12_transfer/slanted_zone_wh"],
        input=" ".join(toks) + "\n",
        text=True,
        capture_output=True,
        check=True,
    )
    out = proc.stdout.splitlines()
    assert out[0].split()[1] == "BLACK", f"cand1 band did not break: {out[0]}"
    verify_whs_dag_strict(H_b, S_b, out[1:], N)
    print(f"  [PASS] L10 cand1 boundary-band BLACK attack independently reproduced & DAG-verified ({out[0]})!")

    print("\nALL 4 ZERO-TRUST AUDIT CHECKS PASSED 100% FOR @transfer-1d!")


if __name__ == "__main__":
    main()
