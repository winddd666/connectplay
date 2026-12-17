#!/usr/bin/env python3
"""
Independent zero-trust pure-Python verifier for czifra_kappa_solver policy JSONs
using byte-offset indexing (array('Q')) + on-demand seek, verifying arbitrary-size
(300MB–1GB+) policy DAGs well within 2 GiB (ulimit -v 2097152).
Exact mathematical equivalent of /tmp/connectplay-t34-czifra/verify_czifra_policy.py.
"""
from array import array
import json
import sys

sys.path.insert(0, "/tmp/connectplay-t34-czifra")
from verify_czifra_policy import (
    es_exact_lt_half,
    es_exact_lt_one,
    reduce_antichain,
    split_components,
)


def verify_streaming(path, expected_n=None, expected_duties=None):
    n_cells = None
    duties = None
    root_id = None
    offsets = array("Q")
    in_nodes = False

    with open(path, "rb") as fb:
        while True:
            pos = fb.tell()
            raw = fb.readline()
            if not raw:
                break
            s = raw.strip()
            if not s or s == b"{" or s == b"}":
                continue
            if not in_nodes:
                if s.startswith(b'"n_cells"'):
                    n_cells = int(s.split(b":", 1)[1].rstrip(b","))
                elif s.startswith(b'"duties"'):
                    duties = json.loads(s.split(b":", 1)[1].rstrip(b","))
                elif s.startswith(b'"root"'):
                    root_id = int(s.split(b":", 1)[1].rstrip(b","))
                elif s.startswith(b'"nodes"'):
                    in_nodes = True
                continue
            if s.startswith(b"]"):
                in_nodes = False
                continue
            offsets.append(pos)

    assert n_cells is not None and duties is not None and root_id is not None
    if expected_n is not None:
        assert n_cells == expected_n, f"n_cells mismatch: {n_cells} != {expected_n}"
    if expected_duties is not None:
        assert set(duties) == set(expected_duties), "duties mismatch!"

    init_state = reduce_antichain(duties)
    assert init_state is not None, "Initial duties contain size <= 1!"

    sys.setrecursionlimit(max(20000, sys.getrecursionlimit()))
    # Track exact state per visited nid (using compact 8B/edge bytes; < 500MB even for 3M nodes)
    visited_nid = {}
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
    visited_count = 0

    fb = open(path, "rb")
    try:
        def load_node(nid):
            fb.seek(offsets[nid])
            return json.loads(fb.readline().strip().rstrip(b","))

        def pack_state(st):
            return b"".join(x.to_bytes(8, "little") for x in st)

        def dfs(nid, state, depth):
            nonlocal total_edges, max_depth, visited_count
            if depth > max_depth:
                max_depth = depth
            pst = pack_state(state)
            prev = visited_nid.get(nid)
            if prev is not None and prev == pst:
                return
            if prev is None:
                visited_nid[nid] = pst
            visited_count += 1

            node = load_node(nid)
            kind = node["kind"]
            counts[kind] += 1

            if kind == "paving":
                used = 0
                pms = []
                for u, v in node["pairs"]:
                    assert 0 <= u < n_cells and 0 <= v < n_cells and u != v
                    pm = (1 << u) | (1 << v)
                    assert (used & pm) == 0
                    used |= pm
                    pms.append(pm)
                for e in state:
                    assert e.bit_count() >= 2 and any((e & pm) == pm for pm in pms)
                return

            if kind == "es_leaf":
                assert es_exact_lt_half(state)
                return

            if kind == "split":
                comps = split_components(state)
                ch = node["children"]
                assert len(comps) == len(ch) and len(comps) >= 2
                uu = 0
                for c in comps:
                    cm = 0
                    for e in c:
                        cm |= e
                    assert (uu & cm) == 0
                    uu |= cm
                for c, cid in zip(comps, ch):
                    dfs(cid, c, depth)
                return

            if kind == "partial_pair":
                used = 0
                pms = []
                for u, v in node["pairs"]:
                    assert 0 <= u < n_cells and 0 <= v < n_cells and u != v
                    pm = (1 << u) | (1 << v)
                    assert (used & pm) == 0
                    used |= pm
                    pms.append(pm)
                rem = []
                for e in state:
                    if e & used:
                        assert any((e & pm) == pm for pm in pms)
                    else:
                        rem.append(e)
                dfs(node["child"], tuple(rem), depth)
                return

            if kind == "eager_2line":
                sw, sb, cid = node["s_white"], node["s_black"], node["child"]
                assert 0 <= sw < n_cells and 0 <= sb < n_cells and sw != sb
                em = (1 << sw) | (1 << sb)
                assert em in state
                sw_bit = 1 << sw
                sb_bit = 1 << sb
                nxt = []
                for e in state:
                    if e == em:
                        continue
                    assert (e & sw_bit) == 0
                    ne = e & ~sb_bit
                    assert ne.bit_count() >= 2
                    nxt.append(ne)
                nxt_t = reduce_antichain(nxt)
                assert nxt_t is not None
                dfs(cid, nxt_t, depth + 1)
                return

            if kind == "cut_vertex":
                v = node["v"]
                assert 0 <= v < n_cells
                vm = 1 << v
                norm_set = set(node["normal_edges"])
                state_set = set(state)
                assert norm_set.issubset(state_set) and 1 <= len(norm_set) < len(state_set)
                e_norm = tuple(sorted(norm_set, key=lambda x: (x.bit_count(), x)))
                e_str_raw = [e for e in state if e not in norm_set]
                vnu = 0
                for e in e_norm:
                    vnu |= e
                vsu = 0
                for e in e_str_raw:
                    vsu |= e
                assert (vnu & vsu) == vm
                es_t = reduce_antichain([e & ~vm for e in e_str_raw])
                assert es_t is not None
                dfs(node["child_normal"], e_norm, depth)
                dfs(node["child_strong"], es_t, depth)
                return

            if kind == "bridge_edge":
                be = node["edge"]
                v1 = node["v_with_edge"]
                assert be in state
                e1, e2, v1u, v2u = [], [], 0, 0
                for e in state:
                    if e == be:
                        continue
                    if (e & v1) == e:
                        e1.append(e)
                        v1u |= e
                    else:
                        assert (e & v1) == 0
                        e2.append(e)
                        v2u |= e
                assert e1 and e2 and (v1 & v2u) == 0
                b1 = be & v1
                assert b1.bit_count() >= 2
                e1f = reduce_antichain(e1 + [b1])
                e2t = reduce_antichain(e2)
                assert e1f is not None and e2t is not None
                dfs(node["child_with_edge"], e1f, depth)
                dfs(node["child_without_edge"], e2t, depth)
                return

            assert kind == "internal", f"Unknown kind {kind}"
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
                    cnode = load_node(cid)
                    assert cnode["kind"] == "es_white_leaf"
                    ab = [e & ~bx for e in state]
                    assert all(ne != 0 for ne in ab) and es_exact_lt_one(ab)
                    counts["es_white_leaf"] += 1
                    total_edges += 1
                    continue
                assert 0 <= wi < n_cells and wi != bi
                wy = 1 << wi
                ab = []
                for e in state:
                    ne = e & ~bx
                    assert ne != 0
                    if not (ne & wy):
                        assert ne.bit_count() >= 2
                        ab.append(ne)
                nxt = reduce_antichain(ab)
                assert nxt is not None
                total_edges += 1
                dfs(cid, nxt, depth + 1)

        dfs(root_id, init_state, 0)
    finally:
        fb.close()

    return {
        "n_cells": n_cells,
        "num_duties": len(init_state),
        "visited_states": visited_count,
        "counts": counts,
        "verified_edges": total_edges,
        "max_depth": max_depth,
        "verifier": "verify_policy_stream.py",
    }


def main():
    p = sys.argv[1]
    exp_n = int(sys.argv[2]) if len(sys.argv) > 2 else None
    exp_d = json.loads(sys.argv[3]) if len(sys.argv) > 3 else None
    res = verify_streaming(p, exp_n, exp_d)
    print(json.dumps(res))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled!")
    main()
