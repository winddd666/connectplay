#!/usr/bin/env python3
r"""Independent zero-trust pure-Python verifier for Czifra-2021 + Paving Maker-Breaker policies.

Explicitly verifies every mathematical precondition for:
  - paving: disjoint pairs covering every live edge
  - es_leaf: Black-to-move, all |e| >= 2, sum 2^{-|e|} < 1/2 (exact integer arithmetic)
  - es_white_leaf: White-to-move (on after_b), all |e| >= 1, sum 2^{-|e|} < 1 (exact integer arithmetic)
  - split: vertex-disjoint connected components partitioning state
  - partial_pair: disjoint pairs P such that every edge intersecting V(P) contains some pair in P,
                  and remaining edges are exactly {e in state : e & V(P) == 0}
  - eager_2line: 2-line {s_white, s_black} in state with deg(s_white) == 1,
                 next state = reduce_antichain([e & ~(1<<s_black) for e in state if e != {s_white, s_black}])
  - cut_vertex (Theorem IV.2): E = E_norm u E_str disjoint nonempty, V(E_norm) & V(E_str) == {v},
                               child_normal solves E_norm, child_strong solves reduce_antichain(E_str|_{v=Black})
  - bridge_edge (Theorem IV.3): e* in state, E \ {e*} = E1_0 u E2_0 with V1 & V2 == 0 (where V1 = v_with_edge),
                                e* & V1 has size >= 2, child_with_edge solves reduce_antichain(E1_0 + [e* & V1]),
                                child_without_edge solves E2_0
  - internal: covers every active Black cell b in V(state)
"""
import argparse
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
    # Exact integer check: sum_{e} 2^{-|e|} < 1/2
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
    # Exact integer check: sum_{e} 2^{-|e|} < 1
    SHIFT = 64
    total = 0
    for e in edges:
        c = e.bit_count()
        if c == 0:
            return False
        if c <= SHIFT:
            total += 1 << (SHIFT - c)
    return total < (1 << SHIFT)


def verify_policy_json(path):
    sys.setrecursionlimit(max(10000, sys.getrecursionlimit()))
    with open(path, "r") as f:
        data = json.load(f)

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
            assert norm_set.issubset(state_set) and len(norm_set) >= 1 and len(norm_set) < len(state_set), (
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
                # ES < 1.0 before White moves!
                assert nodes[cid]["kind"] == "es_white_leaf", f"Expected es_white_leaf for w=-1 at node {nid}"
                after_b = [e & ~bx for e in state]
                assert all(ne != 0 for ne in after_b), f"Black completed duty with move {bi}"
                assert es_exact_lt_one(after_b), f"ES_white_leaf violated at node {nid}, b={bi}: ES >= 1.0!"
                counts["es_white_leaf"] += 1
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("policy_json")
    args = ap.parse_args()
    res = verify_policy_json(args.policy_json)
    print(f"[PASS] Zero-trust verified: {args.policy_json}")
    print(f"       n_cells={res['n_cells']}, duties={res['num_duties']}, "
          f"visited={res['visited_states']}, edges={res['verified_edges']}, "
          f"max_depth={res['max_depth']}, counts={res['counts']}")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled!")
    main()
