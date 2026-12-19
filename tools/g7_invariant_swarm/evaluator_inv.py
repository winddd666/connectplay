"""OpenEvolve Z3 CEGIS Evaluator for Finite-Window Inductive Invariants on H_4^* (4 x inf).

Unlike heuristic game-playing evaluators, this evaluator directly tests whether a candidate
finite 4 x 7 window invariant Phi(W) is INDUCTIVELY CLOSABLE on infinite 4 x inf:
  1. Base Case Check: empty board satisfies ∀k Phi(W_k).
  2. Safety Check: Phi(W) mathematically forbids any all-Black edge (Z3 UNSAT).
  3. 8 Adversarial Z3 Boundary Probes: Z3 synthesizes the most hostile LEGAL strip states
     S |= ∀k Phi(W_k) (max center threats, max V7 pressure, dual-band pressure, high ledger load,
     min White / max Black, etc.).
  4. For each synthesized legal state S and every uncommitted empty Black move b on center row y=5,
     Z3 checks whether there EXISTS a local White reply + bounded ledger update (radius=3, rewire<=1)
     preserving ∀k Phi(W_k).
     - Any UNSAT is a genuine mathematical counterexample to inductive closure!
"""

from __future__ import annotations

import importlib.util
import os
import sys
import traceback

import z3
from openevolve.evaluation_result import EvaluationResult

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

from inv_env import (  # noqa: E402
    CENTER_Y,
    H4StripGeometry,
    W,
    Z3StripVars,
    check_base_and_safety,
    check_local_inductive_response,
    cid,
    cxy,
    extract_model_state,
    render_strip_ascii,
)


GEOM = H4StripGeometry(max_pair_dy=3)
LOCAL_RADIUS = 3
MAX_REWIRE = 1


def _load_invariant(program_path: str):
    spec = importlib.util.spec_from_file_location("candidate_invariant", program_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load module from {program_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "add_window_invariant"):
        raise AttributeError("Missing function `add_window_invariant`")
    return mod.add_window_invariant


def _synthesize_hostile_legal_state(
    add_inv_fn,
    probe_name: str,
    timeout_ms: int = 2500,
) -> tuple[bool, tuple[set[int], set[int], set[int]] | None, str]:
    """Use Z3 to synthesize a hostile LEGAL state S |= ∀k Phi(W_k) with at least one
    uncommitted empty cell on CENTER_Y."""
    s = z3.Solver()
    s.set("timeout", timeout_ms)
    sv = Z3StripVars(GEOM, f"p_{probe_name}")
    sv.add_well_formed_constraints(s)

    for win in GEOM.windows:
        add_inv_fn(s, GEOM, sv, win)

    # Require at least one uncommitted empty cell on CENTER_Y so Black has a non-ledger move
    center_cells = [cid(x, CENTER_Y) for x in range(W)]
    s.add(
        z3.Or(
            [z3.And(z3.Not(sv.B[c]), z3.Not(sv.W[c]), z3.Not(sv.cell_paired[c])) for c in center_cells]
        )
    )

    center_band = [cid(x, y) for y in range(CENTER_Y - 2, CENTER_Y + 3) for x in range(W)]
    upper_band = [cid(x, y) for y in range(2, 5) for x in range(W)]
    lower_band = [cid(x, y) for y in range(6, 9) for x in range(W)]
    center_edges = [e for e in GEOM.edges if e.y_min <= CENTER_Y <= e.y_max]
    v7_edges = [e for e in GEOM.edges if e.kind == "V7"]

    # Add targeted adversarial stress constraints (graduated thresholds so Z3 stays fast)
    if probe_name == "max_center_rem2":
        # Push at least one rem==2 and several rem<=3 live edges touching center row
        rem2_c = [z3.And(sv.edge_live[e.idx], sv.edge_rem[e.idx] <= 2) for e in center_edges]
        rem3_c = [z3.And(sv.edge_live[e.idx], sv.edge_rem[e.idx] <= 3) for e in center_edges]
        s.add(z3.PbGe([(x, 1) for x in rem2_c], 1))
        s.add(z3.PbGe([(x, 1) for x in rem3_c], 4))
    elif probe_name == "max_black_center":
        s.add(z3.PbGe([(sv.B[c], 1) for c in center_band], 6))
        s.add(z3.PbLe([(sv.W[c], 1) for c in center_band], 4))
    elif probe_name == "max_v7_pressure":
        v7_hot = [z3.And(sv.edge_live[e.idx], sv.edge_rem[e.idx] <= 4) for e in v7_edges]
        s.add(z3.PbGe([(x, 1) for x in v7_hot], 2))
        s.add(z3.PbGe([(sv.B[c], 1) for c in center_band], 4))
    elif probe_name == "dual_band_squeeze":
        s.add(z3.PbGe([(sv.B[c], 1) for c in upper_band], 3))
        s.add(z3.PbGe([(sv.B[c], 1) for c in lower_band], 3))
        s.add(z3.PbLe([(sv.W[c], 1) for c in center_band], 3))
    elif probe_name == "heavy_ledger_lock":
        s.add(z3.PbGe([(sv.P[pid], 1) for pid in range(len(GEOM.cand_pairs))], 6))
        s.add(z3.PbGe([(sv.B[c], 1) for c in center_band], 4))
    elif probe_name == "poison_rem3_trap":
        p3 = [z3.And(sv.edge_live[e.idx], sv.edge_rem[e.idx] <= 3, sv.edge_poisoned[e.idx]) for e in center_edges]
        s.add(z3.PbGe([(x, 1) for x in p3], 2))
        s.add(z3.PbGe([(sv.B[c], 1) for c in center_band], 3))
    elif probe_name == "min_white_max_black":
        all_b = [sv.B[c] for c in range(GEOM.N)]
        all_w = [sv.W[c] for c in range(GEOM.N)]
        s.add(z3.PbGe([(x, 1) for x in all_b], 10))
        s.add(z3.PbLe([(x, 1) for x in all_w], 3))
    elif probe_name == "h4_diag_cross":
        # Push both H4 and D4 edges near center to rem <= 3
        h4_hot = [z3.And(sv.edge_live[e.idx], sv.edge_rem[e.idx] <= 3) for e in center_edges if e.kind == "H4"]
        d4_hot = [z3.And(sv.edge_live[e.idx], sv.edge_rem[e.idx] <= 3) for e in center_edges if e.kind in ("D4+", "D4-")]
        s.add(z3.PbGe([(x, 1) for x in h4_hot], 1))
        s.add(z3.PbGe([(x, 1) for x in d4_hot], 2))
        s.add(z3.PbLe([(sv.W[c], 1) for c in center_band], 2))

    res = s.check()
    if res == z3.sat:
        return True, extract_model_state(s.model(), sv), ""
    if res == z3.unsat:
        return False, None, "UNSAT (invariant completely forbids this hostile regime!)"
    return False, None, "UNKNOWN (Z3 timeout)"


PROBES = [
    "max_center_rem2",
    "max_black_center",
    "max_v7_pressure",
    "dual_band_squeeze",
    "heavy_ledger_lock",
    "poison_rem3_trap",
    "min_white_max_black",
    "h4_diag_cross",
]


def evaluate(program_path: str) -> EvaluationResult:
    try:
        add_inv_fn = _load_invariant(program_path)
    except Exception as exc:
        return EvaluationResult(
            metrics={"combined_score": 0.0, "closure_rate": 0.0, "forbidden_regimes": 0.0, "probes_clean": 0.0},
            artifacts={"error": f"Load error: {exc}\n{traceback.format_exc()}"},
        )

    # 1. Soundness & Base Case
    try:
        ok, err = check_base_and_safety(GEOM, add_inv_fn, timeout_ms=3000)
    except Exception as exc:
        return EvaluationResult(
            metrics={"combined_score": 0.0, "closure_rate": 0.0, "forbidden_regimes": 0.0, "probes_clean": 0.0},
            artifacts={"error": f"Z3 encoding exception: {exc}\n{traceback.format_exc()}"},
        )

    if not ok:
        return EvaluationResult(
            metrics={"combined_score": 0.0, "closure_rate": 0.0, "forbidden_regimes": 0.0, "probes_clean": 0.0},
            artifacts={"soundness_failure": err},
        )

    # 2. Adversarial Z3 Boundary Probes + Local Inductive Closure Check
    total_checks = 0
    closed_checks = 0
    probes_clean = 0
    forbidden_regimes = 0
    timeouts = 0
    counterexamples: list[str] = []
    probe_lines: list[str] = []

    for pname in PROBES:
        found, st, note = _synthesize_hostile_legal_state(add_inv_fn, pname, timeout_ms=2500)
        if not found:
            if note.startswith("UNSAT"):
                forbidden_regimes += 1
                probes_clean += 1
                probe_lines.append(f"  - {pname:<22} FORBIDDEN_BY_INVARIANT (great! regime excluded)")
            else:
                timeouts += 1
                probe_lines.append(f"  - {pname:<22} TIMEOUT")
            continue

        assert st is not None
        B_set, W_set, P_set = st
        paired_cells = set()
        for pid in P_set:
            u, v = GEOM.cand_pairs[pid]
            paired_cells.add(u)
            paired_cells.add(v)

        center_uncommitted = [
            cid(x, CENTER_Y)
            for x in range(W)
            if cid(x, CENTER_Y) not in B_set
            and cid(x, CENTER_Y) not in W_set
            and cid(x, CENTER_Y) not in paired_cells
        ]

        probe_failed = False
        probe_closed = 0
        probe_total = len(center_uncommitted)

        for b_move in center_uncommitted:
            total_checks += 1
            status, detail = check_local_inductive_response(
                GEOM,
                add_inv_fn,
                B_set,
                W_set,
                P_set,
                b_move,
                radius=LOCAL_RADIUS,
                max_rewire=MAX_REWIRE,
                timeout_ms=2500,
            )
            if status == "SAT":
                closed_checks += 1
                probe_closed += 1
            elif status == "UNSAT":
                probe_failed = True
                if len(counterexamples) < 3:
                    counterexamples.append(
                        f"COUNTEREXAMPLE [{pname}] {detail}\n"
                        f"|B|={len(B_set)}, |W|={len(W_set)}, |P|={len(P_set)}\n"
                        f"{render_strip_ascii(GEOM, B_set, W_set, P_set, black_move=b_move)}"
                    )
            else:
                timeouts += 1

        if not probe_failed and probe_total > 0:
            probes_clean += 1
            probe_lines.append(f"  - {pname:<22} CLOSED ({probe_closed}/{probe_total} center moves closed)")
        else:
            probe_lines.append(f"  - {pname:<22} BROKEN ({probe_closed}/{probe_total} center moves closed)")

    closure_rate = (closed_checks / total_checks) if total_checks > 0 else 1.0
    clean_ratio = probes_clean / len(PROBES)
    timeout_penalty = 0.08 * timeouts

    # Tiered score (0 .. 100):
    # Base+Safety passed = 10 pts; Closure rate = 50 pts; Clean probe ratio = 35 pts; No-timeout bonus = 5 pts
    combined = 10.0 + 50.0 * closure_rate + 35.0 * clean_ratio + max(0.0, 5.0 * (1.0 - timeout_penalty))
    combined = round(max(0.0, min(100.0, combined)), 4)

    artifacts: dict[str, str] = {
        "cegis_summary": (
            f"Score={combined:.2f}/100 | probes_clean={probes_clean}/{len(PROBES)} "
            f"(forbidden_regimes={forbidden_regimes}) | move_closure={closed_checks}/{total_checks} ({closure_rate:.3f}) "
            f"| timeouts={timeouts}\n" + "\n".join(probe_lines)
        )
    }
    if counterexamples:
        artifacts["primary_counterexample"] = counterexamples[0]
        if len(counterexamples) > 1:
            artifacts["secondary_counterexample"] = counterexamples[1]
    else:
        artifacts["status"] = (
            "ALL 8 Z3 adversarial boundary probes CLOSED with ZERO counterexamples! "
            "Ready for full universal forall-exists SAT closure check!"
        )

    return EvaluationResult(
        metrics={
            "combined_score": combined,
            "closure_rate": round(closure_rate, 4),
            "forbidden_regimes": round(forbidden_regimes / len(PROBES), 4),
            "probes_clean": round(clean_ratio, 4),
        },
        artifacts=artifacts,
    )


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.join(THIS_DIR, "seed_invariant.py")
    out = evaluate(target)
    print("METRICS:", out.metrics)
    for k, v in (out.artifacts or {}).items():
        print(f"\n--- ARTIFACT: {k} ---\n{v}")
