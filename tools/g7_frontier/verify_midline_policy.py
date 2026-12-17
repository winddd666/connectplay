#!/usr/bin/env python3
r"""Independent zero-trust pure-Python verifier for Track 47 Midline Firewall + Multi-Cut-Edge policies.

Verifies every mathematical precondition for all Czifra-2021 nodes PLUS the new Track 47 nodes:
  - firewall_es (Lemma 3):
      Disjoint pairs P = [(u_i, v_i)] with V_P = union(P).
      Drop all edges containing a full pair {u_i, v_i} <= e.
      Shrink every remaining edge e -> e & ~V_P.
      Assert all shrunk edges have size >= 2 and exact sum 2^{-|e'|} < 1/2.
  - firewall_cut (Lemmas 1 & 2):
      Disjoint pairs P (possibly empty) with V_P = union(P).
      v1_mask disjoint from V_P, v1_mask != 0.
      v2_mask = (OR(state)) & ~(V_P | v1_mask) (strictly disjoint from V_P and v1_mask).
      rem_orig = edges in state not containing any full pair in P.
      e1_orig subset of rem_orig, e2_orig = rem_orig \ e1_orig, both non-empty (strict edge count drop).
      For e in e1_orig: |e & v1_mask| >= 2.
      For e in e2_orig: |e & v2_mask| >= 2.
      Recursively verify child1 on reduce_antichain([e & v1_mask for e in e1_orig])
      and child2 on reduce_antichain([e & v2_mask for e in e2_orig]).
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
        "firewall_es": 0,
        "firewall_es_white": 0,
        "split": 0,
        "partial_pair": 0,
        "eager_2line": 0,
        "cut_vertex": 0,
        "bridge_edge": 0,
        "firewall_cut": 0,
        "internal": 0,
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

        if kind == "firewall_es":
            pairs = node["pairs"]
            assert len(pairs) >= 1, f"Empty firewall_es pairs at node {nid}"
            vp = 0
            pair_masks = []
            for u, v in pairs:
                assert 0 <= u < n_cells and 0 <= v < n_cells and u != v, f"Invalid pair {(u, v)}"
                pm = (1 << u) | (1 << v)
                assert (vp & pm) == 0, f"Overlapping pairs in firewall_es node {nid}"
                vp |= pm
                pair_masks.append(pm)
            rem = []
            for e in state:
                if any((e & pm) == pm for pm in pair_masks):
                    continue
                ne = e & ~vp
                assert ne.bit_count() >= 2, f"firewall_es shrunk edge {e} to size {ne.bit_count()} <= 1 at node {nid}!"
                rem.append(ne)
            assert es_exact_lt_half(rem), f"firewall_es ES >= 0.5 after pairing at node {nid}!"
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
                        f"Partial pair soundness violation at node {nid}: edge {e} intersects V(P) "
                        f"but is not covered by any pair in {pairs}!"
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
                assert (e & sw_bit) == 0, (
                    f"Eager 2-line violation at node {nid}: s_white={sw} appears in another edge {e}!"
                )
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
            v1_used = 0
            v2_used = 0
            for e in state:
                if e == be:
                    continue
                if (e & v1) == e:
                    e1_0.append(e)
                    v1_used |= e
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

        if kind == "firewall_cut":
            pairs = node["pairs"]
            v1 = node["v1_mask"]
            e1_orig_list = node["e1_orig"]
            assert isinstance(v1, int) and v1 > 0, f"Invalid v1_mask at firewall_cut node {nid}"
            assert (v1 >> n_cells) == 0, f"v1_mask out of n_cells range at node {nid}"

            vp = 0
            pair_masks = []
            for u, v in pairs:
                assert 0 <= u < n_cells and 0 <= v < n_cells and u != v, f"Invalid pair {(u, v)}"
                pm = (1 << u) | (1 << v)
                assert (vp & pm) == 0, f"Overlapping pairs in firewall_cut node {nid}"
                vp |= pm
                pair_masks.append(pm)

            assert (v1 & vp) == 0, f"firewall_cut v1_mask overlaps V(P) at node {nid}!"

            uni = 0
            for e in state:
                uni |= e
            v2 = uni & ~(vp | v1)
            assert v2 != 0, f"firewall_cut empty v2_mask at node {nid}"
            assert (v1 & v2) == 0 and (v2 & vp) == 0

            rem_orig = [e for e in state if not any((e & pm) == pm for pm in pair_masks)]
            rem_set = set(rem_orig)
            e1_set = set(e1_orig_list)
            assert len(e1_set) == len(e1_orig_list), f"Duplicate edges in e1_orig at node {nid}"
            assert e1_set.issubset(rem_set), f"e1_orig contains non-live/killed edge at node {nid}!"
            assert 1 <= len(e1_set) < len(rem_set), (
                f"firewall_cut trivial edge split ({len(e1_set)} / {len(rem_set)}) at node {nid}"
            )
            e2_orig = [e for e in rem_orig if e not in e1_set]

            e1_sub_raw = []
            for e in e1_orig_list:
                m1 = e & v1
                assert m1.bit_count() >= 2, f"firewall_cut side-1 edge {e} & v1 has size < 2 at node {nid}!"
                e1_sub_raw.append(m1)
            e2_sub_raw = []
            for e in e2_orig:
                m2 = e & v2
                assert m2.bit_count() >= 2, f"firewall_cut side-2 edge {e} & v2 has size < 2 at node {nid}!"
                e2_sub_raw.append(m2)

            e1_t = reduce_antichain(e1_sub_raw)
            e2_t = reduce_antichain(e2_sub_raw)
            assert e1_t is not None and e2_t is not None
            dfs(node["child1"], e1_t, depth)
            dfs(node["child2"], e2_t, depth)
            return

        assert kind == "internal", f"Unknown node kind: {kind}"
        replies = node["replies"]
        uni = 0
        for e in state:
            uni |= e
        tmp = uni
        while tmp:
            lsb = tmp & -tmp
            bi = lsb.bit_length() - 1
            tmp ^= lsb
            s_bi = str(bi)
            assert s_bi in replies, f"Missing Black move {bi} in node {nid}"
            wi, cid = replies[s_bi]
            bx = 1 << bi
            if wi == -1:
                ckind = nodes[cid]["kind"]
                after_b = [e & ~bx for e in state]
                assert all(ne != 0 for ne in after_b), f"Black completed duty with move {bi}"
                if ckind == "es_white_leaf":
                    assert es_exact_lt_one(after_b), f"ES_white_leaf violated at node {nid}, b={bi}: ES >= 1.0!"
                    counts["es_white_leaf"] += 1
                elif ckind == "firewall_es_white":
                    pairs = nodes[cid]["pairs"]
                    assert len(pairs) >= 1, f"Empty firewall_es_white pairs at node {cid}"
                    vp = 0
                    pair_masks = []
                    for u, v in pairs:
                        assert 0 <= u < n_cells and 0 <= v < n_cells and u != v, f"Invalid pair {(u, v)}"
                        assert u != bi and v != bi, f"firewall_es_white pair uses Black cell {bi} at node {cid}!"
                        pm = (1 << u) | (1 << v)
                        assert (vp & pm) == 0, f"Overlapping pairs in firewall_es_white node {cid}"
                        vp |= pm
                        pair_masks.append(pm)
                    rem = []
                    for e in after_b:
                        if any((e & pm) == pm for pm in pair_masks):
                            continue
                        ne = e & ~vp
                        assert ne.bit_count() >= 1, f"firewall_es_white shrunk edge to 0 at node {cid}"
                        rem.append(ne)
                    assert es_exact_lt_one(rem), f"firewall_es_white ES >= 1.0 at node {cid}, b={bi}!"
                    counts["firewall_es_white"] += 1
                else:
                    raise AssertionError(f"Expected es_white_leaf or firewall_es_white for w=-1 at node {nid}, got {ckind}")
                total_edges += 1
                continue
            assert 0 <= wi < n_cells and wi != bi, f"Invalid White reply {wi} for Black {bi}"
            wy = 1 << wi
            after_b = []
            for e in state:
                ne = e & ~bx
                assert ne != 0, f"Black completed duty {e} with move {bi}"
                if not (ne & wy):
                    assert ne.bit_count() >= 2, f"Unblocked size-1 threat after b={bi}, w={wi}"
                    after_b.append(ne)
            nxt = reduce_antichain(after_b)
            assert nxt is not None
            total_edges += 1
            dfs(cid, nxt, depth + 1)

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


def run_negative_tamper_tests(path):
    """Adversarial self-tests: deliberately corrupt firewall_es / firewall_cut / internal nodes
    and assert the verifier rejects EVERY tampered certificate."""
    with open(path, "r") as f:
        base = json.load(f)

    # First confirm base passes
    res = verify_policy_data(base)
    nodes = base["nodes"]
    tested = 0

    # Tamper 1: Corrupt a firewall_es node (drop a pair so ES >= 0.5, or overlap pairs)
    for i, nd in enumerate(nodes):
        if nd["kind"] == "firewall_es":
            bad = copy.deepcopy(base)
            # Replace pairs with a single dummy pair that won't drop ES < 0.5 or is empty
            bad["nodes"][i]["pairs"] = []
            try:
                verify_policy_data(bad)
                raise RuntimeError("TAMPER 1 FAILED: empty firewall_es was accepted!")
            except AssertionError as e:
                print(f"  [TAMPER-1 CAUGHT] firewall_es empty pairs rejected: {e}")
                tested += 1
            # Also tamper by duplicating a vertex across pairs if >= 1 pair
            bad2 = copy.deepcopy(base)
            u, v = bad2["nodes"][i]["pairs"][0]
            bad2["nodes"][i]["pairs"].append([u, (v + 1) % base["n_cells"]])
            try:
                verify_policy_data(bad2)
                raise RuntimeError("TAMPER 1b FAILED: overlapping firewall_es pairs accepted!")
            except AssertionError as e:
                print(f"  [TAMPER-1b CAUGHT] firewall_es overlapping pairs rejected: {e}")
                tested += 1
            break

    # Tamper 2: Corrupt a firewall_cut node (set v1_mask to overlap V(P) or drop an edge from e1_orig to make side2 size<2)
    for i, nd in enumerate(nodes):
        if nd["kind"] == "firewall_cut":
            bad = copy.deepcopy(base)
            # Flip a bit in v1_mask to corrupt disjointness / projection
            bad["nodes"][i]["v1_mask"] = 0
            try:
                verify_policy_data(bad)
                raise RuntimeError("TAMPER 2a FAILED: zero v1_mask in firewall_cut accepted!")
            except AssertionError as e:
                print(f"  [TAMPER-2a CAUGHT] firewall_cut v1_mask=0 rejected: {e}")
                tested += 1

            bad2 = copy.deepcopy(base)
            # Drop all edges in e1_orig except one, or add a bogus edge
            bad2["nodes"][i]["e1_orig"].append((1 << base["n_cells"]) - 1)
            try:
                verify_policy_data(bad2)
                raise RuntimeError("TAMPER 2b FAILED: bogus e1_orig in firewall_cut accepted!")
            except AssertionError as e:
                print(f"  [TAMPER-2b CAUGHT] firewall_cut bogus e1_orig rejected: {e}")
                tested += 1
            break

    # Tamper 3: Always test dropping a Black reply from an internal node
    for i, nd in enumerate(nodes):
        if nd["kind"] == "internal" and nd["replies"]:
            bad = copy.deepcopy(base)
            k0 = next(iter(bad["nodes"][i]["replies"].keys()))
            del bad["nodes"][i]["replies"][k0]
            try:
                verify_policy_data(bad)
                raise RuntimeError("TAMPER 3 FAILED: missing Black reply accepted!")
            except AssertionError as e:
                print(f"  [TAMPER-3 CAUGHT] missing Black reply rejected: {e}")
                tested += 1
            break

    assert tested >= 2, f"Expected at least 2 tamper tests, ran {tested}"
    print(f"[NEGATIVE SELF-TEST PASS] {tested} adversarial tampers caught on {path}")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("policy_json")
    ap.add_argument("--tamper-test", action="store_true")
    args = ap.parse_args()
    if args.tamper_test:
        res = run_negative_tamper_tests(args.policy_json)
    else:
        res = verify_policy_json(args.policy_json)
    print(f"[PASS] Zero-trust verified: {args.policy_json}")
    print(f"       n_cells={res['n_cells']}, duties={res['num_duties']}, "
          f"visited={res['visited_states']}, edges={res['verified_edges']}, "
          f"max_depth={res['max_depth']}, counts={res['counts']}")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled!")
    main()
