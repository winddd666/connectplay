#!/usr/bin/env python3
r"""Independent zero-trust pure-Python verifier for Track 51 Batch-AND + Symmetry policies.

Verifies every mathematical precondition for:
  - paving, es_leaf, es_white_leaf, split, partial_pair, eager_2line, cut_vertex, bridge_edge
  - perm: bijection map on 0..n_cells-1, child solves reduce_antichain(map(state))
  - internal:
      * replies: single Black move b -> (w, child) or (-1, es_white_leaf)
      * batches: Batch-AND Subsumption Lemma!
          For each batch {"blacks": B, "white": w, "child": cid}:
            1. B is nonempty, distinct ints in [0, n_cells)
            2. 0 <= w < n_cells and w NOT in B
            3. For every edge e in state:
                 - for every b in B, e & ~(1<<b) != 0 (Black cannot win in 1 move)
                 - if (e & (1<<w)) == 0, then (e & ~B_mask).bit_count() >= 2
            4. nxt = reduce_antichain([e & ~B_mask for e in state if not (e & (1<<w))]) is not None
            5. Recursively verify dfs(cid, nxt, depth + 1)
      * Coverage: every active vertex b in V(state) MUST be covered by replies or some batch!

Also includes --self-test to run 3 adversarial tamper negative tests and confirm 3/3 CAUGHT.
"""
import argparse
import copy
import json
import sys


def reduce_antichain(edges):
    if not edges:
        return ()
    s = sorted(set(edges), key=lambda x: (x.bit_count(), x))
    if s[0].bit_count() <= 1:
        return None
    out = []
    for x in s:
        if not any((x & y) == y for y in out):
            out.append(x)
    return tuple(out)


def split_components(edges):
    m = len(edges)
    if m <= 1:
        return [tuple(edges)] if m == 1 else []
    vis = [False] * m
    comps = []
    for i in range(m):
        if vis[i]:
            continue
        vis[i] = True
        comp = [edges[i]]
        mask = edges[i]
        grew = True
        while grew:
            grew = False
            for j in range(m):
                if not vis[j] and (edges[j] & mask):
                    vis[j] = True
                    mask |= edges[j]
                    comp.append(edges[j])
                    grew = True
        comp.sort(key=lambda x: (x.bit_count(), x))
        comps.append(tuple(comp))
    comps.sort(key=lambda c: (len(c), c[0]))
    return comps


def es_exact_lt_half(edges):
    SHIFT = 64
    total = 0
    for e in edges:
        c = e.bit_count()
        if c <= 1:
            return False
        if c <= SHIFT:
            total += 1 << (SHIFT - c)
    return total < (1 << (SHIFT - 1))


def es_exact_lt_one(edges):
    SHIFT = 64
    total = 0
    for e in edges:
        c = e.bit_count()
        if c == 0:
            return False
        if c <= SHIFT:
            total += 1 << (SHIFT - c)
    return total < (1 << SHIFT)


def apply_perm_mask(mask, pmap):
    res = 0
    tmp = mask
    while tmp:
        lsb = tmp & -tmp
        v = lsb.bit_length() - 1
        tmp ^= lsb
        res |= 1 << pmap[v]
    return res


def verify_policy_data(data):
    sys.setrecursionlimit(max(20000, sys.getrecursionlimit()))
    n_cells = data["n_cells"]
    raw_duties = data["duties"]
    root_id = data["root"]
    nodes = data["nodes"]

    init_state = reduce_antichain(raw_duties)
    assert init_state is not None, "Initial duties contain size <= 1!"

    visited = set()
    counts = {
        "paving": 0,
        "es_leaf": 0,
        "es_white_leaf": 0,
        "split": 0,
        "partial_pair": 0,
        "eager_2line": 0,
        "cut_vertex": 0,
        "bridge_edge": 0,
        "perm": 0,
        "internal": 0,
        "batches": 0,
        "batch_blacks": 0,
    }
    total_edges = 0
    max_depth = 0

    def dfs(nid, state, depth):
        nonlocal total_edges, max_depth
        if depth > max_depth:
            max_depth = depth
        key = (nid, state)
        if key in visited:
            return
        visited.add(key)

        assert 0 <= nid < len(nodes), f"Invalid node id {nid}"
        node = nodes[nid]
        kind = node["kind"]
        counts[kind] = counts.get(kind, 0) + 1

        if kind == "paving":
            pairs = node["pairs"]
            used = 0
            pair_masks = []
            for u, v in pairs:
                assert 0 <= u < n_cells and 0 <= v < n_cells and u != v, f"Invalid pair {(u, v)}"
                pm = (1 << u) | (1 << v)
                assert (used & pm) == 0, f"Overlapping pairs in paving node {nid}"
                used |= pm
                pair_masks.append(pm)
            for e in state:
                assert e.bit_count() >= 2, f"Paving leaf duty size < 2: {e}"
                assert any((e & pm) == pm for pm in pair_masks), f"Duty {e} not covered by pairs {pairs}"
            return

        if kind == "es_leaf":
            assert es_exact_lt_half(state), f"ES leaf violated at node {nid}: ES >= 0.5!"
            return

        if kind == "split":
            comps = split_components(state)
            children = node["children"]
            assert len(comps) == len(children) and len(comps) >= 2
            union_used = 0
            for c in comps:
                cm = 0
                for e in c:
                    cm |= e
                assert (union_used & cm) == 0, "Split components not vertex-disjoint!"
                union_used |= cm
            for c, cid in zip(comps, children):
                dfs(cid, c, depth)
            return

        if kind == "partial_pair":
            pairs = node["pairs"]
            assert len(pairs) >= 1, f"Empty partial_pair at node {nid}"
            used = 0
            pair_masks = []
            for u, v in pairs:
                assert 0 <= u < n_cells and 0 <= v < n_cells and u != v
                pm = (1 << u) | (1 << v)
                assert (used & pm) == 0, f"Overlapping pairs in partial_pair node {nid}"
                used |= pm
                pair_masks.append(pm)
            rem = []
            for e in state:
                if e & used:
                    assert any((e & pm) == pm for pm in pair_masks), (
                        f"Partial pair soundness violation at node {nid}: edge {e}"
                    )
                else:
                    rem.append(e)
            rem_t = reduce_antichain(rem)
            assert rem_t is not None
            dfs(node["child"], rem_t, depth)
            return

        if kind == "eager_2line":
            sw = node["s_white"]
            sb = node["s_black"]
            assert 0 <= sw < n_cells and 0 <= sb < n_cells and sw != sb
            line = (1 << sw) | (1 << sb)
            assert line in state, f"Eager 2-line {line} not in state at node {nid}"
            sw_bit = 1 << sw
            sb_bit = 1 << sb
            nxt = []
            for e in state:
                if e == line:
                    continue
                assert (e & sw_bit) == 0, f"Eager 2-line violation at node {nid}: s_white={sw} in {e}"
                ne = e & ~sb_bit
                assert ne.bit_count() >= 2, f"Eager 2-line created size < 2 edge at node {nid}"
                nxt.append(ne)
            nxt_t = reduce_antichain(nxt)
            assert nxt_t is not None
            dfs(node["child"], nxt_t, depth + 1)
            return

        if kind == "cut_vertex":
            v = node["v"]
            assert 0 <= v < n_cells
            vm = 1 << v
            norm_set = set(node["normal_edges"])
            state_set = set(state)
            assert norm_set.issubset(state_set) and 1 <= len(norm_set) < len(state_set), (
                f"Cut vertex invalid edge partition at node {nid}"
            )
            e_norm = tuple(sorted(norm_set, key=lambda x: (x.bit_count(), x)))
            e_str_raw = [e for e in state if e not in norm_set]
            v_norm = 0
            for e in e_norm:
                v_norm |= e
            v_str = 0
            for e in e_str_raw:
                v_str |= e
            assert (v_norm & v_str) == vm, (
                f"Cut vertex violation at node {nid}: V(E_norm) & V(E_str) = {v_norm & v_str} != {vm}"
            )
            e_str = reduce_antichain([e & ~vm for e in e_str_raw])
            assert e_str is not None, f"Cut vertex strong side has size<=1 edge at node {nid}"
            dfs(node["child_normal"], e_norm, depth)
            dfs(node["child_strong"], e_str, depth)
            return

        if kind == "bridge_edge":
            be = node["edge"]
            v1 = node["v_with_edge"]
            assert be in state, f"Bridge edge {be} not in state at node {nid}"
            e1_0 = []
            e2_0 = []
            v2_used = 0
            for e in state:
                if e == be:
                    continue
                if (e & v1) == e:
                    e1_0.append(e)
                else:
                    assert (e & v1) == 0, f"Bridge edge violation at node {nid}: edge {e} crosses v_with_edge!"
                    e2_0.append(e)
                    v2_used |= e
            assert len(e1_0) >= 1 and len(e2_0) >= 1, f"Bridge edge trivial split at node {nid}"
            assert (v1 & v2_used) == 0, f"Bridge edge vertex sets overlap at node {nid}"
            b1 = be & v1
            assert b1.bit_count() >= 2, f"Bridge piece on side 1 has size < 2 at node {nid}"
            e1_full = reduce_antichain(e1_0 + [b1])
            e2_t = reduce_antichain(e2_0)
            assert e1_full is not None and e2_t is not None
            dfs(node["child_with_edge"], e1_full, depth)
            dfs(node["child_without_edge"], e2_t, depth)
            return

        if kind == "perm":
            pmap = node["map"]
            assert len(pmap) == n_cells, f"Perm map length mismatch at node {nid}"
            assert sorted(pmap) == list(range(n_cells)), f"Perm map is not a bijection at node {nid}"
            mapped = reduce_antichain([apply_perm_mask(e, pmap) for e in state])
            assert mapped is not None, f"Perm mapped state invalid at node {nid}"
            dfs(node["child"], mapped, depth)
            return

        assert kind == "internal", f"Unknown node kind: {kind}"
        replies = node.get("replies", {})
        batches = node.get("batches", [])

        uni = 0
        for e in state:
            uni |= e
        covered = 0

        # 1. Verify all Batch-AND entries
        for idx_b, batch in enumerate(batches):
            blacks = batch["blacks"]
            wi = batch["white"]
            cid = batch["child"]
            assert isinstance(blacks, list) and len(blacks) >= 1, f"Empty batch {idx_b} at node {nid}"
            assert 0 <= wi < n_cells, f"Invalid White reply {wi} in batch {idx_b} at node {nid}"
            b_mask = 0
            for bi in blacks:
                assert 0 <= bi < n_cells, f"Invalid Black cell {bi} in batch {idx_b} at node {nid}"
                assert bi != wi, f"SOUNDNESS VIOLATION: white {wi} is inside batch blacks {blacks} at node {nid}!"
                bit = 1 << bi
                assert (b_mask & bit) == 0, f"Duplicate Black cell {bi} in batch {idx_b} at node {nid}"
                b_mask |= bit
            wy = 1 << wi
            after_B = []
            for e in state:
                # Check Black cannot win in 1 move with any b in B (implied by |e|>=2, double check)
                assert e.bit_count() >= 2, f"Live edge size < 2 at node {nid}"
                if not (e & wy):
                    ne = e & ~b_mask
                    assert ne.bit_count() >= 2, (
                        f"Batch-AND violation at node {nid} batch {idx_b}: edge {e} reduced to size < 2 by B={blacks}, w={wi}"
                    )
                    after_B.append(ne)
            nxt = reduce_antichain(after_B)
            assert nxt is not None, f"Batch-AND reduced state invalid at node {nid} batch {idx_b}"
            counts["batches"] += 1
            counts["batch_blacks"] += len(blacks)
            total_edges += 1
            dfs(cid, nxt, depth + 1)
            covered |= b_mask

        # 2. Verify all individual replies
        for s_bi, pair_wc in replies.items():
            bi = int(s_bi)
            assert 0 <= bi < n_cells, f"Invalid Black move {bi} at node {nid}"
            wi, cid = pair_wc
            bx = 1 << bi
            if wi == -1:
                assert nodes[cid]["kind"] == "es_white_leaf", f"Expected es_white_leaf for w=-1 at node {nid}"
                after_b = [e & ~bx for e in state]
                assert all(ne != 0 for ne in after_b), f"Black completed duty with move {bi}"
                assert es_exact_lt_one(after_b), f"ES_white_leaf violated at node {nid}, b={bi}: ES >= 1.0!"
                counts["es_white_leaf"] += 1
                total_edges += 1
                covered |= bx
                continue
            assert 0 <= wi < n_cells and wi != bi, f"Invalid White reply {wi} for Black {bi} at node {nid}"
            wy = 1 << wi
            after_b = []
            for e in state:
                ne = e & ~bx
                assert ne != 0, f"Black completed duty {e} with move {bi}"
                if not (ne & wy):
                    assert ne.bit_count() >= 2, f"Unblocked size-1 threat after b={bi}, w={wi} at node {nid}"
                    after_b.append(ne)
            nxt = reduce_antichain(after_b)
            assert nxt is not None
            total_edges += 1
            dfs(cid, nxt, depth + 1)
            covered |= bx

        # 3. Verify 100% coverage of all active Black vertices
        missing = uni & ~covered
        assert missing == 0, f"Missing active Black moves (mask={missing}) in node {nid}!"

    dfs(root_id, init_state, 0)
    return {
        "n_cells": n_cells,
        "num_duties": len(init_state),
        "visited_states": len(visited),
        "counts": counts,
        "verified_edges": total_edges,
        "max_depth": max_depth,
    }


def verify_policy_json(path):
    with open(path, "r") as f:
        data = json.load(f)
    return verify_policy_data(data)


def run_adversarial_self_tests(path):
    """Run 3 adversarial tamper tests on a valid policy JSON containing batches."""
    with open(path, "r") as f:
        base = json.load(f)

    # First confirm clean passes
    res = verify_policy_data(base)
    assert res["counts"]["batches"] >= 1, "Self-test requires a policy with at least 1 batch!"

    # Locate an internal node that has at least one batch
    target_nid = None
    for idx, node in enumerate(base["nodes"]):
        if node["kind"] == "internal" and node.get("batches"):
            target_nid = idx
            break
    assert target_nid is not None

    caught = 0
    tests = []

    # Tamper 1: Put white reply w inside batch blacks B (violates w not in B)
    d1 = copy.deepcopy(base)
    b0 = d1["nodes"][target_nid]["batches"][0]
    b0["blacks"].append(b0["white"])
    tests.append(("T1_white_inside_batch_B", d1))

    # Tamper 2: Drop one active Black cell from coverage (remove from batch and replies)
    d2 = copy.deepcopy(base)
    b0 = d2["nodes"][target_nid]["batches"][0]
    dropped = b0["blacks"].pop()
    d2["nodes"][target_nid]["replies"].pop(str(dropped), None)
    if not b0["blacks"]:
        d2["nodes"][target_nid]["batches"].pop(0)
    tests.append(("T2_missing_active_black_cell", d2))

    # Tamper 3: Corrupt batch by adding a dangerous extra Black cell into B so child becomes invalid
    d3 = copy.deepcopy(base)
    b0 = d3["nodes"][target_nid]["batches"][0]
    # Add all other active cells (except w) to B to break child or create size<2 edge
    w0 = b0["white"]
    extra = [c for c in range(d3["n_cells"]) if c != w0 and c not in b0["blacks"]]
    b0["blacks"].extend(extra[:4])
    tests.append(("T3_corrupted_batch_invalidates_child", d3))

    for name, tampered in tests:
        try:
            verify_policy_data(tampered)
            print(f"  [FAIL] {name}: NOT CAUGHT!")
        except AssertionError as e:
            caught += 1
            print(f"  [CAUGHT] {name}: {e}")

    print(f"Adversarial self-test result: {caught}/{len(tests)} CAUGHT")
    assert caught == len(tests), f"Expected {len(tests)}/{len(tests)} caught!"
    return caught, len(tests)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("policy_json")
    ap.add_argument("--self-test", action="store_true", help="Run 3 adversarial tamper tests")
    args = ap.parse_args()
    res = verify_policy_json(args.policy_json)
    print(f"[PASS] Zero-trust verified: {args.policy_json}")
    print(f"       n_cells={res['n_cells']}, duties={res['num_duties']}, "
          f"visited={res['visited_states']}, edges={res['verified_edges']}, "
          f"max_depth={res['max_depth']}, counts={res['counts']}")
    if args.self_test:
        run_adversarial_self_tests(args.policy_json)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled!")
    main()
