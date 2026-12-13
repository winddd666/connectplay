"""Exact Z3 + C++ CEGAR solver for 1D periodic block cutting + Response Transfer W(H, S).

Partitions Z^2 by lattice Lambda = Z*(12, 0) + Z*(2L, L) into blocks B_{m,k} of 12*L cells.
Enumerates all 48*L physical 7-in-a-row translation orbits mod Lambda.
Every orbit o can be:
  - Hard(i): assign nonempty piece m_i (|m_i| >= 2) in block b_i to H
  - Soft(i, j): assign two pieces m_i, m_j in distinct blocks b_i != b_j to S
  - Skip: pay 1 skip (subject to total skips <= max_skips)
Can also restrict to strip-only (m=0) pieces if --strip-only is passed.
"""
import argparse
import json
import subprocess
import sys
import time
from collections import Counter, defaultdict
import z3

DIRECTIONS = [
    ("H", (1, 0)),
    ("D+", (-1, -1)),
    ("V", (0, -1)),
    ("D-", (1, -1)),
]


def cell_to_block(x, y, L):
    m, r = divmod(x - 2 * y, 12)
    xp = x - 12 * m
    k, t = divmod(xp // 2, L)
    return (m, k), (t, r)


def block_to_cell(m, k, t, r, L):
    xp = 2 * (k * L + t) + (r & 1)
    y = (k * L + t) - (r // 2)
    x = xp + 12 * m
    return (x, y)


def get_all_orbits(L):
    orbits = []
    for dname, (dx, dy) in DIRECTIONS:
        for t in range(L):
            for r in range(12):
                x0, y0 = block_to_cell(0, 0, t, r, L)
                cells = [(x0 + i * dx, y0 + i * dy) for i in range(7)]
                by_block = defaultdict(list)
                for cx, cy in cells:
                    bk, tr = cell_to_block(cx, cy, L)
                    by_block[bk].append(tr)
                pieces = []
                for bk, trs in sorted(by_block.items()):
                    mask = sum(1 << (12 * lt + lr) for lt, lr in trs)
                    pieces.append((bk, mask, tuple(sorted(trs))))
                orbits.append({
                    "id": len(orbits),
                    "dir": dname,
                    "start_tr": (t, r),
                    "start_xy": (x0, y0),
                    "cells_xy": cells,
                    "pieces": pieces,
                })
    return orbits


def verify_dag(edges, dag_lines):
    """Independent bottom-up (B, F) verifier for Maker-Breaker attack DAG."""
    nodes = []
    used_eids = set()
    for line in dag_lines:
        parts = list(map(int, line.split()[1:]))
        x = parts[0]
        xbit = 1 << x
        children = parts[1:]
        if len(children) == 1 and children[0] < 0:
            eid = -children[0] - 1
            used_eids.add(eid)
            e = edges[eid]
            assert e & xbit, f"leaf move {x} not in edge {eid}"
            B = e & ~xbit
            F = xbit
            nodes.append((B, F))
        else:
            assert len(children) >= 1
            common_F = None
            union_B = 0
            union_F = 0
            for cid in children:
                cB, cF = nodes[cid]
                assert not (cF & xbit), f"move {x} reused in F of child {cid}"
                common_F = cF if common_F is None else (common_F & cF)
                union_B |= cB
                union_F |= cF
            assert common_F == 0, f"common F not empty: {common_F}"
            B = union_B & ~xbit
            F = union_F | xbit
            assert (B & F) == 0, f"B and F overlap"
            nodes.append((B, F))
    root_B, root_F = nodes[-1]
    assert root_B == 0, f"root B not empty: {root_B}"
    return used_eids


class PersistentSolver:
    def __init__(self, bin_path="/tmp/w12_transfer/slanted_zone_wh"):
        self.proc = subprocess.Popen(
            [bin_path],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        self.qid = 0

    def query(self, n_phys, H, S, limit_k=0, node_limit=0, emit_proof=1):
        self.qid += 1
        label = f"q{self.qid}"
        edges = list(H)
        for i, s in enumerate(S):
            edges.append(s | (1 << (n_phys + i)))
        lines = [f"{label} {limit_k} {node_limit} {emit_proof} {len(edges)}"]
        for e in edges:
            vs = [v for v in range(e.bit_length()) if (e >> v) & 1]
            lines.append(f"{len(vs)} " + " ".join(map(str, vs)))
        self.proc.stdin.write("\n".join(lines) + "\n")
        self.proc.stdin.flush()

        header = self.proc.stdout.readline().strip().split()
        assert header[0] == label, f"Expected {label}, got {header}"
        verdict = header[1]
        nodes = int(header[2])
        dags = []
        if verdict == "BLACK" and emit_proof:
            # Read DAG lines until we can't? Wait: slanted_zone_wh doesn't print an END marker!
            # We should know when DAG ends or send a dummy query? No, let's check:
            # In slanted_zone_wh, we can just send a tiny 0-edge sentinel query to flush!
            pass
        return verdict, nodes, edges

    def query_with_dag(self, n_phys, H, S, limit_k=0, node_limit=0, emit_proof=1):
        self.qid += 1
        label = f"q{self.qid}"
        sentinel = f"s{self.qid}"
        edges = list(H)
        for i, s in enumerate(S):
            edges.append(s | (1 << (n_phys + i)))
        lines = [f"{label} {limit_k} {node_limit} {emit_proof} {len(edges)}"]
        for e in edges:
            vs = [v for v in range(e.bit_length()) if (e >> v) & 1]
            lines.append(f"{len(vs)} " + " ".join(map(str, vs)))
        # Sentinel 0-edge query so we know exactly where DAG output ends
        lines.append(f"{sentinel} 0 0 0 0")
        self.proc.stdin.write("\n".join(lines) + "\n")
        self.proc.stdin.flush()

        header = self.proc.stdout.readline().strip().split()
        assert header[0] == label, f"Expected {label}, got {header}"
        verdict = header[1]
        nodes = int(header[2])
        dags = []
        while True:
            line = self.proc.stdout.readline().strip()
            if line.startswith(sentinel + " "):
                break
            if line.startswith("DAG "):
                dags.append(line)
        return verdict, nodes, edges, dags

    def close(self):
        self.proc.stdin.close()
        self.proc.wait()


def minimize_core(solver, n_phys, H_core, S_core, node_limit=200000):
    """Greedily shrink (H_core, S_core) to a minimal BLACK-winning core with verified DAG."""
    H = list(H_core)
    S = list(S_core)
    # Try dropping hard edges first, then soft edges
    changed = True
    best_dags = None
    best_edges = None
    while changed:
        changed = False
        # Try dropping from H
        for i in range(len(H) - 1, -1, -1):
            H_try = H[:i] + H[i + 1 :]
            v, _, edges, dags = solver.query_with_dag(n_phys, H_try, S, limit_k=0, node_limit=node_limit, emit_proof=1)
            if v == "BLACK":
                used = verify_dag(edges, dags)
                H = [H_try[idx] for idx in sorted(used) if idx < len(H_try)]
                S = [S[idx - len(H_try)] for idx in sorted(used) if idx >= len(H_try)]
                best_dags = dags
                best_edges = edges
                changed = True
                break
        if changed:
            continue
        # Try dropping from S
        for i in range(len(S) - 1, -1, -1):
            S_try = S[:i] + S[i + 1 :]
            v, _, edges, dags = solver.query_with_dag(n_phys, H, S_try, limit_k=0, node_limit=node_limit, emit_proof=1)
            if v == "BLACK":
                used = verify_dag(edges, dags)
                H = [H[idx] for idx in sorted(used) if idx < len(H)]
                S = [S_try[idx - len(H)] for idx in sorted(used) if idx >= len(H)]
                best_dags = dags
                best_edges = edges
                changed = True
                break
    # Re-extract clean DAG on exact minimal (H, S)
    v, _, edges, dags = solver.query_with_dag(n_phys, H, S, limit_k=0, node_limit=0, emit_proof=1)
    assert v == "BLACK"
    verify_dag(edges, dags)
    return H, S, edges, dags


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--L", type=int, required=True)
    ap.add_argument("--max-skips", type=int, required=True)
    ap.add_argument("--strip-only", action="store_true", help="Restrict soft transfers to within-strip (same m) pieces only")
    ap.add_argument("--no-soft", action="store_true", help="Disable soft transfers (hard targets only)")
    ap.add_argument("--node-limit", type=int, default=2000000)
    ap.add_argument("--out", type=str, default="")
    ap.add_argument("--max-iters", type=int, default=5000)
    args = ap.parse_args()

    L = args.L
    N = 12 * L
    orbits = get_all_orbits(L)
    print(f"Building Z3 model for L={L} (N={N}, {len(orbits)} orbits), max_skips={args.max_skips}, strip_only={args.strip_only}, no_soft={args.no_soft}")

    opt_vars = []  # per orbit: list of (z3.Bool, kind, data)
    skip_vars = []
    all_hard_masks = set()
    all_soft_masks = set()

    for o in orbits:
        oid = o["id"]
        pieces = o["pieces"]
        o_opts = []
        # Hard options (piece size >= 2)
        for idx, (bk, mask, trs) in enumerate(pieces):
            if len(trs) >= 2:
                v = z3.Bool(f"o{oid}_H{idx}")
                o_opts.append((v, "H", mask))
                all_hard_masks.add(mask)
        # Soft-pair options (two distinct blocks)
        if not args.no_soft:
            for i in range(len(pieces)):
                for j in range(i + 1, len(pieces)):
                    if args.strip_only and pieces[i][0][0] != pieces[j][0][0]:
                        continue
                    v = z3.Bool(f"o{oid}_S{i}_{j}")
                    m1, m2 = pieces[i][1], pieces[j][1]
                    o_opts.append((v, "S", (m1, m2)))
                    all_soft_masks.add(m1)
                    all_soft_masks.add(m2)
        sv = z3.Bool(f"o{oid}_SKIP")
        skip_vars.append(sv)
        opt_vars.append((o_opts, sv))

    s = z3.Solver()
    # Exactly one option per orbit (or at least one; using AtMost(1) + Or makes counting exact)
    for o_opts, sv in opt_vars:
        lits = [v for v, _, _ in o_opts] + [sv]
        s.add(z3.Or(lits))
        # Using PbEq(..., 1) guarantees clean multiplicity counting
        s.add(z3.PbEq([(lit, 1) for lit in lits], 1))

    # Skip budget
    if args.max_skips == 0:
        for sv in skip_vars:
            s.add(z3.Not(sv))
    else:
        s.add(z3.PbLe([(sv, 1) for sv in skip_vars], args.max_skips))

    # Hard mask indicators: use_H[m] iff at least one orbit picks H with mask m
    hard_sources = defaultdict(list)
    soft_sources = defaultdict(list)  # mask -> list of (var, weight)
    for o_opts, _ in opt_vars:
        for v, kind, data in o_opts:
            if kind == "H":
                hard_sources[data].append(v)
            else:
                m1, m2 = data
                if m1 == m2:
                    soft_sources[m1].append((v, 2))
                else:
                    soft_sources[m1].append((v, 1))
                    soft_sources[m2].append((v, 1))

    use_H = {}
    for m, vs in hard_sources.items():
        uh = z3.Bool(f"H_{m:x}")
        s.add(uh == z3.Or(vs))
        use_H[m] = uh

    # Monotone hard subset indicators (lazily created for conflict clauses)
    hard_sub_cache = {}
    def has_hard_sub(m):
        if m not in hard_sub_cache:
            subs = [uh for hm, uh in use_H.items() if (hm & m) == hm]
            hard_sub_cache[m] = z3.Or(subs) if subs else z3.BoolVal(False)
        return hard_sub_cache[m]

    # Soft multiplicity expressions (using PbGe directly!)
    def has_soft_ge(m, k):
        terms = soft_sources.get(m, [])
        if not terms:
            return z3.BoolVal(False)
        if k == 1:
            return z3.Or([v for v, _ in terms])
        return z3.PbGe(terms, k)

    # Instant 100%-sound 1-step necessary constraints (prevent trivial 1-node loops):
    # 1) For every physical vertex v, total of (distinct hard 2-edges containing v) + (soft 1-edges == {v}) <= 1
    for v_idx in range(N):
        vb = 1 << v_idx
        h2_at_v = [(uh, 1) for hm, uh in use_H.items() if hm.bit_count() == 2 and (hm & vb)]
        s1_at_v = soft_sources.get(vb, [])
        comb = h2_at_v + s1_at_v
        if len(comb) > 1 or any(w > 1 for _, w in comb):
            s.add(z3.PbLe(comb, 1))

    print(f"Model built: {len(use_H)} distinct hard masks, {len(soft_sources)} distinct soft masks. Starting CEGAR...")
    solver = PersistentSolver()
    t0 = time.time()
    proof_cores = []

    for it in range(1, args.max_iters + 1):
        res = s.check()
        if res == z3.unsat:
            dt = time.time() - t0
            print(f"\n[UNSAT] PROVEN IMPOSSIBLE at L={L}, max_skips={args.max_skips} in {it-1} CEGAR iterations ({dt:.2f}s)!")
            print(f"Total verified attack cores: {len(proof_cores)}")
            if args.out:
                with open(args.out, "w") as f:
                    json.dump({
                        "status": "UNSAT",
                        "L": L,
                        "N": N,
                        "orbits": len(orbits),
                        "max_skips": args.max_skips,
                        "strip_only": args.strip_only,
                        "no_soft": args.no_soft,
                        "iterations": it - 1,
                        "elapsed_sec": dt,
                        "cores": proof_cores,
                    }, f)
            solver.close()
            return

        model = s.model()
        # Extract minimal H (removing supersets) and multiset S
        raw_H = [hm for hm, uh in use_H.items() if z3.is_true(model.eval(uh, model_completion=True))]
        raw_H.sort(key=lambda m: (m.bit_count(), m))
        H = []
        for hm in raw_H:
            if not any((prev & hm) == prev for prev in H):
                H.append(hm)
        S = []
        for sm, terms in soft_sources.items():
            cnt = sum(w for v, w in terms if z3.is_true(model.eval(v, model_completion=True)))
            for _ in range(cnt):
                S.append(sm)
        skips = sum(1 for sv in skip_vars if z3.is_true(model.eval(sv, model_completion=True)))

        # First run fast check (with limit_k=0 and node_limit)
        verdict, nodes, edges, dags = solver.query_with_dag(
            N, H, S, limit_k=0, node_limit=args.node_limit, emit_proof=1
        )
        if verdict == "WHITE":
            dt = time.time() - t0
            print(f"\n[BREAKTHROUGH WHITE!!] L={L}, skips={skips}/{len(orbits)} ({len(orbits)-skips}/{len(orbits)} = {(len(orbits)-skips)/len(orbits):.6f}) in {it} iters ({dt:.2f}s), solver_nodes={nodes}!")
            print(f"  |H|={len(H)}, |S|={len(S)}")
            # Extract full orbit assignments
            assignments = []
            for o, (o_opts, sv) in zip(orbits, opt_vars):
                if z3.is_true(model.eval(sv, model_completion=True)):
                    assignments.append({"orbit_id": o["id"], "dir": o["dir"], "start_xy": o["start_xy"], "type": "SKIP"})
                else:
                    for v, kind, data in o_opts:
                        if z3.is_true(model.eval(v, model_completion=True)):
                            assignments.append({
                                "orbit_id": o["id"],
                                "dir": o["dir"],
                                "start_xy": o["start_xy"],
                                "cells_xy": o["cells_xy"],
                                "pieces": [(list(bk), m, [list(tr) for tr in trs]) for bk, m, trs in o["pieces"]],
                                "type": kind,
                                "data": data if kind == "H" else list(data),
                            })
                            break
            if args.out:
                with open(args.out, "w") as f:
                    json.dump({
                        "status": "WHITE",
                        "L": L,
                        "N": N,
                        "orbits": len(orbits),
                        "skips": skips,
                        "covered": len(orbits) - skips,
                        "H": H,
                        "S": S,
                        "assignments": assignments,
                        "solver_nodes": nodes,
                        "elapsed_sec": dt,
                    }, f, indent=2)
            solver.close()
            return
        elif verdict == "BUDGET_EXCEEDED":
            # Retry with unlimited budget or focused limit_k=8 to see if BLACK
            v2, n2, edges2, dags2 = solver.query_with_dag(N, H, S, limit_k=8, node_limit=args.node_limit, emit_proof=1)
            if v2 == "BLACK":
                verdict, nodes, edges, dags = v2, n2, edges2, dags2
            else:
                print(f"  [iter {it}] BUDGET_EXCEEDED on |H|={len(H)} |S|={len(S)} skips={skips}! Retrying exact unlimited...")
                verdict, nodes, edges, dags = solver.query_with_dag(N, H, S, limit_k=0, node_limit=0, emit_proof=1)
                if verdict == "WHITE":
                    # Handled next? No, handle right here!
                    print(f"  [BREAKTHROUGH WHITE ON UNLIMITED!!] nodes={nodes}")
                    solver.close()
                    return

        assert verdict == "BLACK", f"Unexpected verdict {verdict}"
        used = verify_dag(edges, dags)
        H_core = [H[idx] for idx in sorted(used) if idx < len(H)]
        S_core = [S[idx - len(H)] for idx in sorted(used) if idx >= len(H)]
        # Minimize core for strong conflict clause
        H_min, S_min, min_edges, min_dags = minimize_core(solver, N, H_core, S_core)

        # Build sound conflict clause
        conj = [has_hard_sub(hm) for hm in H_min]
        sc = Counter(S_min)
        for sm, cnt in sc.items():
            conj.append(has_soft_ge(sm, cnt))
        s.add(z3.Not(z3.And(conj)))

        proof_cores.append({
            "iter": it,
            "H": H_min,
            "S": S_min,
            "dag": min_dags,
        })
        if it <= 15 or it % 25 == 0:
            print(f"  [iter {it:4d}] BLACK ({nodes:6d}n) |H|={len(H)} |S|={len(S)} skips={skips} -> min_core |H|={len(H_min)} |S|={len(S_min)} ({time.time()-t0:.1f}s)", flush=True)

    print(f"Reached max_iters={args.max_iters} without UNSAT or WHITE.")
    solver.close()


if __name__ == "__main__":
    main()
