"""Check exact >=4-cell orbit coverage and test pure >=4-cell hard blocks across L=2..12."""
import subprocess
from collections import defaultdict
from cegar_p1 import get_all_orbits, PersistentSolver

solver = PersistentSolver()

for L in [2, 3, 4, 5, 6, 7, 8, 9, 10, 12]:
    orbits = get_all_orbits(L)
    ge4 = []
    lt4 = []
    for o in orbits:
        big = [p for p in o["pieces"] if len(p[2]) >= 4]
        if big:
            ge4.append((o, big))
        else:
            lt4.append(o)
    cov = len(ge4)
    tot = len(orbits)
    thresh = 15 * tot // 16
    # Build minimal hard set if each ge4 orbit picks its LARGEST piece
    # (Wait: if there are multiple >=4 pieces, e.g., a 4-cell piece that is a subset of a 5-cell piece,
    #  we should see how many minimal edges we get if we take ALL largest pieces, or W12_TRUE internal!)
    raw_H = set()
    for o, big in ge4:
        # Pick largest piece (break ties deterministically)
        best = max(big, key=lambda p: (len(p[2]), p[0] == (0, 0), -p[1]))
        raw_H.add(best[1])
    raw_H = sorted(raw_H, key=lambda m: (m.bit_count(), m))
    H_min = []
    for h in raw_H:
        if not any((prev & h) == prev for prev in H_min):
            H_min.append(h)

    v, nodes, _, _ = solver.query_with_dag(12 * L, H_min, [], limit_k=0, node_limit=300000, emit_proof=0)
    v_k8 = ""
    if v == "BUDGET_EXCEEDED":
        v2, n2, _, _ = solver.query_with_dag(12 * L, H_min, [], limit_k=8, node_limit=300000, emit_proof=0)
        v_k8 = f" (k8: {v2} {n2}n)"
    print(f"L={L:2d} (N={12*L:3d}): ge4={cov:3d}/{tot:3d} ({cov/tot:.5f}, >15/16 needs >{thresh:3d}, lt4={len(lt4):2d}) |H_max|={len(H_min):3d} -> {v} {nodes}n{v_k8}", flush=True)

solver.close()
