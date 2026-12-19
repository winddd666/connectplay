"""Replay counterexamples against the original PR #46 tree. See docs/AUDIT_PR46.md."""

import sys
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run without -O")
sys.path.insert(0, str(Path(sys.argv[1]) / "tools/g7_h4star_helly"))
import unified_hall2_2qbf as u

z3 = u.z3
a = u.AdversarialBoxGeometry(15, 9)
h = u.UnifiedHall2CircuitBuilder(a)
cells = set(range(a.N))
active = {i for i, (x, y) in enumerate(a.cand_pairs) if 24 <= x < y < 100}


def pairs(*items):
    return {a.cand_pairs.index(p) for p in items}


def fixed(ids):
    return {x: u.T_CONST if x in ids else u.F_CONST for x in cells}


def circuit(b, w, p, mode="exact_hall2"):
    """With p=None quantify over every editable matching, including the empty one."""
    solver = z3.SolverFor("QF_FD")
    if p is None:
        pm = {
            i: z3.Bool(f"p{i}")
            for i in active
            if not set(a.cand_pairs[i]) & (b | w)
            and any(h.edge_sets[t] & b and not h.edge_sets[t] & w for t in h.pair_cov_edges[i])
        }
    else:
        assert p <= active
        pm = {i: u.T_CONST for i in p}
    h.add_istar_constraints(solver, fixed(b), fixed(w), pm, set(pm), "audit", mode=mode)
    return solver.check()


def forced_triangle():
    b, w = set(), set()
    for x, y in [(48, 58), (59, 68), (75, 73), (70, 56)]:
        b.add(x)
        w.add(y)
        assert h.eval_concrete_istar(b, w, set()) == (True, "ok", set())
    assert circuit(b, w, set()) == z3.sat
    b.add(60)
    # Independent physical edge calculation. No matching can change these empties.
    line = {60, 65, 70, 75}
    assert not line & w and line - b == {65}
    w.add(65)
    triangle = [{44, 49, 54, 59}, {48, 49, 50, 51}, {60, 57, 54, 51}]
    assert all(e in h.edge_sets and not e & w and len(e & b) == 1 for e in triangle)
    assert [triangle[i] & triangle[i - 1] for i in range(3)] == [{54}, {49}, {51}]
    assert not {49, 51, 54} & (b | w)
    assert circuit(b, w, None) == z3.unsat
    p = pairs((44, 49))
    assert h.eval_concrete_istar(b, w, p)[1] == "tri4e"
    saved = h.tri4_e4
    try:
        h.tri4_e4 = []
        assert h.eval_concrete_istar(b, w, p) == (True, "ok", set())
        assert circuit(b, w, p) == z3.sat
    finally:
        h.tri4_e4 = saved
    # White-filled variant admits an elementary static pairing defense.
    remaining = set.union(*triangle, line)
    live = {frozenset(e) for e in h.edge_sets if e <= remaining}
    assert live == set(map(frozenset, [*triangle, line]))
    assert h.eval_concrete_istar(b - {60}, cells - remaining, set())[0]
    cover = [{44, 49}, {50, 51}, {54, 57}, {60, 65}]
    assert len(set.union(*cover)) == 8 and not set.union(*cover) & (b - {60})
    assert all(any(pair <= e for pair in cover) for e in live)
    print("A: legal four-round prefix, forced reply UNSAT, triangle ablation SAT")


def bad_clause():
    z = set(range(72, 97, 4))
    b2 = {62, 63, 76, 80, 84, 88, 92}
    w2 = cells - z - {60, 61, 62, 63}
    p2 = pairs((72, 96))
    b = b2 | {28, 32, 43, 44, 45, 48, 49, 52, 53, 56, 57}
    w = w2 - b - {33, 36, 37, 38, 39, 40, 41}
    p = p2 | pairs((37, 41), (36, 40))
    for black, white, matching in [(b, w, p), (b2, w2, p2)]:
        assert {60, 61}.isdisjoint(black | white)
        assert all({60, 61}.isdisjoint(a.cand_pairs[i]) for i in matching)
        assert circuit(black, white, matching, "pre_1bit_no_f4") == z3.sat
    assert h.eval_concrete_istar(b, w, p)[1] == "r0_prom_coll"
    assert circuit(b, w, p) == z3.unsat
    assert h.eval_concrete_istar(b2, w2, p2)[0]
    assert circuit(b2, w2, p2) == z3.sat
    lv = {
        i: z3.BoolVal(not e & w2 and not h.edge_cover_sets[i] & p2)
        for i, e in enumerate(h.edge_sets)
    }
    lemma = h.extract_minimal_hall2_conflict_clause(
        b, w, p, fixed(b2), fixed(w2), {i: z3.BoolVal(i in p2) for i in active}, lv
    )
    assert z3.is_false(z3.simplify(lemma))
    print("B: branch 0 learned clause excludes a different exact SAT pre-state")


def border():
    b = set(range(28, 45, 4))
    w = cells - b - {20, 24, 60}
    assert h.eval_concrete_istar(b, w, pairs((20, 24)))[0]
    assert h.eval_concrete_istar(b, w, set())[1] == "live_er"
    assert circuit(b, w, None) == z3.unsat
    print("C: valid crossing pair, no equivalent active-only matching")


def old_move_11():
    # Check 2 defect 2, translated by two rows so that bp=60.
    b = {x + 8 for x in (68, 37, 71, 47, 54, 56, 57, 59, 29, 31)}
    w = {x + 8 for x in (33, 65, 66, 58, 41, 45, 50, 24, 26, 63)}
    p = pairs(
        (92, 96),
        (77, 78),
        (25, 29),
        (40, 50),
        (43, 63),
        (59, 68),
        (35, 47),
        (87, 95),
        (36, 38),
        (27, 31),
    )
    assert h.eval_concrete_istar(b, w, p) == (True, "ok", set())
    assert circuit(b, w, p) == z3.sat
    b.add(60)
    replies = sorted(set(range(24, 100)) - b - w)
    for wc in [None, *replies]:
        assert circuit(b, w if wc is None else w | {wc}, None) == z3.unsat, wc
    restored = pairs(
        (83, 87),
        (80, 84),
        (43, 47),
        (44, 46),
        (56, 72),
        (91, 99),
        (88, 92),
        (27, 35),
        (61, 63),
        (70, 75),
        (52, 57),
    )
    assert not h.eval_concrete_istar(b, w | {48}, restored)[0]
    zero = u.UnifiedHall2CircuitBuilder(a, D_force=0)
    assert zero.eval_concrete_istar(b, w | {48}, restored, active)[0]
    print(f"D: Check 2 Move 11, all {len(replies)} replies and pass UNSAT")


if __name__ == "__main__":
    forced_triangle()
    bad_clause()
    border()
    old_move_11()
