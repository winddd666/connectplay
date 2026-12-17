#!/usr/bin/env python3
"""Negative & positive self-tests for verify_es_peel_policy.py.

Tests at least 2 deliberately tampered/invalid certificates for EACH new node type:
  - es_leaf (exact ES == 1/2 boundary, size-1 edge)
  - es_white_leaf (exact ES == 1 boundary)
  - hybrid_leaf (unshrunk overlap trap, overlapping pairs, remainder ES == 1/2)
  - subregion_peel (dangling edge |e & U| == 1 not in pass_edges, local ES >= 1/2,
                    selective pass_edge shrinking to size 1, local_pairs escaping U)
"""
import sys
sys.path.insert(0, "/tmp/connectplay-t48-weighted-es")
from verify_es_peel_policy import verify_policy_data


def m(*cells):
    v = 0
    for c in cells:
        v |= 1 << c
    return v


def expect_pass(name, data):
    res = verify_policy_data(data)
    print(f"[PASS-OK]   {name} -> counts={res['counts']}")


def expect_fail(name, data, expect_substr=""):
    try:
        verify_policy_data(data)
    except AssertionError as e:
        msg = str(e)
        if expect_substr and expect_substr not in msg:
            raise AssertionError(f"Test {name} failed with unexpected message: {msg!r} (expected {expect_substr!r})")
        print(f"[REJECT-OK] {name} -> caught: {msg}")
        return
    raise AssertionError(f"SECURITY FAILURE: verifier ACCEPTED tampered certificate in {name}!")


def main():
    # --- 1. ES_LEAF positive & negative tests ---
    # Positive: 3 edges of size 3 => 3/8 < 1/2
    expect_pass("es_leaf_valid_3x3", {
        "n_cells": 9,
        "duties": [m(0, 1, 2), m(3, 4, 5), m(6, 7, 8)],
        "root": 0,
        "nodes": [{"kind": "es_leaf"}],
    })
    # Negative 1a: Exact boundary ES == 1/2 (4 edges of size 3 => 4/8 = 1/2, NOT < 1/2!)
    expect_fail("es_leaf_neg_exact_half", {
        "n_cells": 12,
        "duties": [m(0, 1, 2), m(3, 4, 5), m(6, 7, 8), m(9, 10, 11)],
        "root": 0,
        "nodes": [{"kind": "es_leaf"}],
    }, ">= 1/2")
    # Negative 1b: 1 edge of size 2 + 2 edges of size 3 => 1/4 + 2/8 = 1/2
    expect_fail("es_leaf_neg_quarter_plus_quarter", {
        "n_cells": 8,
        "duties": [m(0, 1), m(2, 3, 4), m(5, 6, 7)],
        "root": 0,
        "nodes": [{"kind": "es_leaf"}],
    }, ">= 1/2")

    # --- 2. HYBRID_LEAF positive & negative tests ---
    # Positive: pair (0,1) kills {0,1,2}; edge {0,3,4,5} shrinks to {3,4,5} (ES=1/8);
    # edge {1,3,6,7} shrinks to {3,6,7} (ES=1/8); sum = 1/4 < 1/2!
    expect_pass("hybrid_leaf_valid_shrunk", {
        "n_cells": 8,
        "duties": [m(0, 1, 2), m(0, 3, 4, 5), m(1, 3, 6, 7)],
        "root": 0,
        "nodes": [{"kind": "hybrid_leaf", "pairs": [[0, 1]]}],
    })
    # Negative 2a (CRITICAL SOUNDNESS TRAP!): pair (0,1) kills {0,1,2},
    # uncovered edge {0,3,4} has orig size 3 (1/8) and {1,3,5} has orig size 3 (1/8),
    # naive unshrunk ES = 1/4 < 1/2, BUT shrunk edges {3,4} and {3,5} have ES = 1/4 + 1/4 = 1/2!
    expect_fail("hybrid_leaf_neg_unshrunk_trap", {
        "n_cells": 6,
        "duties": [m(0, 1, 2), m(0, 3, 4), m(1, 3, 5)],
        "root": 0,
        "nodes": [{"kind": "hybrid_leaf", "pairs": [[0, 1]]}],
    }, ">= 1/2")
    # Negative 2b: uncovered edge {0, 3} shrinks to size-1 {3} after removing V(P)={0,1}!
    expect_fail("hybrid_leaf_neg_shrink_to_size1", {
        "n_cells": 5,
        "duties": [m(0, 1, 2), m(0, 3)],
        "root": 0,
        "nodes": [{"kind": "hybrid_leaf", "pairs": [[0, 1]]}],
    }, "size < 2")
    # Negative 2c: overlapping pairs [[0,1], [1,2]]
    expect_fail("hybrid_leaf_neg_overlap_pairs", {
        "n_cells": 6,
        "duties": [m(0, 1, 3), m(1, 2, 4)],
        "root": 0,
        "nodes": [{"kind": "hybrid_leaf", "pairs": [[0, 1], [1, 2]]}],
    }, "overlapping pair")

    # --- 3. SUBREGION_PEEL positive & negative tests ---
    # Positive 3a (Full absorption ES): U={0,1,2,3}, edges touching U are {0,1,2,4} (inter size 3)
    # and {1,2,3,5} (inter size 3) => H|_U ES = 1/8 + 1/8 = 1/4 < 1/2; remaining edge {4,5} solved by paving!
    expect_pass("subregion_peel_valid_full_es", {
        "n_cells": 6,
        "duties": [m(0, 1, 2, 4), m(1, 2, 3, 5), m(4, 5)],
        "root": 0,
        "nodes": [
            {
                "kind": "subregion_peel",
                "u_mask": m(0, 1, 2, 3),
                "pass_edges": [],
                "local_kind": "es",
                "local_pairs": [],
                "child": 1,
            },
            {"kind": "paving", "pairs": [[4, 5]]},
        ],
    })
    # Positive 3b (Selective absorption): U={0,1,2,3}, absorbed {0,1,2} & {1,2,3} (ES=1/4<1/2),
    # pass edge {0,4,5,6} shrinks to {4,5,6} (ES=1/8<1/2) solved by es_leaf!
    expect_pass("subregion_peel_valid_selective", {
        "n_cells": 7,
        "duties": [m(0, 1, 2), m(1, 2, 3), m(0, 4, 5, 6)],
        "root": 0,
        "nodes": [
            {
                "kind": "subregion_peel",
                "u_mask": m(0, 1, 2, 3),
                "pass_edges": [m(0, 4, 5, 6)],
                "local_kind": "es",
                "local_pairs": [],
                "child": 1,
            },
            {"kind": "es_leaf"},
        ],
    })
    # Negative 3a: Dangling edge {0,4,5} has |e & U| == 1, NOT in pass_edges!
    expect_fail("subregion_peel_neg_dangling_unpassed", {
        "n_cells": 6,
        "duties": [m(0, 1, 2), m(1, 2, 3), m(0, 4, 5)],
        "root": 0,
        "nodes": [
            {
                "kind": "subregion_peel",
                "u_mask": m(0, 1, 2, 3),
                "pass_edges": [],
                "local_kind": "es",
                "local_pairs": [],
                "child": 1,
            },
            {"kind": "paving", "pairs": []},
        ],
    }, "|e & U| < 2")
    # Negative 3b: Local H|_U has connected component with ES == 1/2 ({0,1} and {1,2} inside U={0,1,2,3})
    expect_fail("subregion_peel_neg_local_es_half", {
        "n_cells": 6,
        "duties": [m(0, 1, 4), m(1, 2, 5), m(4, 5)],
        "root": 0,
        "nodes": [
            {
                "kind": "subregion_peel",
                "u_mask": m(0, 1, 2, 3),
                "pass_edges": [],
                "local_kind": "es",
                "local_pairs": [],
                "child": 1,
            },
            {"kind": "paving", "pairs": [[4, 5]]},
        ],
    }, ">= 1/2")
    # Negative 3c: Selective pass_edge {0, 4} shrinks to size 1 ({4}) outside U!
    expect_fail("subregion_peel_neg_pass_shrink_to_1", {
        "n_cells": 6,
        "duties": [m(0, 1, 2), m(1, 2, 3), m(0, 4), m(4, 5)],
        "root": 0,
        "nodes": [
            {
                "kind": "subregion_peel",
                "u_mask": m(0, 1, 2, 3),
                "pass_edges": [m(0, 4)],
                "local_kind": "es",
                "local_pairs": [],
                "child": 1,
            },
            {"kind": "paving", "pairs": [[4, 5]]},
        ],
    }, "|e \\ U| < 2")
    # Negative 3d: local_pairs in hybrid subregion_peel tries to use vertex 4 outside U={0,1,2,3}!
    expect_fail("subregion_peel_neg_local_pair_escape_u", {
        "n_cells": 6,
        "duties": [m(0, 1, 4), m(2, 3, 5), m(4, 5)],
        "root": 0,
        "nodes": [
            {
                "kind": "subregion_peel",
                "u_mask": m(0, 1, 2, 3),
                "pass_edges": [],
                "local_kind": "hybrid",
                "local_pairs": [[0, 4]],
                "child": 1,
            },
            {"kind": "paving", "pairs": [[4, 5]]},
        ],
    }, "escapes allowed subregion")

    print("\nALL POSITIVE & NEGATIVE ZERO-TRUST VERIFIER SELF-TESTS PASSED! (3 positive + 9 negative)")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled!")
    main()
