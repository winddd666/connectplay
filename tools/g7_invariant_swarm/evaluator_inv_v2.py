"""Flywheel Evaluator v2 for Closable Finite-Window Inductive Invariants on H_4^* (4 x inf).

Upgrades over v1:
  1. EXACT universal Z3 check of Ledger Retirement (u -> v) — 25 pts hard gate (`PROVED_UNSAT` required!).
  2. Persistent Counterexample Bank (`counterexample_bank.json`) regression — every historical
     counterexample harvested by previous flywheel cycles MUST either be excluded by Phi OR admit
     a valid local inductive closure!
  3. 8 deterministic hostile boundary probes + 4 randomized hostile probes (12 total).
"""

from __future__ import annotations

import importlib.util
import json
import os
import random
import sys
import traceback

import z3
from openevolve.evaluation_result import EvaluationResult

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

from audit_invariant_strict import audit_ledger_retirement_exact  # noqa: E402
from evaluator_inv import PROBES, _synthesize_hostile_legal_state  # noqa: E402
from inv_env import (  # noqa: E402
    CENTER_Y,
    H4StripGeometry,
    W,
    Z3StripVars,
    check_base_and_safety,
    check_local_inductive_response,
    cid,
    extract_model_state,
    render_strip_ascii,
)


GEOM = H4StripGeometry(max_pair_dy=3)
BANK_PATH = os.path.join(THIS_DIR, "counterexample_bank.json")
LOCAL_RADIUS = 3
MAX_REWIRE = 1


def _load_invariant(program_path: str):
    spec = importlib.util.spec_from_file_location("candidate_invariant_v2", program_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load module from {program_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.add_window_invariant


def _check_state_satisfies_phi(add_inv_fn, B_set: set[int], W_set: set[int], P_set: set[int]) -> bool:
    s = z3.Solver()
    s.set("timeout", 1000)
    sv = Z3StripVars(GEOM, "chk")
    sv.add_well_formed_constraints(s)
    sv.fix_concrete(s, B_set, W_set, P_set)
    for win in GEOM.windows:
        add_inv_fn(s, GEOM, sv, win)
    return s.check() == z3.sat


def _check_counterexample_bank(add_inv_fn) -> tuple[int, int, list[str]]:
    if not os.path.exists(BANK_PATH):
        return 0, 0, []
    try:
        bank = json.load(open(BANK_PATH, "r", encoding="utf-8"))
    except Exception:
        return 0, 0, []
    if not bank:
        return 0, 0, []

    passed = 0
    fails: list[str] = []
    for idx, entry in enumerate(bank):
        B_set = set(entry["B"])
        W_set = set(entry["W"])
        P_set = set(entry["P"])
        b_move = int(entry["b_move"])
        # Pass if Phi excludes this bad state OR allows a valid local closure after b_move
        if not _check_state_satisfies_phi(add_inv_fn, B_set, W_set, P_set):
            passed += 1
            continue
        st, detail = check_local_inductive_response(
            GEOM, add_inv_fn, B_set, W_set, P_set, b_move, radius=LOCAL_RADIUS, max_rewire=MAX_REWIRE, timeout_ms=2000
        )
        if st == "SAT":
            passed += 1
        else:
            if len(fails) < 2:
                fails.append(
                    f"BANK_REGRESSION #{idx} ({entry.get('tag', 'hist')}): {detail}\n"
                    f"{render_strip_ascii(GEOM, B_set, W_set, P_set, black_move=b_move)}"
                )
    return passed, len(bank), fails


def _synthesize_random_probe(add_inv_fn, seed: int) -> tuple[bool, tuple[set[int], set[int], set[int]] | None]:
    rng = random.Random(seed)
    s = z3.Solver()
    s.set("timeout", 2000)
    sv = Z3StripVars(GEOM, f"rnd_{seed}")
    sv.add_well_formed_constraints(s)
    for win in GEOM.windows:
        add_inv_fn(s, GEOM, sv, win)
    center_cells = [cid(x, CENTER_Y) for x in range(W)]
    center_band = [cid(x, y) for y in range(CENTER_Y - 3, CENTER_Y + 4) for x in range(W)]
    s.add(z3.Or([z3.And(z3.Not(sv.B[c]), z3.Not(sv.W[c]), z3.Not(sv.cell_paired[c])) for c in center_cells]))
    sub = rng.sample(center_band, k=16)
    s.add(z3.PbGe([(sv.B[c], 1) for c in sub], rng.randint(5, 7)))
    s.add(z3.PbLe([(sv.W[c], 1) for c in center_band], rng.randint(2, 5)))
    if s.check() == z3.sat:
        return True, extract_model_state(s.model(), sv)
    return False, None


def evaluate(program_path: str) -> EvaluationResult:
    try:
        add_inv_fn = _load_invariant(program_path)
    except Exception as exc:
        return EvaluationResult(
            metrics={"combined_score": 0.0, "retire_proved": 0.0, "closure_rate": 0.0, "probes_clean": 0.0},
            artifacts={"error": f"Load error: {exc}\n{traceback.format_exc()}"},
        )

    try:
        ok, err = check_base_and_safety(GEOM, add_inv_fn, timeout_ms=3000)
    except Exception as exc:
        return EvaluationResult(
            metrics={"combined_score": 0.0, "retire_proved": 0.0, "closure_rate": 0.0, "probes_clean": 0.0},
            artifacts={"error": f"Z3 encoding error: {exc}\n{traceback.format_exc()}"},
        )
    if not ok:
        return EvaluationResult(
            metrics={"combined_score": 0.0, "retire_proved": 0.0, "closure_rate": 0.0, "probes_clean": 0.0},
            artifacts={"soundness_failure": err},
        )

    # Gate 1: EXACT Universal Ledger Retirement Check (25 pts)
    ret_status, ret_detail = audit_ledger_retirement_exact(GEOM, add_inv_fn, timeout_ms=25000)
    retire_proved = 1.0 if ret_status == "PROVED_UNSAT" else 0.0

    # Gate 2: Persistent Counterexample Bank Regression
    bank_pass, bank_total, bank_fails = _check_counterexample_bank(add_inv_fn)
    bank_ratio = (bank_pass / bank_total) if bank_total > 0 else 1.0

    # Gate 3: 8 Fixed + 4 Randomized Hostile Boundary Probes
    total_checks = 0
    closed_checks = 0
    probes_clean = 0
    timeouts = 0
    counterexamples: list[str] = []
    probe_lines: list[str] = []

    all_probes = [(p, None) for p in PROBES] + [(f"rand_{sd}", sd) for sd in (101, 202, 303, 404)]
    for pname, rseed in all_probes:
        if rseed is None:
            found, st, note = _synthesize_hostile_legal_state(add_inv_fn, pname, timeout_ms=2000)
        else:
            found, st = _synthesize_random_probe(add_inv_fn, rseed)
            note = "UNSAT" if not found else ""

        if not found:
            if note.startswith("UNSAT"):
                probes_clean += 1
                probe_lines.append(f"  - {pname:<22} FORBIDDEN_BY_INVARIANT")
            else:
                timeouts += 1
                probe_lines.append(f"  - {pname:<22} TIMEOUT")
            continue

        assert st is not None
        B_set, W_set, P_set = st
        paired = {u for pid in P_set for u in GEOM.cand_pairs[pid]}
        uncomm = [cid(x, CENTER_Y) for x in range(W) if cid(x, CENTER_Y) not in B_set and cid(x, CENTER_Y) not in W_set and cid(x, CENTER_Y) not in paired]
        p_fail = False
        p_ok = 0
        for b_move in uncomm:
            total_checks += 1
            status, detail = check_local_inductive_response(
                GEOM, add_inv_fn, B_set, W_set, P_set, b_move, radius=LOCAL_RADIUS, max_rewire=MAX_REWIRE, timeout_ms=2000
            )
            if status == "SAT":
                closed_checks += 1
                p_ok += 1
            elif status == "UNSAT":
                p_fail = True
                if len(counterexamples) < 2:
                    counterexamples.append(
                        f"COUNTEREXAMPLE [{pname}] {detail} (|B|={len(B_set)}, |W|={len(W_set)}, |P|={len(P_set)})\n"
                        f"{render_strip_ascii(GEOM, B_set, W_set, P_set, black_move=b_move)}"
                    )
            else:
                timeouts += 1
        if not p_fail and uncomm:
            probes_clean += 1
            probe_lines.append(f"  - {pname:<22} CLOSED ({p_ok}/{len(uncomm)})")
        else:
            probe_lines.append(f"  - {pname:<22} BROKEN ({p_ok}/{len(uncomm)})")

    closure_rate = (closed_checks / total_checks) if total_checks > 0 else 1.0
    clean_ratio = probes_clean / len(all_probes)

    # Tiered score (0 .. 100):
    # Base+Safety: 10 | Exact Ledger Retirement UNSAT: 25 | Bank: 10 | Closure rate: 35 | Clean probes: 20
    combined = (
        10.0
        + 25.0 * retire_proved
        + 10.0 * bank_ratio
        + 35.0 * closure_rate
        + 20.0 * clean_ratio
    )
    if timeouts > 0:
        combined -= min(5.0, 1.0 * timeouts)
    combined = round(max(0.0, min(100.0, combined)), 4)

    artifacts: dict[str, str] = {
        "cegis_v2_summary": (
            f"Score={combined:.2f}/100 | ledger_retirement={ret_status} | bank={bank_pass}/{bank_total} "
            f"| probes_clean={probes_clean}/{len(all_probes)} | move_closure={closed_checks}/{total_checks} ({closure_rate:.3f}) "
            f"| timeouts={timeouts}\n" + "\n".join(probe_lines)
        )
    }
    if ret_status != "PROVED_UNSAT":
        artifacts["ledger_retirement_counterexample"] = ret_detail
    if bank_fails:
        artifacts["bank_regression_failure"] = bank_fails[0]
    if counterexamples:
        artifacts["primary_counterexample"] = counterexamples[0]
        if len(counterexamples) > 1:
            artifacts["secondary_counterexample"] = counterexamples[1]

    return EvaluationResult(
        metrics={
            "combined_score": combined,
            "retire_proved": retire_proved,
            "closure_rate": round(closure_rate, 4),
            "probes_clean": round(clean_ratio, 4),
        },
        artifacts=artifacts,
    )


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.join(THIS_DIR, "seed_invariant_v2.py")
    out = evaluate(target)
    print("METRICS:", out.metrics)
    for k, v in (out.artifacts or {}).items():
        print(f"\n--- ARTIFACT: {k} ---\n{v}")
