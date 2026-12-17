#!/usr/bin/env python3
r"""Independent zero-trust pure-Python verifier for Czifra-2021 + Contract 1A (Triggered-Pass) policies.

Verifies every mathematical precondition from the empty board:
  - paving: no size-1 triggers; disjoint pairs covering all edges and all triggers
  - es_leaf: no size-1 triggers; exact ES(reduce_antichain(edges U trigs)) < 1/2
  - es_white_leaf: reached only from internal with w == -2 (not triggered);
                   exact ES(reduce_antichain_allow1(after_e U after_t)) < 1
  - split: vertex-disjoint connected components over edges U trigs (dropping empty-E comps)
  - partial_pair: disjoint pairs P such that every e in edges and t in trigs intersecting V(P)
                  contains some pair in P; remaining (rem_e, rem_t) are disjoint from V(P)
  - eager_2line: 2-line {s_w, s_b} in edges, disjoint from V(trigs), deg_edges(s_w) == 1
  - cut_vertex: v not in V(trigs), V(E1 U T1) & V(E2 U T2) == {v},
                child_normal solves (E1, T1), child_strong solves (reduce_antichain(E2|_{v=Black}), T2)
  - bridge_edge: e* in edges, (edges\{e*}, trigs) partitioned into vertex-disjoint (E1,T1) and (E2,T2)
                 by v_with_edge, |e* & v_with_edge| >= 2,
                 child_with_edge solves (reduce_antichain(E1 + [e* & v_with_edge]), T1),
                 child_without_edge solves (E2, T2)
  - internal: covers every active Black cell in V(edges) U V(trigs) (or root_move at root if partial cert),
              enforcing exact triggered-pass rules (w == -1) and normal White moves (w >= 0)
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


def reduce_antichain_allow1(edges):
    if not edges:
        return ()
    s = sorted(set(edges), key=lambda x: (x.bit_count(), x))
    if s[0] == 0:
        return None
    out = []
    for x in s:
        if not any((x & y) == y for y in out):
            out.append(x)
    return tuple(out)


def normalize_triggers(trigs):
    return tuple(sorted(set(trigs)))


def split_components_et(edges, trigs):
    items = [(e, True) for e in edges] + [(t, False) for t in trigs]
    m = len(items)
    vis = [False] * m
    comps = []
    for i in range(m):
        if vis[i]:
            continue
        vis[i] = True
        mask = items[i][0]
        ce = [items[i][0]] if items[i][1] else []
        ct = [items[i][0]] if not items[i][1] else []
        grew = True
        while grew:
            grew = False
            for j in range(m):
                if not vis[j] and (items[j][0] & mask):
                    vis[j] = True
                    mask |= items[j][0]
                    if items[j][1]:
                        ce.append(items[j][0])
                    else:
                        ct.append(items[j][0])
                    grew = True
        if ce:
            ce.sort(key=lambda x: (x.bit_count(), x))
            comps.append((tuple(ce), normalize_triggers(ct)))
    comps.sort(key=lambda c: (len(c[0]), len(c[1]), c[0][0]))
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


def verify_policy_json(path, expected_duties=None, expected_triggers=None, expected_root_move=None):
    sys.setrecursionlimit(max(20000, sys.getrecursionlimit()))
    with open(path, "r") as f:
        data = json.load(f)

    n_cells = data["n_cells"]
    raw_duties = data["duties"]
    raw_trigs = data.get("triggers", [])
    root_move = data.get("root_move", -1)
    root_id = data["root"]
    nodes = data["nodes"]

    init_e = reduce_antichain(raw_duties)
    init_t = normalize_triggers(raw_trigs)
    assert init_e is not None, "Initial duties contain size <= 1!"

    if expected_duties is not None:
        exp_e = reduce_antichain(expected_duties)
        assert init_e == exp_e, f"Duties mismatch: cert has {len(init_e)}, expected {len(exp_e)}"
    if expected_triggers is not None:
        exp_t = normalize_triggers(expected_triggers)
        assert init_t == exp_t, f"Triggers mismatch: cert has {init_t}, expected {exp_t}"
    if expected_root_move is not None:
        assert root_move == expected_root_move, f"root_move mismatch: {root_move} != {expected_root_move}"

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
        "triggered_passes": 0,
    }
    total_edges = 0
    max_depth = 0

    def dfs(nid, edges, trigs, depth, is_root_restricted=False):
        nonlocal total_edges, max_depth
        if depth > max_depth:
            max_depth = depth
        if not edges:
            return
        key = (nid, edges, trigs, is_root_restricted)
        if key in visited:
            return
        visited.add(key)

        node = nodes[nid]
        kind = node["kind"]
        counts[kind] = counts.get(kind, 0) + 1

        if kind == "paving":
            assert not is_root_restricted
            for tr in trigs:
                assert tr.bit_count() == 2, f"Size-1 trigger at paving leaf node {nid}!"
            pairs = node["pairs"]
            used = 0
            pmasks = []
            for u, v in pairs:
                assert 0 <= u < n_cells and 0 <= v < n_cells and u != v, f"Invalid pair {(u, v)}"
                pm = (1 << u) | (1 << v)
                assert (used & pm) == 0, f"Overlapping pairs in paving node {nid}"
                used |= pm
                pmasks.append(pm)
            for e in edges:
                assert e.bit_count() >= 2, f"Paving leaf edge size < 2: {e}"
                assert any((e & pm) == pm for pm in pmasks), f"Edge {e} uncovered at paving node {nid}"
            for tr in trigs:
                assert any((tr & pm) == pm for pm in pmasks), f"Trigger {tr} uncovered at paving node {nid}"
            return

        if kind == "es_leaf":
            assert not is_root_restricted
            for tr in trigs:
                assert tr.bit_count() == 2, f"Size-1 trigger at es_leaf node {nid}!"
            aug = reduce_antichain(list(edges) + list(trigs))
            assert aug is not None and es_exact_lt_half(aug), f"ES_leaf violated at node {nid}!"
            return

        if kind == "split":
            assert not is_root_restricted
            comps = split_components_et(edges, trigs)
            children = node["children"]
            assert len(comps) == len(children) and len(comps) >= 2, f"Split mismatch at node {nid}"
            union_used = 0
            for ce, ct in comps:
                cm = 0
                for e in ce:
                    cm |= e
                for tr in ct:
                    cm |= tr
                assert (union_used & cm) == 0, f"Split components overlap at node {nid}!"
                union_used |= cm
            for (ce, ct), cid in zip(comps, children):
                dfs(cid, ce, ct, depth)
            return

        if kind == "partial_pair":
            assert not is_root_restricted
            pairs = node["pairs"]
            assert len(pairs) >= 1, f"Empty partial_pair at node {nid}"
            used = 0
            pmasks = []
            for u, v in pairs:
                assert 0 <= u < n_cells and 0 <= v < n_cells and u != v
                pm = (1 << u) | (1 << v)
                assert (used & pm) == 0, f"Overlapping pairs in partial_pair node {nid}"
                used |= pm
                pmasks.append(pm)
            rem_e = []
            for e in edges:
                if e & used:
                    assert any((e & pm) == pm for pm in pmasks), (
                        f"partial_pair soundness violation at node {nid}: edge {e} intersects V(P) uncovered!"
                    )
                else:
                    rem_e.append(e)
            rem_t = []
            for tr in trigs:
                if tr & used:
                    assert any((tr & pm) == pm for pm in pmasks), (
                        f"partial_pair soundness violation at node {nid}: trigger {tr} intersects V(P) uncovered!"
                    )
                else:
                    rem_t.append(tr)
            rem_et = reduce_antichain(rem_e)
            assert rem_et is not None
            dfs(node["child"], rem_et, normalize_triggers(rem_t), depth)
            return

        if kind == "eager_2line":
            assert not is_root_restricted
            sw = node["s_white"]
            sb = node["s_black"]
            assert 0 <= sw < n_cells and 0 <= sb < n_cells and sw != sb
            line = (1 << sw) | (1 << sb)
            assert line in edges, f"Eager 2-line {line} not in edges at node {nid}"
            tmask = 0
            for tr in trigs:
                tmask |= tr
            assert (line & tmask) == 0, f"Eager 2-line touches trigger at node {nid}!"
            sw_bit = 1 << sw
            sb_bit = 1 << sb
            nxt_e = []
            for e in edges:
                if e == line:
                    continue
                assert (e & sw_bit) == 0, f"Eager 2-line s_white={sw} appears in another edge at node {nid}!"
                ne = e & ~sb_bit
                assert ne.bit_count() >= 2, f"Eager 2-line created size < 2 edge at node {nid}"
                nxt_e.append(ne)
            nxt_et = reduce_antichain(nxt_e)
            assert nxt_et is not None
            dfs(node["child"], nxt_et, trigs, depth + 1)
            return

        if kind == "cut_vertex":
            assert not is_root_restricted
            v = node["v"]
            assert 0 <= v < n_cells
            vm = 1 << v
            for tr in trigs:
                assert (tr & vm) == 0, f"Cut vertex {v} touches trigger {tr} at node {nid}!"
            norm_e_set = set(node["normal_edges"])
            norm_t_set = set(node["normal_triggers"])
            e_set = set(edges)
            t_set = set(trigs)
            assert norm_e_set.issubset(e_set) and 1 <= len(norm_e_set) < len(e_set), f"Invalid cut_vertex E split at {nid}"
            assert norm_t_set.issubset(t_set), f"Invalid cut_vertex T split at {nid}"
            e_norm = tuple(sorted(norm_e_set, key=lambda x: (x.bit_count(), x)))
            t_norm = normalize_triggers(norm_t_set)
            e_str_raw = [e for e in edges if e not in norm_e_set]
            t_str = normalize_triggers([tr for tr in trigs if tr not in norm_t_set])
            v_norm = 0
            for e in e_norm:
                v_norm |= e
            for tr in t_norm:
                v_norm |= tr
            v_str = 0
            for e in e_str_raw:
                v_str |= e
            for tr in t_str:
                v_str |= tr
            assert (v_norm & v_str) == vm, f"Cut vertex overlap != {{v}} at node {nid}: {v_norm & v_str} != {vm}"
            e_str = reduce_antichain([e & ~vm for e in e_str_raw])
            assert e_str is not None, f"Cut vertex strong side has size <= 1 edge at node {nid}"
            dfs(node["child_normal"], e_norm, t_norm, depth)
            dfs(node["child_strong"], e_str, t_str, depth)
            return

        if kind == "bridge_edge":
            assert not is_root_restricted
            be = node["edge"]
            v1 = node["v_with_edge"]
            assert be in edges, f"Bridge edge {be} not in edges at node {nid}"
            e1_0, e2_0 = [], []
            t1, t2 = [], []
            v1_used, v2_used = 0, 0
            for e in edges:
                if e == be:
                    continue
                if (e & v1) == e:
                    e1_0.append(e)
                    v1_used |= e
                else:
                    assert (e & v1) == 0, f"Bridge edge violation at {nid}: edge {e} crosses v1!"
                    e2_0.append(e)
                    v2_used |= e
            for tr in trigs:
                if (tr & v1) == tr:
                    t1.append(tr)
                    v1_used |= tr
                else:
                    assert (tr & v1) == 0, f"Bridge edge violation at {nid}: trigger {tr} crosses v1!"
                    t2.append(tr)
                    v2_used |= tr
            assert len(e1_0) >= 1 and len(e2_0) >= 1, f"Bridge edge trivial split at {nid}"
            assert (v1 & v2_used) == 0, f"Bridge edge vertex sets overlap at {nid}"
            b1 = be & v1
            assert b1.bit_count() >= 2, f"Bridge piece size < 2 at {nid}"
            e1_full = reduce_antichain(e1_0 + [b1])
            e2_t = reduce_antichain(e2_0)
            assert e1_full is not None and e2_t is not None
            dfs(node["child_with_edge"], e1_full, normalize_triggers(t1), depth)
            dfs(node["child_without_edge"], e2_t, normalize_triggers(t2), depth)
            return

        assert kind == "internal", f"Unknown node kind: {kind}"
        replies = node["replies"]
        if is_root_restricted:
            bmoves = [root_move]
        else:
            uni = 0
            for e in edges:
                uni |= e
            for tr in trigs:
                uni |= tr
            bmoves = []
            tmp = uni
            while tmp:
                lsb = tmp & -tmp
                bmoves.append(lsb.bit_length() - 1)
                tmp ^= lsb

        for bi in bmoves:
            s_bi = str(bi)
            assert s_bi in replies, f"Missing Black move {bi} in node {nid}"
            wi, cid = replies[s_bi]
            bx = 1 << bi

            after_e = []
            for e in edges:
                ne = e & ~bx
                assert ne != 0, f"Black completed edge {e} with move {bi} at node {nid}"
                after_e.append(ne)

            triggered = False
            after_t = []
            for tr in trigs:
                if tr & bx:
                    rem = tr & ~bx
                    if rem == 0:
                        triggered = True
                    else:
                        after_t.append(rem)
                else:
                    after_t.append(tr)

            if triggered:
                assert wi == -1, f"Triggered PASS required (w=-1) for b={bi} at node {nid}, got w={wi}"
                nxt_e = reduce_antichain(after_e)
                assert nxt_e is not None, f"Black created size<=1 edge while triggering PASS at node {nid}, b={bi}"
                counts["triggered_passes"] += 1
                total_edges += 1
                dfs(cid, nxt_e, normalize_triggers(after_t), depth + 1)
                continue

            if wi == -2:
                assert nodes[cid]["kind"] == "es_white_leaf", f"Expected es_white_leaf for w=-2 at node {nid}"
                aug_after = reduce_antichain_allow1(after_e + after_t)
                assert aug_after is not None and es_exact_lt_one(aug_after), (
                    f"ES_white_leaf violated at node {nid}, b={bi}!"
                )
                counts["es_white_leaf"] += 1
                total_edges += 1
                continue

            assert 0 <= wi < n_cells and wi != bi, f"Invalid White reply {wi} for Black {bi} at node {nid}"
            wy = 1 << wi
            nxt_e_raw = []
            for ne in after_e:
                if not (ne & wy):
                    assert ne.bit_count() >= 2, f"Unblocked size-1 edge after b={bi}, w={wi} at node {nid}"
                    nxt_e_raw.append(ne)
            nxt_e = reduce_antichain(nxt_e_raw)
            assert nxt_e is not None
            nxt_t = normalize_triggers([tr for tr in after_t if not (tr & wy)])
            total_edges += 1
            dfs(cid, nxt_e, nxt_t, depth + 1)

    dfs(root_id, init_e, init_t, 0, is_root_restricted=(root_move >= 0))
    return {
        "n_cells": n_cells,
        "num_duties": len(init_e),
        "num_triggers": len(init_t),
        "root_move": root_move,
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
    print(f"       n_cells={res['n_cells']}, duties={res['num_duties']}, trigs={res['num_triggers']}, "
          f"root_move={res['root_move']}, visited={res['visited_states']}, "
          f"edges={res['verified_edges']}, max_depth={res['max_depth']}, counts={res['counts']}")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled!")
    main()
