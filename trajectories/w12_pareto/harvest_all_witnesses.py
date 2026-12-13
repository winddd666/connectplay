#!/usr/bin/env python3
"""Complete W=12 Pareto-frontier classification and open-window attack DAG harvesting
across cost=0 (625/315), cost=1 (7500/3750), and cost=2 (43700/21867).

Saves verified minimal sub-model open-window attack DAGs incrementally to:
  /tmp/w12_pareto/witness_dags.json
  /tmp/w12_pareto/pareto_classification.json
"""

from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import subprocess
import time

from explore_pareto import (
    DIRECTIONS,
    DIR_NAMES,
    W,
    dir_states,
    fam_str,
    model_str,
    pat_str,
    projections12,
    reflect_model,
    weaker_fam,
    weaker_model,
)
from solve_cost0 import targets12_with_meta, verify_dag

SOLVER_DFS = "/tmp/w12_pareto/slanted_zone"
SOLVER_PNS = "/tmp/w12_pareto/slanted_pns"


def verify_physical_edges(model, L: int, edges: list[list[int]], meta: list, shift: bool = True):
    """Independently verify that every edge in `edges` corresponds to a true subset
    of a distinct rules-v1 7-in-a-row line lying inside S_0 = {0 <= x - 2y <= 11}."""
    for e, (di, part, base_y) in zip(edges, meta, strict=True):
        dx, dy = DIRECTIONS[di]
        coords = []
        for v in e:
            t, r = divmod(v, W)
            assert 0 <= t < L and 0 <= r < W
            y = t - (r // 2 if shift else 0)
            x = 2 * y + r
            assert 0 <= x - 2 * y < W
            coords.append((x, y))
        # Confirm collinearity along (dx, dy) with unit step!
        x0, y0 = coords[0]
        for i, (xi, yi) in enumerate(coords):
            assert xi == x0 + i * dx and yi == y0 + i * dy, f"Non-collinear edge: {coords}"
        # Confirm pattern is an actual strip intersection of some 7-in-a-row in direction (dx, dy)
        rset = frozenset(x - 2 * y for x, y in coords)
        assert rset == part
        assert any(rset in projections12((dx, dy), s) for s in range(W)), f"Not a valid 7-projection: {rset}"


def run_solver_chunk(args):
    solver_path, chunk, L, limit_k, node_lim, max_elen = args
    lines = []
    info = {}
    for idx, m in chunk:
        m_sub = m
        if max_elen:
            m_sub = tuple(frozenset(p for p in f if len(p) <= max_elen) for f in m)
        edges, meta = targets12_with_meta(m_sub, L, shift=True, cyclic=False)
        if not edges or len(edges) > 512:
            continue
        lbl = f"J{idx}"
        parts = [lbl, str(limit_k), str(node_lim), "1", str(len(edges))]
        for e in edges:
            parts.append(str(len(e)))
            parts.extend(str(v) for v in e)
        lines.append(" ".join(parts))
        info[lbl] = (idx, m, m_sub, edges, meta)
    if not lines:
        return []
    inp = "\n".join(lines) + "\n"
    res = subprocess.run([solver_path], input=inp, text=True, capture_output=True, check=True)
    dags = defaultdict(list)
    statuses = {}
    cur = None
    for line in res.stdout.splitlines():
        if line.startswith("DAG "):
            dags[cur].append([int(x) for x in line.split()[1:]])
        else:
            toks = line.split()
            cur = toks[0]
            statuses[cur] = toks[1:]

    found = []
    for lbl, (idx, m, m_sub, edges, meta) in info.items():
        st = statuses.get(lbl, ["ERR"])
        if st[0] == "BLACK":
            rows = dags[lbl]
            _, free, depth, used_mask = verify_dag(edges, rows)
            verify_physical_edges(m_sub, L, edges, meta, shift=True)
            # Extract minimal sub-model of patterns actually used in this DAG!
            sub_sets = [set(), set(), set(), set()]
            for ei in range(len(edges)):
                if used_mask & (1 << ei):
                    di, part, _ = meta[ei]
                    sub_sets[di].add(part)
            sub_model = tuple(frozenset(s) for s in sub_sets)
            # Re-generate edges for EXACT sub_model at length L and re-map DAG leaf indices!
            sub_edges, sub_meta = targets12_with_meta(sub_model, L, shift=True, cyclic=False)
            # Map old edge vertex-tuple -> new edge index
            sub_edge_idx = {tuple(e): ni for ni, e in enumerate(sub_edges)}
            remapped_rows = []
            for r in rows:
                if r[1] < 0:
                    old_j = -1 - r[1]
                    new_j = sub_edge_idx[tuple(edges[old_j])]
                    remapped_rows.append([r[0], -1 - new_j])
                else:
                    remapped_rows.append(r)
            # Independently verify remapped DAG directly on sub_edges!
            _, free2, depth2, used2 = verify_dag(sub_edges, remapped_rows)
            verify_physical_edges(sub_model, L, sub_edges, sub_meta, shift=True)
            found.append((
                idx,
                sub_model,
                L,
                remapped_rows,
                used2.bit_count(),
                free2.bit_count(),
                depth2,
                len(remapped_rows),
                solver_path.split("/")[-1],
                limit_k,
            ))
    return found


def short_sig(m, max_len=5):
    return tuple(frozenset(p for p in f if len(p) <= max_len) for f in m)


def main():
    t0 = time.time()
    print("=== Step 1: Enumerate all W=12 models for cost=0, 1, 2 ===", flush=True)
    opts = [dir_states(d, 2) for d in DIRECTIONS]
    all_by_cost = {0: [], 1: [], 2: []}
    reps_by_cost = {0: [], 1: [], 2: []}
    for m in product(*opts):
        c = sum(o[f] for o, f in zip(opts, m))
        if c <= 2:
            all_by_cost[c].append(m)
            if model_str(m) <= model_str(reflect_model(m)):
                reps_by_cost[c].append(m)
    for c in (0, 1, 2):
        reps_by_cost[c].sort(key=model_str)
        print(f"  cost={c}: total={len(all_by_cost[c]):5d}, mod_sym={len(reps_by_cost[c]):5d}", flush=True)

    # Pre-index: build fast witness checker!
    # A witness sub-model S = (s0, s1, s2, s3) dominates M iff weaker_model(S, M) or weaker_model(S, reflect(M)).
    # Speed up checking across 25,932 models by precomputing per-direction bitmasks of which families in opts[d]
    # satisfy weaker_fam(s_d, f_d)!
    dir_fam_list = [list(opts[d].keys()) for d in range(4)]
    dir_fam_idx = [{f: i for i, f in enumerate(dir_fam_list[d])} for d in range(4)]

    # Flatten all 25,932 canonical representatives with their per-dir indices
    all_reps = []  # (cost, m, (i0,i1,i2,i3), (ri0,ri1,ri2,ri3))
    for c in (0, 1, 2):
        for m in reps_by_cost[c]:
            mr = reflect_model(m)
            idx_t = tuple(dir_fam_idx[d][m[d]] for d in range(4))
            ridx_t = tuple(dir_fam_idx[d][mr[d]] for d in range(4))
            all_reps.append((c, m, idx_t, ridx_t))

    witnesses = []  # list of dicts
    witness_subs = []  # list of sub_model tuples
    covered_by = {}  # rep_global_idx -> witness_idx

    def add_witness_and_propagate(sub_model, L, rows, used_edges, free_cells, depth, dag_nodes, solver_name, limit_k):
        # Check if already dominated by an existing witness (weaker or equal)
        sub_r = reflect_model(sub_model)
        for existing in witness_subs:
            if weaker_model(existing, sub_model) or weaker_model(existing, sub_r):
                return 0
        wi = len(witnesses)
        witness_subs.append(sub_model)
        # Precompute per-dir matching sets
        match_d = []
        for d in range(4):
            sd = sub_model[d]
            match_d.append({i for i, f in enumerate(dir_fam_list[d]) if weaker_fam(sd, f)})
        newly = 0
        for gi, (c, m, it, rit) in enumerate(all_reps):
            if gi in covered_by:
                continue
            if (
                (it[0] in match_d[0] and it[1] in match_d[1] and it[2] in match_d[2] and it[3] in match_d[3])
                or (rit[0] in match_d[0] and rit[1] in match_d[1] and rit[2] in match_d[2] and rit[3] in match_d[3])
            ):
                covered_by[gi] = wi
                newly += 1
        witnesses.append({
            "id": wi,
            "sub_model": model_str(sub_model),
            "sub_patterns": [[pat_str(p) for p in sorted(f, key=lambda x: sorted(x))] for f in sub_model],
            "L": L,
            "shift": True,
            "cyclic": False,
            "used_edges": used_edges,
            "free_cells": free_cells,
            "depth": depth,
            "dag_nodes": dag_nodes,
            "solver": solver_name,
            "limit_k": limit_k,
            "newly_covered_reps": newly,
            "dag": rows,
        })
        return newly

    def print_cov(stage):
        by_c = Counter()
        uncov_by_c = Counter()
        uncov_ml = defaultdict(Counter)
        for gi, (c, m, _, _) in enumerate(all_reps):
            if gi in covered_by:
                by_c[c] += 1
            else:
                uncov_by_c[c] += 1
                ml = min(len(p) for f in m for p in f)
                uncov_ml[c][ml] += 1
        print(
            f"[{stage}] ({time.time()-t0:.1f}s) witnesses={len(witnesses)} | "
            f"c0: {by_c[0]}/{len(reps_by_cost[0])} (rem {dict(sorted(uncov_ml[0].items()))}) | "
            f"c1: {by_c[1]}/{len(reps_by_cost[1])} (rem {dict(sorted(uncov_ml[1].items()))}) | "
            f"c2: {by_c[2]}/{len(reps_by_cost[2])} (rem {dict(sorted(uncov_ml[2].items()))})",
            flush=True,
        )

    # Helper: select weakest uncovered representatives grouped by len<=5 signature (prioritizing cost=2 first!)
    def select_candidates(target_costs=(2, 1, 0), max_sig_len=5, max_per_sig=1, max_total=400):
        # Group uncovered reps by short signature; prefer highest cost (weakest model!) so any witness generalizes maximally!
        groups = defaultdict(list)
        for gi, (c, m, _, _) in enumerate(all_reps):
            if gi in covered_by or c not in target_costs:
                continue
            ml = min(len(p) for f in m for p in f)
            if ml >= 4:
                continue  # handle >=4-cell core separately
            sig = short_sig(m, max_sig_len)
            groups[sig].append((gi, c, m, ml))
        cands = []
        for sig, items in sorted(groups.items(), key=lambda kv: (min(x[3] for x in kv[1]), -max(x[1] for x in kv[1]), len(kv[1])), reverse=False):
            # Pick highest cost (weakest), and fewest targets!
            items.sort(key=lambda x: (-x[1], sum(len(f) for f in x[2]), model_str(x[2])))
            for gi, c, m, ml in items[:max_per_sig]:
                cands.append((gi, m))
        # Also prioritize signatures with MOST uncovered models!
        # Wait: sort by (-group_size, min_len)
        sig_sizes = {sig: len(items) for sig, items in groups.items()}
        cands.sort(key=lambda pair: (-sig_sizes[short_sig(pair[1], max_sig_len)], min(len(p) for f in pair[1] for p in f)))
        return cands[:max_total]

    # Run staged witness-harvesting waves! (All use rock-solid slanted_zone DFS, saving incrementally after every wave!)
    waves = [
        ("W1_DFS_L4_e0", SOLVER_DFS, (2, 1, 0), 4, 4, 4, 25000, 0, 500),
        ("W2_DFS_L5_e0", SOLVER_DFS, (2, 1, 0), 4, 5, 4, 35000, 0, 500),
        ("W3_DFS_L6_e0", SOLVER_DFS, (2, 1, 0), 4, 6, 4, 50000, 0, 500),
        ("W4_c0_DFS_L5", SOLVER_DFS, (0,), 6, 5, 4, 40000, 0, 100),
        ("W5_c0_DFS_L6", SOLVER_DFS, (0,), 6, 6, 4, 60000, 0, 100),
        ("W6_c1_DFS_L5", SOLVER_DFS, (1,), 5, 5, 4, 40000, 0, 350),
        ("W7_c1_DFS_L6", SOLVER_DFS, (1,), 5, 6, 4, 60000, 0, 350),
        ("W8_DFS_L7_e4", SOLVER_DFS, (2, 1, 0), 5, 7, 5, 80000, 4, 300),
        ("W9_DFS_L8_e4", SOLVER_DFS, (2, 1, 0), 5, 8, 5, 100000, 4, 300),
        ("W10_DFS_L9_e4", SOLVER_DFS, (2, 1, 0), 5, 9, 5, 120000, 4, 250),
        ("W11_DFS_L10_e4", SOLVER_DFS, (2, 1, 0), 5, 10, 5, 150000, 4, 200),
        ("W12_c0_DFS_L10_e4", SOLVER_DFS, (0,), 6, 10, 6, 200000, 4, 60),
    ]

    def save_checkpoint():
        with open("/tmp/w12_pareto/witness_dags_ckpt.json", "w") as f:
            json.dump({
                "width": W,
                "boundary": "open_shift_true",
                "num_witnesses": len(witnesses),
                "witnesses": witnesses,
            }, f)

    for wname, solver, tcosts, sig_len, L, k, nlim, max_elen, cap in waves:
        cands = select_candidates(target_costs=tcosts, max_sig_len=sig_len, max_per_sig=1, max_total=cap)
        if not cands:
            print(f"[{wname}] No uncovered candidates left!", flush=True)
            break
        chunks = [cands[i::8] for i in range(8)]
        found_all = []
        with ProcessPoolExecutor(max_workers=4) as ex:
            for res_list in ex.map(run_solver_chunk, [(solver, ch, L, k, nlim, max_elen) for ch in chunks if ch]):
                found_all.extend(res_list)
        # Sort found witnesses by smallest sub-model size first so weakest witnesses are added first!
        found_all.sort(key=lambda x: (sum(len(f) for f in x[1]), x[4], x[2]))
        added_w = 0
        for idx, sub_model, wL, rows, ue, fc, dep, dn, sname, lk in found_all:
            n_cov = add_witness_and_propagate(sub_model, wL, rows, ue, fc, dep, dn, sname, lk)
            if n_cov > 0:
                added_w += 1
        print_cov(f"{wname} (tried={len(cands)}, broken={len(found_all)}, +w={added_w})")
        save_checkpoint()

    # Prune redundant witnesses (in case an earlier witness is strictly stronger than a later witness!)
    print("\n=== Step 2: Minimize witness set (keep only non-redundant minimal sub-models) ===", flush=True)
    # A witness w_i is redundant if some other w_j (j != i) has weaker_model(sub_j, sub_i) or weaker_model(sub_j, reflect(sub_i))
    keep_idx = []
    for i, w in enumerate(witnesses):
        si = witness_subs[i]
        sir = reflect_model(si)
        redundant = False
        for j in range(len(witnesses)):
            if i == j:
                continue
            sj = witness_subs[j]
            if weaker_model(sj, si) or weaker_model(sj, sir):
                # If equivalent, keep smaller id
                if (weaker_model(si, sj) or weaker_model(sir, sj)) and j > i:
                    continue
                redundant = True
                break
        if not redundant:
            keep_idx.append(i)
    min_witnesses = []
    for new_id, old_i in enumerate(keep_idx):
        w = dict(witnesses[old_i])
        w["id"] = new_id
        min_witnesses.append(w)
    min_subs = [witness_subs[i] for i in keep_idx]
    print(f"Minimized witnesses: {len(witnesses)} -> {len(min_witnesses)} minimal sub-model DAGs!", flush=True)

    # Re-verify exact coverage across ALL 25,932 canonical reps using ONLY min_witnesses!
    cov_counts = {0: Counter(), 1: Counter(), 2: Counter()}
    uncov_counts = {0: Counter(), 1: Counter(), 2: Counter()}
    uncov_models_c0 = []
    uncov_sigs_by_cost = {0: Counter(), 1: Counter(), 2: Counter()}
    match_tables = []
    for sub in min_subs:
        match_tables.append([
            {i for i, f in enumerate(dir_fam_list[d]) if weaker_fam(sub[d], f)}
            for d in range(4)
        ])

    for gi, (c, m, it, rit) in enumerate(all_reps):
        ml = min(len(p) for f in m for p in f)
        hit = False
        for mt in match_tables:
            if (
                (it[0] in mt[0] and it[1] in mt[1] and it[2] in mt[2] and it[3] in mt[3])
                or (rit[0] in mt[0] and rit[1] in mt[1] and rit[2] in mt[2] and rit[3] in mt[3])
            ):
                hit = True
                break
        if hit:
            cov_counts[c][ml] += 1
        else:
            uncov_counts[c][ml] += 1
            sig_str = "/".join(",".join(sorted(pat_str(p) for p in f if len(p) <= 3)) for f in m)
            uncov_sigs_by_cost[c][sig_str] += 1
            if c == 0:
                uncov_models_c0.append((ml, model_str(m)))

    print("\n=== Step 3: Exact Coverage Summary (using ONLY minimal sub-model witnesses) ===")
    for c in (0, 1, 2):
        tot = len(reps_by_cost[c])
        cov = sum(cov_counts[c].values())
        unc = sum(uncov_counts[c].values())
        print(f"  cost={c}: REFUTED={cov:5d}/{tot:5d} ({100*cov/tot:.2f}%), UNREFUTED={unc:4d} | "
              f"refuted_by_minlen={dict(sorted(cov_counts[c].items()))} | "
              f"unrefuted_by_minlen={dict(sorted(uncov_counts[c].items()))}")
        print(f"    unrefuted len<=3 signatures ({len(uncov_sigs_by_cost[c])} distinct): top 10 = {uncov_sigs_by_cost[c].most_common(10)}")

    # Save witness_dags.json
    with open("/tmp/w12_pareto/witness_dags.json", "w") as f:
        json.dump({
            "width": W,
            "boundary": "open_shift_true",
            "num_witnesses": len(min_witnesses),
            "witnesses": min_witnesses,
        }, f, indent=1)

    # Save pareto_classification.json
    summary = {
        "width": W,
        "directions": {n: list(d) for n, d in zip(DIR_NAMES, DIRECTIONS)},
        "per_direction_counts": {
            n: {
                "total": len(opts[i]),
                "cost0": sum(1 for v in opts[i].values() if v == 0),
                "cost1": sum(1 for v in opts[i].values() if v == 1),
                "cost2": sum(1 for v in opts[i].values() if v == 2),
            }
            for i, n in enumerate(DIR_NAMES)
        },
        "models_by_cost": {
            str(c): {
                "total": len(all_by_cost[c]),
                "mod_sym": len(reps_by_cost[c]),
                "refuted_mod_sym": sum(cov_counts[c].values()),
                "unrefuted_mod_sym": sum(uncov_counts[c].values()),
                "refuted_by_min_target_len": {str(k): v for k, v in sorted(cov_counts[c].items())},
                "unrefuted_by_min_target_len": {str(k): v for k, v in sorted(uncov_counts[c].items())},
                "unrefuted_short_signatures": dict(uncov_sigs_by_cost[c].most_common()),
            }
            for c in (0, 1, 2)
        },
        "global_cross_cost_pareto_counts": {
            "K<=0": {"total": len(all_by_cost[0]), "mod_sym": len(reps_by_cost[0]), "true_cost_dist": {"0": len(all_by_cost[0])}},
            "K<=1": {"total": len(all_by_cost[1]), "mod_sym": len(reps_by_cost[1]), "true_cost_dist": {"1": len(all_by_cost[1])}},
            "K<=2": {"total": len(all_by_cost[2]), "mod_sym": len(reps_by_cost[2]), "true_cost_dist": {"2": len(all_by_cost[2])}},
        },
        "unrefuted_cost0_models": uncov_models_c0,
        "num_minimal_witnesses": len(min_witnesses),
    }
    with open("/tmp/w12_pareto/pareto_classification.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(f"\nSaved /tmp/w12_pareto/witness_dags.json and /tmp/w12_pareto/pareto_classification.json ({time.time()-t0:.1f}s)")


if __name__ == "__main__":
    main()
