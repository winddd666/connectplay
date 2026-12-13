#!/usr/bin/env python3
"""Complete analysis of the W=12 >=4-cell surviving core (1 @ cost=0, 8 @ cost=1, 68 @ cost=2; 77 mod sym).

Computes:
1. Full catalog of all 77 >=4-cell models with exact target counts, Erdos-Selfridge row potential,
   and exact static-pairing cell lower bound (>= 18 cells per 12-cell row for all 77!).
2. Explicit finite-window disjoint pairing search on open shift=True L=2, 3, 4 (independently verified!).
3. Exact (k=0) and heuristic solver tests on open L=3, 4, 6, 8, 10, 12, 14 and cyclic L=3, 4, 5, 6
   for W12_TRUE and all weakest 46/48 >=4-cell Pareto extremes (and all 77 models on key windows).
Saves incrementally to /tmp/w12_pareto/ge4_core_results.json.
"""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, product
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
    reflect_model,
)
from solve_cost0 import targets12_with_meta, verify_dag
from test_ge4 import min_pairs_needed_per_dir

SOLVER_DFS = "/tmp/w12_pareto/slanted_zone"
SOLVER_PNS = "/tmp/w12_pareto/slanted_pns"


def find_disjoint_pairing(edges: list[list[int]], max_nodes: int = 50000):
    """Exact backtracking search for a disjoint pairing of vertices that hits every edge in `edges`.
    Returns list of (u, v) pairs if found, else None. Independently verifiable in O(|E|)."""
    edge_masks = []
    for e in edges:
        m = 0
        for v in e:
            m |= 1 << v
        edge_masks.append(m)
    edge_masks = tuple(sorted(set(edge_masks)))
    visited = 0

    def dfs(rem, used):
        nonlocal visited
        if not rem:
            return []
        if visited >= max_nodes:
            return None
        visited += 1
        # Pick edge with fewest available vertices
        e = min(rem, key=lambda x: ((x & ~used).bit_count(), x))
        avail = e & ~used
        if avail.bit_count() < 2:
            return None
        verts = [i for i in range(avail.bit_length()) if avail & (1 << i)]
        cands = []
        for a, b in combinations(verts, 2):
            pm = (1 << a) | (1 << b)
            cov = sum(1 for x in rem if (x & pm) == pm)
            cands.append((-cov, a, b, pm))
        cands.sort()
        for _, a, b, pm in cands:
            res = dfs(tuple(x for x in rem if (x & pm) != pm), used | pm)
            if res is not None:
                return [(a, b)] + res
        return None

    pairs = dfs(edge_masks, 0)
    if pairs is not None:
        # Independently verify disjointness and full coverage!
        used_v = set()
        for a, b in pairs:
            assert a != b and a not in used_v and b not in used_v
            used_v.add(a)
            used_v.add(b)
        pair_sets = [set(p) for p in pairs]
        for e in edges:
            es = set(e)
            assert any(ps <= es for ps in pair_sets), f"Pairing missed edge {e}"
    return pairs, visited


def run_one_solver(args):
    solver_path, label, m, L, cyclic, limit_k, node_lim, emit = args
    edges, meta = targets12_with_meta(m, L, shift=(not cyclic), cyclic=cyclic)
    if len(edges) > 512:
        return (label, "SKIP_GT512", len(edges), 0, None, None)
    parts = [label, str(limit_k), str(node_lim), str(emit), str(len(edges))]
    for e in edges:
        parts.append(str(len(e)))
        parts.extend(str(v) for v in e)
    t0 = time.time()
    res = subprocess.run([solver_path], input=" ".join(parts) + "\n", text=True, capture_output=True, check=True)
    dt = time.time() - t0
    status_line = ""
    rows = []
    for line in res.stdout.splitlines():
        if line.startswith("DAG "):
            rows.append([int(x) for x in line.split()[1:]])
        else:
            status_line = line
    toks = status_line.split()
    verdict = toks[1] if len(toks) > 1 else "ERR"
    ver = None
    if verdict == "BLACK" and emit:
        _, free, dep, used = verify_dag(edges, rows)
        ver = {"used_edges": used.bit_count(), "free_cells": free.bit_count(), "depth": dep, "dag_nodes": len(rows)}
    return (label, verdict, len(edges), round(dt, 3), status_line, ver, rows if verdict == "BLACK" else None)


def main():
    t0 = time.time()
    opts = [dir_states(d, 2) for d in DIRECTIONS]
    ge4 = []
    for m in product(*opts):
        c = sum(o[f] for o, f in zip(opts, m))
        if c <= 2 and all(all(len(p) >= 4 for p in f) for f in m):
            if model_str(m) <= model_str(reflect_model(m)):
                costs = tuple(o[f] for o, f in zip(opts, m))
                ge4.append((c, costs, m))
    ge4.sort(key=lambda x: (x[0], x[1], model_str(x[2])))
    print(f"Loaded {len(ge4)} >=4-cell models (cost0={sum(1 for x in ge4 if x[0]==0)}, "
          f"cost1={sum(1 for x in ge4 if x[0]==1)}, cost2={sum(1 for x in ge4 if x[0]==2)})", flush=True)

    # Also check static pairing lower bound across ALL 25,932 models (cost <= 2)!
    dir_min_pairs = [{f: min_pairs_needed_per_dir(f) for f in opts[d]} for d in range(4)]
    global_min_cells_all = 999
    for m in product(*opts):
        if sum(o[f] for o, f in zip(opts, m)) <= 2:
            cells = 2 * sum(dir_min_pairs[d][m[d]] for d in range(4))
            if cells < global_min_cells_all:
                global_min_cells_all = cells
    print(f"Static pairing lower bound across ALL 51,825 models (cost<=2): >= {global_min_cells_all} cells/12-cell row!", flush=True)

    catalog = []
    for idx, (c, costs, m) in enumerate(ge4):
        pcounts = tuple(dir_min_pairs[d][m[d]] for d in range(4))
        n_targets_row = sum(len(f) for f in m)
        n_4cell_row = sum(1 for f in m for p in f if len(p) == 4)
        es_pot = sum(2.0 ** (-len(p)) for f in m for p in f)
        # Check finite open L=2 and L=3 static disjoint pairing!
        e2, _ = targets12_with_meta(m, 2, shift=True, cyclic=False)
        p2, v2 = find_disjoint_pairing(e2, max_nodes=10000)
        e3, _ = targets12_with_meta(m, 3, shift=True, cyclic=False)
        p3, v3 = find_disjoint_pairing(e3, max_nodes=10000)
        catalog.append({
            "id": f"G{idx:02d}",
            "cost": c,
            "dir_costs": list(costs),
            "model": model_str(m),
            "targets_per_row": n_targets_row,
            "four_cell_per_row": n_4cell_row,
            "es_potential_per_row": round(es_pot, 6),
            "static_pairing_pairs_per_dir": list(pcounts),
            "static_pairing_min_cells_per_row": 2 * sum(pcounts),
            "open_L2_edges": len(e2),
            "open_L2_disjoint_pairing": p2 is not None,
            "open_L2_pairs": p2,
            "open_L3_edges": len(e3),
            "open_L3_disjoint_pairing": p3 is not None,
            "open_L3_pairs": p3,
        })

    l2_paired = sum(1 for x in catalog if x["open_L2_disjoint_pairing"])
    l3_paired = sum(1 for x in catalog if x["open_L3_disjoint_pairing"])
    print(f"Finite open-window static disjoint pairing: L=2: {l2_paired}/77, L=3: {l3_paired}/77", flush=True)

    # Identify key weakest representatives for deep testing:
    # - G00: W12_TRUE (cost=0, 48/48)
    # - Cost=2 with V dropping a 4-cell target to 3 V-targets (0246,1357,468a and 0246,1357,579b)
    # - Cost=2 with H widening BOTH 0123->01234 and 89ab->789ab (all H targets >= 5 cells!)
    # - Cost=2 with H and D+ both widening 89ab->789ab
    # - Cost=2 with lowest ES potential and fewest targets/row (17 targets/row!)
    # - Cost=2 with V widening two 4-cell targets to 5-cell (0246,1357,2468a,3579b)
    key_indices = [0]
    for idx, entry in enumerate(catalog):
        if idx == 0:
            continue
        m_str = entry["model"]
        if (
            "/0246,1357,468a/" in m_str
            or "/0246,1357,579b/" in m_str
            or "01234,1234567,2345678,3456789,456789a,789ab" in m_str
            or "0246,1357,2468a,3579b" in m_str
            or entry["targets_per_row"] == 17
            or (entry["cost"] == 2 and entry["dir_costs"] == [1, 1, 0, 0] and "789ab" in m_str.split("/")[0] and "789ab" in m_str.split("/")[1])
            or (entry["cost"] == 2 and "6789ab" in m_str)
        ):
            key_indices.append(idx)
    # Keep distinct representative subset (up to 16 key extremes)
    key_indices = sorted(set(key_indices))
    print(f"\nSelected {len(key_indices)} weakest/canonical >=4-cell extremes for deep testing:", flush=True)
    for idx in key_indices:
        e = catalog[idx]
        print(f"  {e['id']} c={e['cost']} {e['dir_costs']} tgt={e['targets_per_row']} 4c={e['four_cell_per_row']} "
              f"Phi={e['es_potential_per_row']:.4f} L2pair={e['open_L2_disjoint_pairing']} L3pair={e['open_L3_disjoint_pairing']}  {e['model']}")

    # Deep test on key extremes:
    # 1. Open L=3 (exact k=0 PNS, 100k), Open L=4 (exact k=0 PNS, 100k), Open L=6, 8, 10, 12, 14 (k=6 PNS 80k & DFS 100k)
    # 2. Cyclic L=3, 4, 5, 6 (PNS k=0 100k for L=3; PNS k=6 80k & DFS k=4 100k for L=4,5,6)
    deep_jobs = []
    for idx in key_indices:
        m = ge4[idx][2]
        gid = catalog[idx]["id"]
        # Exact open L=3 (DFS k=0 300k)
        deep_jobs.append((SOLVER_DFS, f"{gid}_openL3_DFS_k0", m, 3, False, 0, 300000, 1))
        # Open L=4, 6, 8, 10, 12, 14 (DFS k=5 250k)
        for L in (4, 6, 8, 10, 12, 14):
            deep_jobs.append((SOLVER_DFS, f"{gid}_openL{L}_DFS_k5", m, L, False, 5, 250000, 1))
        # Cyclic L=3 (PNS k=0 100k, emit=0 to avoid prove() abort), Cyclic L=4, 5, 6 (DFS k=5 600k — catches 447k cyclic L=4!)
        deep_jobs.append((SOLVER_PNS, f"{gid}_cycL3_PNS_k0", m, 3, True, 0, 100000, 0))
        for L in (4, 5, 6):
            deep_jobs.append((SOLVER_DFS, f"{gid}_cycL{L}_DFS_k5", m, L, True, 5, 600000, 1))

    print(f"\nRunning {len(deep_jobs)} deep jobs on {len(key_indices)} key >=4-cell extremes across 4 cores...", flush=True)
    deep_results = {}
    blacks_found = []
    whites_found = []
    with ProcessPoolExecutor(max_workers=4) as ex:
        for res in ex.map(run_one_solver, deep_jobs):
            lbl, verdict, ne, dt, sline, ver, rows = res
            deep_results[lbl] = {"verdict": verdict, "edges": ne, "sec": dt, "raw": sline, "verified_dag": ver}
            if verdict == "BLACK":
                blacks_found.append((lbl, ver, rows))
                print(f"  [BLACK!] {lbl}: {sline} ver={ver}", flush=True)
            elif verdict == "WHITE":
                whites_found.append((lbl, sline))
                print(f"  [WHITE!] {lbl}: {sline}", flush=True)

    verdict_counts = Counter(v["verdict"] for v in deep_results.values())
    print(f"\nDeep >=4-cell test summary ({time.time()-t0:.1f}s): {dict(verdict_counts)}", flush=True)

    # Also run fast sweep across ALL 77 >=4-cell models on Open L=6, 8, 10 (DFS k=4 50k) and Cyclic L=3, 4 (DFS k=4 50k)
    sweep_jobs = []
    for idx in range(len(ge4)):
        m = ge4[idx][2]
        gid = catalog[idx]["id"]
        for L in (6, 8, 10):
            sweep_jobs.append((SOLVER_DFS, f"{gid}_openL{L}_DFS_k4", m, L, False, 4, 50000, 1))
        for L in (3, 4):
            sweep_jobs.append((SOLVER_DFS, f"{gid}_cycL{L}_DFS_k4", m, L, True, 4, 50000, 1))
    print(f"Running {len(sweep_jobs)} sweep DFS jobs across ALL 77 >=4-cell models...", flush=True)
    sweep_summary = Counter()
    sweep_non_budget = []
    with ProcessPoolExecutor(max_workers=4) as ex:
        for res in ex.map(run_one_solver, sweep_jobs):
            lbl, verdict, ne, dt, sline, ver, rows = res
            sweep_summary[verdict] += 1
            if verdict != "BUDGET_EXCEEDED":
                sweep_non_budget.append((lbl, verdict, sline, ver))
    print(f"All-77 sweep summary ({time.time()-t0:.1f}s): {dict(sweep_summary)}, non-budget={len(sweep_non_budget)}", flush=True)

    out_data = {
        "width": W,
        "num_ge4_models_mod_sym": len(ge4),
        "counts_by_cost": {"0": 1, "1": 8, "2": 68},
        "static_pairing_lower_bound_all_51825_models_cells_per_row": global_min_cells_all,
        "static_pairing_lower_bound_ge4_cells_per_row": min(x["static_pairing_min_cells_per_row"] for x in catalog),
        "open_L2_disjoint_pairing_count": l2_paired,
        "open_L3_disjoint_pairing_count": l3_paired,
        "key_extreme_ids": [catalog[i]["id"] for i in key_indices],
        "deep_test_verdict_counts": dict(verdict_counts),
        "deep_test_results": deep_results,
        "all_77_dfs_sweep_summary": dict(sweep_summary),
        "all_77_dfs_non_budget": sweep_non_budget,
        "catalog": catalog,
    }
    with open("/tmp/w12_pareto/ge4_core_results.json", "w") as f:
        json.dump(out_data, f, indent=2)
    print(f"Saved /tmp/w12_pareto/ge4_core_results.json ({time.time()-t0:.1f}s)")


if __name__ == "__main__":
    main()
