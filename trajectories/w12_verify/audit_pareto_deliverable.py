"""Independent Zero-Trust Audit of @pareto-relax deliverables in /tmp/w12_pareto/.

Imports ZERO code from /tmp/w12_pareto/. Uses only /tmp/w12_verify/ modules.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from itertools import product

sys.path.insert(0, "/tmp/w12_verify")
from verify_black import (
    audit_open_strip_black_dag,
    build_strip_edges,
    mask_to_vertices,
    vertex_to_xy,
)
from verify_white import verify_pairing_leaf
from w12_pareto_ref import (
    DIRECTIONS,
    DIR_NAMES,
    dir_frontier,
    label_model,
    reflect_family,
    reflect_model,
    weaker,
)


def parse_hex_pattern(s: str) -> frozenset[int]:
    return frozenset(int(ch, 16) for ch in s)


def parse_model_str(s: str) -> tuple[frozenset[frozenset[int]], ...]:
    parts = s.split("/")
    assert len(parts) == 4, f"expected 4 dir parts: {s}"
    out = []
    for p in parts:
        if not p:
            out.append(frozenset())
        else:
            out.append(frozenset(parse_hex_pattern(tok) for tok in p.split(",")))
    return tuple(out)


def min_pairs_per_row_1d(family: frozenset[frozenset[int]]) -> int:
    """Exact minimum number of disjoint pairs per row (along a single direction) needed
    to hit every target in `family` (every translate along the strip has identical 1D residue sets
    in a single direction's coset — WAIT: check whether pairs in a single direction can share
    across different rows!).

    Let's be 100% mathematically rigorous!
    In one direction d = (dx, dy), consider all lines parallel to d in S_0 = {0 <= x - 2y <= 11}.
    The strip S_0 partitions into disjoint parallel lines along d!
    Wait: EVERY target T in `family` (at every row y) lies completely on ONE such parallel line!
    Wait: check that! Along direction d:
      - H = (1, 0): each horizontal line y = const intersects S_0 in 12 consecutive cells r = 0..11!
        All H-targets at row y lie on THAT SINGLE horizontal line y! Different y are completely DISJOINT!
      - D+ = (-1, -1): x - y = const -> r = x - 2y = (x-y) - y decreases by 1 per step, so as we move
        along D+, x - y is constant and r sweeps 0..11 ONCE! Different D+ lines are completely DISJOINT!
      - V = (0, -1): x = const -> r = x - 2y sweeps either even {0,2,4,6,8,10} or odd {1,3,5,7,9,11} ONCE!
        Different V lines are completely DISJOINT!
      - D- = (1, -1): x + y = const -> r = x - 2y = (x+y) - 3y sweeps {0,3,6,9}, {1,4,7,10}, or {2,5,8,11} ONCE!
        Different D- lines are completely DISJOINT!

    BINGO!! In ALL FOUR directions, the parallel lines in S_0 partition S_0 into DISJOINT 1D segments
    (one per (2,1)-row for H and D+; two per row for V; three per row for D-)!
    AND any pair {u, v} along direction d lies on a SINGLE such 1D line and can ONLY cover targets
    on THAT SAME 1D line (i.e. that SAME (2,1)-row)!
    Therefore, on each (2,1)-row, the minimum number of disjoint pairs in direction d required to cover
    all targets in `family` is EXACTLY the hitting-pair number of `family` on {0..11}:
    minimum k such that there exist k pairwise-disjoint 2-element subsets p_1,...,p_k of {0..11}
    (each lying on a single 1D line of direction d — wait: for V, both vertices of a pair must have
    the same parity; for D-, same mod 3!) covering every target T in `family`!
    Wait: a pair {a, b} covers a target T iff {a, b} subset T, which AUTOMATICALLY guarantees a and b
    lie on the same 1D line of direction d!
    """
    if not family:
        return 0
    targets = [sum(1 << r for r in p) for p in family]
    # All candidate pairs that are subsets of at least one target
    pair_cov: dict[int, int] = {}
    for ti, tm in enumerate(targets):
        vs = mask_to_vertices(tm)
        for i in range(len(vs)):
            for j in range(i + 1, len(vs)):
                pm = (1 << vs[i]) | (1 << vs[j])
                pair_cov[pm] = pair_cov.get(pm, 0) | (1 << ti)
    full = (1 << len(targets)) - 1
    # Exact BFS/branch-and-bound for minimum number of disjoint pairs covering `full`
    # Since <= 6 pairs max on 12 vertices, DFS iterative deepening is instant!
    pairs_list = sorted(pair_cov.items(), key=lambda kv: -kv[1].bit_count())

    def can_cover(cov: int, used: int, rem_k: int) -> bool:
        if cov == full:
            return True
        if rem_k == 0:
            return False
        # Pick first uncovered target
        unc = full ^ cov
        first_t = (unc & -unc).bit_length() - 1
        tbit = 1 << first_t
        for pm, pcov in pairs_list:
            if (pcov & tbit) and not (pm & used):
                if can_cover(cov | pcov, used | pm, rem_k - 1):
                    return True
        return False

    for k in range(1, 7):
        if can_cover(0, 0, k):
            return k
    raise RuntimeError("unreachable: >6 pairs on 12 cells")


def main():
    p_cls = json.load(open("/tmp/w12_pareto/pareto_classification.json"))
    p_dag = json.load(open("/tmp/w12_pareto/witness_dags.json"))
    p_ge4 = json.load(open("/tmp/w12_pareto/ge4_core_results.json"))

    # =========================================================================
    # 1. Independently reconstruct W=12 frontiers and check classification counts
    # =========================================================================
    print("[1/5] Auditing exact W=12 per-direction & global Pareto classification...")
    dir_f = [dir_frontier(d, max_skip=2, width=12) for d in DIRECTIONS]
    for name, fr in zip(DIR_NAMES, dir_f, strict=True):
        cnt = Counter(fr.values())
        claimed = p_cls["per_direction_counts"][name]
        assert claimed == {
            "total": len(fr),
            "cost0": cnt[0],
            "cost1": cnt[1],
            "cost2": cnt[2],
        }, f"per-dir mismatch for {name}: {claimed} vs {cnt}"

    all_models: dict[tuple, int] = {}
    for combo in product(*(fr.items() for fr in dir_f)):
        c = sum(cost for _, cost in combo)
        if c <= 2:
            all_models[tuple(f for f, _ in combo)] = c

    canonical_by_cost: dict[int, list[tuple]] = defaultdict(list)
    for m, c in all_models.items():
        if label_model(m) <= label_model(reflect_model(m)):
            canonical_by_cost[c].append(m)

    for c in (0, 1, 2):
        tot_c = sum(1 for v in all_models.values() if v == c)
        mod_c = len(canonical_by_cost[c])
        cl = p_cls["models_by_cost"][str(c)]
        assert cl["total"] == tot_c and cl["mod_sym"] == mod_c, f"cost {c} count mismatch"
    print(
        f"  OK: cost0={len(canonical_by_cost[0])}, cost1={len(canonical_by_cost[1])}, "
        f"cost2={len(canonical_by_cost[2])}, total_canonical={sum(len(v) for v in canonical_by_cost.values())}"
    )

    # =========================================================================
    # 2. Independently verify ALL 176 open-window BLACK witness DAGs
    # =========================================================================
    print("[2/5] Zero-trust audit of all 176 open-window BLACK DAGs...")
    assert p_dag["width"] == 12
    assert p_dag["boundary"] == "open_shift_true"
    witnesses = p_dag["witnesses"]
    assert len(witnesses) == 176 == p_cls["num_minimal_witnesses"]

    verified_submodels = []
    for idx, w in enumerate(witnesses):
        assert w["shift"] is True, f"witness {idx} shift != True"
        assert w["cyclic"] is False, f"witness {idx} cyclic != False (CYCLIC OVERCLAIM!)"
        L = int(w["L"])
        sub_m = parse_model_str(w["sub_model"])
        # Verify sub_patterns matches sub_model
        sub_p = tuple(
            frozenset(parse_hex_pattern(s) for s in dir_list)
            for dir_list in w["sub_patterns"]
        )
        assert sub_p == sub_m, f"witness {idx}: sub_patterns != sub_model"
        # Independently build exact open shift=True edges
        edges = build_strip_edges(sub_m, L, width=12, shift=True, cyclic=False)
        res = audit_open_strip_black_dag(
            edges, w["dag"], length=L, width=12, shift=True, expected_edges=edges
        )
        assert res["verdict"] == "VERIFIED_OPEN_BLACK"
        assert res["refutes_infinite_strip"] is True
        assert res["used_edges"] == w["used_edges"]
        assert res["used_cells"] == w["free_cells"]
        assert res["max_black_moves"] == w["depth"]
        assert res["dag_nodes"] == w["dag_nodes"]
        verified_submodels.append(sub_m)
    print(f"  OK: 176/176 open-window (shift=True, cyclic=False) DAGs passed zero-trust (B,F) + Z^2 rules-v1 audit!")

    # =========================================================================
    # 3. Independently propagate dominance across ALL 25,932 canonical models
    # =========================================================================
    print("[3/5] Independently propagating dominance across all 25,932 canonical models...")
    # A model M is refuted if either M dominates S or reflect(M) dominates S
    # (equivalently M dominates S or M dominates reflect(S)).
    # Precompute for each witness (and its reflection) which per-dir families dominate it!
    witness_variants = []
    for sm in verified_submodels:
        witness_variants.append(sm)
        rsm = reflect_model(sm)
        if rsm != sm:
            witness_variants.append(rsm)

    # For speed: for each dir d, map each unique sub-family appearing in witnesses -> bitmask of witness_variants
    # Actually even faster: for each dir d, for each family f in dir_f[d], compute set/bitmask of
    # witness_variants whose d-th component is weaker than f (i.e. weaker(w[d], f) == True).
    dir_dom_mask = []
    for d in range(4):
        dmap = {}
        # Cache by unique witness pattern-set in dir d
        uniq_w = defaultdict(int)
        for wi, wm in enumerate(witness_variants):
            uniq_w[wm[d]] |= 1 << wi
        for f in dir_f[d]:
            bm = 0
            for wf, wbits in uniq_w.items():
                if weaker(wf, f):
                    bm |= wbits
            dmap[f] = bm
        dir_dom_mask.append(dmap)

    for c in (0, 1, 2):
        ref_by_ml = Counter()
        unref_by_ml = Counter()
        unref_labels = []
        for m in canonical_by_cost[c]:
            hit = (
                dir_dom_mask[0][m[0]]
                & dir_dom_mask[1][m[1]]
                & dir_dom_mask[2][m[2]]
                & dir_dom_mask[3][m[3]]
            )
            ml = min(len(p) for fam in m for p in fam)
            if hit:
                ref_by_ml[ml] += 1
            else:
                unref_by_ml[ml] += 1
                if c == 0:
                    unref_labels.append([ml, label_model(m)])
        cl = p_cls["models_by_cost"][str(c)]
        assert sum(ref_by_ml.values()) == cl["refuted_mod_sym"], f"cost {c} refuted mismatch"
        assert sum(unref_by_ml.values()) == cl["unrefuted_mod_sym"], f"cost {c} unrefuted mismatch"
        assert {str(k): v for k, v in ref_by_ml.items()} == cl["refuted_by_min_target_len"]
        assert {str(k): v for k, v in unref_by_ml.items()} == cl["unrefuted_by_min_target_len"]
        if c == 0:
            assert sorted(unref_labels) == sorted(p_cls["unrefuted_cost0_models"])
        print(
            f"  OK cost={c}: refuted={sum(ref_by_ml.values())}/{len(canonical_by_cost[c])} "
            f"ref_ml={dict(sorted(ref_by_ml.items()))} unref_ml={dict(sorted(unref_by_ml.items()))}"
        )

    # =========================================================================
    # 4. Verify static periodic pairing lower bound across ALL 51,825 models
    # =========================================================================
    print("[4/5] Verifying static periodic pairing lower bound across all 51,825 cost<=2 models...")
    dir_min_pairs = [
        {f: min_pairs_per_row_1d(f) for f in fr}
        for fr in dir_f
    ]
    min_cells_all = 999
    min_cells_ge4 = 999
    for m in all_models:
        pairs_total = sum(dir_min_pairs[d][m[d]] for d in range(4))
        cells_total = 2 * pairs_total
        if cells_total < min_cells_all:
            min_cells_all = cells_total
        if all(len(p) >= 4 for fam in m for p in fam):
            if cells_total < min_cells_ge4:
                min_cells_ge4 = cells_total
    assert min_cells_all == p_ge4["static_pairing_lower_bound_all_51825_models_cells_per_row"] == 18
    assert min_cells_ge4 == p_ge4["static_pairing_lower_bound_ge4_cells_per_row"] == 18
    print(f"  OK: exact min static pairing cells/row = {min_cells_all} (> 12 cells/row) across ALL 51,825 models!")

    # =========================================================================
    # 5. Verify ALL 77 >=4-cell core models: 154 L=2/L=3 pairings + L=4 Z3 UNSAT
    # =========================================================================
    print("[5/5] Auditing 77 >=4-cell core models (154 open L=2/3 pairings + Z3 L=4 UNSAT + no false WHITE)...")
    expected_ge4 = {
        label_model(m): c
        for c in (0, 1, 2)
        for m in canonical_by_cost[c]
        if all(len(p) >= 4 for fam in m for p in fam)
    }
    assert len(expected_ge4) == 77 == p_ge4["num_ge4_models_mod_sym"]
    catalog = p_ge4["catalog"]
    assert len(catalog) == 77
    seen_ge4 = {}

    import z3

    def z3_has_disjoint_pairing(edges: list[int]) -> bool:
        # Each edge must choose one 2-cell pair subset; chosen pairs must be pairwise vertex-disjoint.
        s = z3.Solver()
        v_vars = defaultdict(list)
        pair_vars = {}
        for ei, em in enumerate(edges):
            vs = mask_to_vertices(em)
            ep = []
            for i in range(len(vs)):
                for j in range(i + 1, len(vs)):
                    p = (vs[i], vs[j])
                    if p not in pair_vars:
                        bv = z3.Bool(f"p_{p[0]}_{p[1]}")
                        pair_vars[p] = bv
                        v_vars[p[0]].append(bv)
                        v_vars[p[1]].append(bv)
                    ep.append(pair_vars[p])
            s.add(z3.Or(ep))
        for v, bvs in v_vars.items():
            if len(bvs) > 1:
                s.add(z3.AtMost(*bvs, 1))
        return s.check() == z3.sat

    for entry in catalog:
        mlab = entry["model"]
        assert mlab in expected_ge4 and entry["cost"] == expected_ge4[mlab]
        seen_ge4[mlab] = entry["cost"]
        m = parse_model_str(mlab)

        # Verify L=2 and L=3 explicit pairings on independently built open shift=True edges!
        for L in (2, 3):
            edges = build_strip_edges(m, L, width=12, shift=True, cyclic=False)
            assert len(edges) == entry[f"open_L{L}_edges"], f"{entry['id']} L={L} edge count mismatch"
            assert entry[f"open_L{L}_disjoint_pairing"] is True
            raw_pairs = entry[f"open_L{L}_pairs"]
            pair_masks = []
            for u, v in raw_pairs:
                assert 0 <= u < 12 * L and 0 <= v < 12 * L and u != v
                pair_masks.append((1 << u) | (1 << v))
            assert verify_pairing_leaf(edges, pair_masks), f"{entry['id']} L={L} pairing INVALID!"

        # Independently check open L=4 static disjoint pairing is UNSAT via Z3!
        assert entry["open_L4_disjoint_pairing"] is False
        edges4 = build_strip_edges(m, 4, width=12, shift=True, cyclic=False)
        assert not z3_has_disjoint_pairing(edges4), f"{entry['id']} L=4 actually SAT!!"
        # Note: since open L=4 is a sub-hypergraph of open L=5, L=4 UNSAT automatically implies L=5 UNSAT!
        assert entry["open_L5_disjoint_pairing"] is False

    assert set(seen_ge4.keys()) == set(expected_ge4.keys())

    # Check deep_test_results: verify every claimed WHITE is ONLY on open L=3 (already verified by pairing!)
    # and NO BUDGET_EXCEEDED or UNKNOWN is claimed as WHITE!
    white_claimed = [k for k, v in p_ge4["deep_test_results"].items() if v["verdict"] == "WHITE"]
    for k in white_claimed:
        assert "openL3" in k, f"unexpected WHITE claim outside openL3: {k}"
    print(
        f"  OK: 77/77 >=4-cell models verified! 154/154 L=2,3 pairings valid, 77/77 L=4 Z3 UNSAT (hence L>=4 UNSAT), "
        f"and {len(white_claimed)} WHITE solver verdicts all on open L=3 (backed by explicit pairings)!"
    )
    print("\nALL 5 ZERO-TRUST AUDIT CHECKS PASSED 100% FOR @pareto-relax!")


if __name__ == "__main__":
    main()
