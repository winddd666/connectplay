"""Inspect W12_TRUE cut along t = k*L and test natural soft/hard W(H, S) assignments."""
import subprocess
from collections import defaultdict

DIRECTIONS = [
    ("H", (1, 0)),
    ("D+", (-1, -1)),
    ("V", (0, -1)),
    ("D-", (1, -1)),
]

W12_TRUE = {
    "H":  [(0,1,2,3), (1,2,3,4,5,6,7), (2,3,4,5,6,7,8), (3,4,5,6,7,8,9), (4,5,6,7,8,9,10), (8,9,10,11)],
    "D+": [(0,1,2,3), (1,2,3,4,5,6,7), (2,3,4,5,6,7,8), (3,4,5,6,7,8,9), (4,5,6,7,8,9,10), (8,9,10,11)],
    "V":  [(0,2,4,6), (1,3,5,7), (4,6,8,10), (5,7,9,11)],
    "D-": [(0,3,6,9), (1,4,7,10), (2,5,8,11)],
}

def get_w12true_cut(L):
    """Return internal hard targets and crossing targets (across one period 0 <= t_min < L)."""
    internal = []
    crossing = []
    # Each target in W12_TRUE is shifted by y in Z.
    # For a given pat, its cells have t_i = y + i*dy + r_i//2.
    # Let t_min = min(t_i). Shifting y by +1 shifts all t_i by +1.
    # So canonical period-L orbits of W12_TRUE targets correspond to t_min in 0..L-1!
    for dname, (dx, dy) in DIRECTIONS:
        for pat in W12_TRUE[dname]:
            base_ts = [i * dy + (r // 2) for i, r in enumerate(pat)]
            min_b = min(base_ts)
            rel_tr = [(bt - min_b, r) for bt, r in zip(base_ts, pat)]
            for t0 in range(L):
                by_bk = defaultdict(list)
                for dt, r in rel_tr:
                    t = t0 + dt
                    bk, lt = divmod(t, L)
                    by_bk[bk].append((lt, r))
                if len(by_bk) == 1:
                    bk = next(iter(by_bk))
                    mask = sum(1 << (12 * lt + lr) for lt, lr in by_bk[bk])
                    internal.append((dname, pat, t0, mask, sorted(by_bk[bk])))
                else:
                    pieces = []
                    for bk, trs in sorted(by_bk.items()):
                        mask = sum(1 << (12 * lt + lr) for lt, lr in trs)
                        pieces.append((bk, mask, sorted(trs)))
                    crossing.append((dname, pat, t0, pieces))
    return internal, crossing

def run_solver(cases):
    inp = []
    for label, limit_k, node_limit, emit_proof, n_phys, H, S in cases:
        edges = list(H)
        for i, s in enumerate(S):
            edges.append(s | (1 << (n_phys + i)))
        inp.append(f"{label} {limit_k} {node_limit} {emit_proof} {len(edges)}")
        for e in edges:
            vs = [v for v in range(e.bit_length()) if (e >> v) & 1]
            inp.append(f"{len(vs)} " + " ".join(map(str, vs)))
    proc = subprocess.run(
        ["/tmp/w12_transfer/slanted_zone"],
        input="\n".join(inp) + "\n",
        text=True,
        capture_output=True,
        check=True,
    )
    return proc.stdout

for L in [2, 3, 4, 5, 6]:
    internal, crossing = get_w12true_cut(L)
    print(f"\n=== W12_TRUE cut L={L} (N={12*L} cells) ===")
    print(f"  internal={len(internal)}, crossing={len(crossing)} (total={len(internal)+len(crossing)} == {19*L})")
    split_hist = defaultdict(int)
    for dname, pat, t0, pieces in crossing:
        sizes = tuple(len(p[2]) for p in pieces)
        split_hist[(len(pat), sizes)] += 1
    print("  crossing splits (orig_size, piece_sizes):", dict(sorted(split_hist.items())))

    # Construct baseline assignments:
    # 1) internal only
    H_int = [x[3] for x in internal]
    # 2) natural hard/soft:
    #    - if max piece >= 4: take largest piece as HARD
    #    - else if max piece == 3 and 2 pieces (3+1): try (a) 3-hard, (b) 3-soft + 1-soft
    #    - else (2+2): both 2-soft
    H_a, S_a = list(H_int), []
    H_b, S_b = list(H_int), []
    H_allsoft, S_allsoft = list(H_int), []
    for dname, pat, t0, pieces in crossing:
        # sort pieces by size descending
        ps = sorted(pieces, key=lambda p: -len(p[2]))
        # allsoft: top 2 pieces as soft
        if len(ps) >= 2:
            S_allsoft.append(ps[0][1])
            S_allsoft.append(ps[1][1])
        else:
            H_allsoft.append(ps[0][1])

        if len(ps[0][2]) >= 4:
            H_a.append(ps[0][1])
            H_b.append(ps[0][1])
        elif len(ps[0][2]) == 3:
            H_a.append(ps[0][1])
            S_b.append(ps[0][1])
            S_b.append(ps[1][1])
        else:
            # 2+2
            S_a.append(ps[0][1])
            S_a.append(ps[1][1])
            S_b.append(ps[0][1])
            S_b.append(ps[1][1])

    cases = [
        (f"L{L}_internal", 0, 500000, 0, 12*L, H_int, []),
        (f"L{L}_nat_3hard", 0, 500000, 0, 12*L, H_a, S_a),
        (f"L{L}_nat_3soft", 0, 500000, 0, 12*L, H_b, S_b),
        (f"L{L}_allsoft", 0, 500000, 0, 12*L, H_allsoft, S_allsoft),
    ]
    out = run_solver(cases)
    for line in out.strip().splitlines():
        print("   ", line)
