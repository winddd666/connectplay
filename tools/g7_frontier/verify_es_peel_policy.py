#!/usr/bin/env python3
r"""Independent zero-trust pure-Python verifier for Track 48 (Czifra + Exact ES + Hybrid Leaf + Subregion Peeling).

Uses exact `fractions.Fraction` arithmetic for ALL Erdős-Selfridge checks (zero floating-point error).
Explicitly verifies every mathematical precondition for:
  - paving: disjoint pairs covering every live edge
  - es_leaf: Black-to-move, all |e| >= 2, exact sum Fraction(1, 2**|e|) < Fraction(1, 2)
  - es_white_leaf: White-to-move (on after_b), all |e| >= 1, exact sum Fraction(1, 2**|e|) < 1
  - hybrid_leaf (Lemma 3A): disjoint pairs P; for every e not containing any p in P, shrink e' = e \ V(P),
                            assert |e'| >= 2; reduce_antichain(rem) split into vertex-disjoint components,
                            each component satisfies exact Fraction ES < 1/2.
  - subregion_peel (Lemma 3B): nonempty U \subsetneq V (u_mask); pass_edges \subseteq E_hit(U) with |e \ U| >= 2;
                               E_abs = E_hit(U) \ pass_edges nonempty; H|_U^abs = {e & U : e in E_abs} has all |e & U| >= 2
                               and is White-winning via exact Fraction ES < 1/2 (local_kind == "es")
                               or local Hybrid Pairing+ES strictly inside U (local_kind == "hybrid");
                               H' = reduce_antichain((E \ E_hit(U)) + {e & ~U : e in pass_edges}) is valid,
                               strictly smaller (V(H') \cap U == 0 and |V(H')| < |V(state)|), and solved by child.
  - split, partial_pair, eager_2line, cut_vertex, bridge_edge, internal.
"""
import argparse
from fractions import Fraction
import json
import sys


HALF = Fraction(1, 2)
ONE = Fraction(1, 1)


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


def exact_es_sum(edges):
    total = Fraction(0, 1)
    for e in edges:
        c = e.bit_count()
        assert c >= 1, f"Empty edge encountered in ES check!"
        total += Fraction(1, 1 << c)
    return total


def assert_exact_es_lt_half(edges, ctx=""):
    for e in edges:
        assert e.bit_count() >= 2, f"{ctx}: edge {e} has size < 2 in Black-to-move ES check!"
    s = exact_es_sum(edges)
    assert s < HALF, f"{ctx}: exact ES={s} ({float(s):.6f}) >= 1/2!"


def assert_exact_es_lt_one(edges, ctx=""):
    for e in edges:
        assert e.bit_count() >= 1, f"{ctx}: empty edge in White-to-move ES check!"
    s = exact_es_sum(edges)
    assert s < ONE, f"{ctx}: exact ES={s} ({float(s):.6f}) >= 1!"


def assert_hybrid_valid(edges, pairs, n_cells, allowed_mask=None, ctx=""):
    used = 0
    pair_masks = []
    for u, v in pairs:
        assert 0 <= u < n_cells and 0 <= v < n_cells and u != v, f"{ctx}: invalid pair {(u, v)}"
        pm = (1 << u) | (1 << v)
        if allowed_mask is not None:
            assert (pm & allowed_mask) == pm, f"{ctx}: pair {(u, v)} escapes allowed subregion!"
        assert (used & pm) == 0, f"{ctx}: overlapping pair {(u, v)}"
        used |= pm
        pair_masks.append(pm)

    rem = []
    for e in edges:
        assert e.bit_count() >= 2, f"{ctx}: edge {e} has size < 2!"
        if any((e & pm) == pm for pm in pair_masks):
            continue
        # Strictly shrink uncovered edges by removing ALL V(P)
        e_shrunk = e & ~used
        assert e_shrunk.bit_count() >= 2, (
            f"{ctx}: uncovered edge {e} shrunk by V(P)={used} to {e_shrunk} (size < 2)!"
        )
        rem.append(e_shrunk)

    if rem:
        rem_t = reduce_antichain(rem)
        assert rem_t is not None, f"{ctx}: reduce_antichain failed on shrunk remainder!"
        comps = split_components(rem_t)
        for ci, comp in enumerate(comps):
            assert_exact_es_lt_half(comp, f"{ctx} comp={ci}")


def verify_policy_data(data):
    sys.setrecursionlimit(max(20000, sys.getrecursionlimit()))
    n_cells = data["n_cells"]
    raw_duties = data["duties"]
    root_id = data["root"]
    nodes = data["nodes"]

    init_state = reduce_antichain(raw_duties)
    assert init_state is not None, "Initial duties contain size <= 1!"

    visited = set()
    active_stack = set()
    counts = {
        "paving": 0,
        "es_leaf": 0,
        "es_white_leaf": 0,
        "hybrid_leaf": 0,
        "subregion_peel": 0,
        "subregion_peel_selective": 0,
        "subregion_peel_hybrid": 0,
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
        assert key not in active_stack, f"Cycle detected in policy DAG at node {nid}!"
        if key in visited:
            return
        active_stack.add(key)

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
            active_stack.remove(key)
            visited.add(key)
            return

        if kind == "es_leaf":
            assert_exact_es_lt_half(state, f"es_leaf nid={nid}")
            active_stack.remove(key)
            visited.add(key)
            return

        if kind == "hybrid_leaf":
            assert_hybrid_valid(state, node["pairs"], n_cells, None, f"hybrid_leaf nid={nid}")
            active_stack.remove(key)
            visited.add(key)
            return

        if kind == "subregion_peel":
            u_mask = node["u_mask"]
            assert isinstance(u_mask, int) and u_mask > 0 and u_mask < (1 << n_cells), (
                f"subregion_peel nid={nid}: invalid u_mask={u_mask}"
            )
            state_v = 0
            for e in state:
                state_v |= e
            assert (u_mask & state_v) != 0, f"subregion_peel nid={nid}: u_mask disjoint from active vertices!"

            pass_list = node.get("pass_edges", [])
            pass_set = set(pass_list)
            state_set = set(state)
            assert pass_set.issubset(state_set), f"subregion_peel nid={nid}: pass_edges not subset of state!"
            if pass_set:
                counts["subregion_peel_selective"] += 1

            e_abs_restricted = []
            rem_raw = []
            for e in state:
                inter = e & u_mask
                if inter == 0:
                    rem_raw.append(e)
                elif e in pass_set:
                    out_e = e & ~u_mask
                    assert out_e.bit_count() >= 2, (
                        f"subregion_peel nid={nid}: pass edge {e} has |e \\ U| < 2!"
                    )
                    rem_raw.append(out_e)
                else:
                    assert inter.bit_count() >= 2, (
                        f"subregion_peel nid={nid}: absorbed edge {e} has |e & U| < 2!"
                    )
                    e_abs_restricted.append(inter)

            assert len(e_abs_restricted) >= 1, f"subregion_peel nid={nid}: empty E_abs!"

            local_kind = node.get("local_kind", "es")
            if local_kind == "es":
                abs_t = reduce_antichain(e_abs_restricted)
                assert abs_t is not None, f"subregion_peel nid={nid}: reduce_antichain failed on H|_U!"
                for ci, comp in enumerate(split_components(abs_t)):
                    assert_exact_es_lt_half(comp, f"subregion_peel(es) nid={nid} comp={ci}")
            elif local_kind == "hybrid":
                counts["subregion_peel_hybrid"] += 1
                lpairs = node.get("local_pairs", [])
                assert_hybrid_valid(e_abs_restricted, lpairs, n_cells, u_mask,
                                    f"subregion_peel(hybrid) nid={nid}")
            else:
                raise AssertionError(f"subregion_peel nid={nid}: unknown local_kind={local_kind}")

            rem_t = reduce_antichain(rem_raw)
            assert rem_t is not None, f"subregion_peel nid={nid}: H' contains size <= 1 edge!"
            rem_v = 0
            for e in rem_t:
                rem_v |= e
            assert (rem_v & u_mask) == 0, f"subregion_peel nid={nid}: H' intersects U!"
            assert rem_v.bit_count() < state_v.bit_count(), (
                f"subregion_peel nid={nid}: did not strictly shrink vertex set!"
            )

            dfs(node["child"], rem_t, depth)
            active_stack.remove(key)
            visited.add(key)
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
            active_stack.remove(key)
            visited.add(key)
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
            active_stack.remove(key)
            visited.add(key)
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
            active_stack.remove(key)
            visited.add(key)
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
            active_stack.remove(key)
            visited.add(key)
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
            active_stack.remove(key)
            visited.add(key)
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
                assert nodes[cid]["kind"] == "es_white_leaf", f"Expected es_white_leaf for w=-1 at node {nid}"
                after_b = [e & ~bx for e in state]
                assert_exact_es_lt_one(after_b, f"es_white_leaf nid={nid} b={bi}")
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

        active_stack.remove(key)
        visited.add(key)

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("policy_json")
    args = ap.parse_args()
    res = verify_policy_json(args.policy_json)
    print(f"[PASS] Zero-trust verified (exact Fraction): {args.policy_json}")
    print(f"       n_cells={res['n_cells']}, duties={res['num_duties']}, "
          f"visited={res['visited_states']}, edges={res['verified_edges']}, "
          f"max_depth={res['max_depth']}, counts={res['counts']}")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled!")
    main()
