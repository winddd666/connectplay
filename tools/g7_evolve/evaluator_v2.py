"""Round-2 Evaluator for H_4^* (4 x inf) with Historical Regression + Stage-2 vct_t32 Oracle.

Upgrades over v1 evaluator:
1. Adds historical Track-inspired stress scenarios:
   - `free_stone_shield_y12`: starts with 2 free Black stones on center cells (1,10),(2,10),
     inspired by the verified Boundary Free-Stone Shield lemma.
   - `d3_outer_h4_squeeze`: focuses alternating diagonal + outer-column H4 + V7 pressure
     (reproducing the fatal obstruction from Tracks 46/47/49).
2. Stage-2 VCT Gate (`vct_t32` C++ 128-bit falsifier):
   - For candidates achieving >= 0.85 survival on Stage 1, probes snapshots at plies 10, 18, 26
     on the residual uncovered hypergraph (edges not hit by White and not containing any pair in P).
   - Any VCT win by Black penalizes the score and feeds the exact VCT attack line back to the LLM.
"""

from __future__ import annotations

import importlib.util
import os
import random
import sys
import traceback

from openevolve.evaluation_result import EvaluationResult

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

from h4_env import (  # noqa: E402
    GameState,
    H4Torus,
    W,
    _score_black_candidates,
    cell_id,
    run_match,
    validate_and_apply_breaker,
)
from vct_oracle import probe_residual_vct  # noqa: E402


TORUS_20 = H4Torus(L=20)
TORUS_16 = H4Torus(L=16)

BASE_SUITE = [
    (TORUS_20, "dual_center_atk2", 38, 0),
    (TORUS_20, "dual_center_shift", 38, 1),
    (TORUS_20, "tri_center_stretch", 38, 2),
    (TORUS_20, "greedy_uncovered", 38, 3),
    (TORUS_20, "ledger_burn_v7", 38, 4),
    (TORUS_20, "random_strong", 38, 42),
    (TORUS_16, "dual_center_atk2", 30, 5),
    (TORUS_16, "greedy_uncovered", 30, 6),
]

MAX_RADIUS = 4
MAX_REWIRE = 2


def _run_historical_stress(
    torus: H4Torus,
    policy_fn,
    mode: str,
    max_plies: int = 34,
) -> dict:
    """Historical regression stress tests grounded in Tracks 33/41/45/46/47/49."""
    state = GameState(torus=torus)
    L = torus.L

    if mode == "free_stone_shield_y12":
        # Pre-place 2 free Black center stones at y=10 (x=1, x=2)
        state.black |= 1 << cell_id(1, 10, L)
        state.black |= 1 << cell_id(2, 10, L)

    max_win_es = 0.0
    max_used_radius = 0
    total_rewires = 0
    ledger_sizes: list[int] = []
    worst_s1 = 0
    worst_s2 = 0
    fail_reason = ""
    fail_ply = -1

    for ply in range(max_plies):
        if (state.black | state.white).bit_count() >= torus.N - 2:
            break
        if mode == "free_stone_shield_y12":
            focus = [10] if (ply % 2 == 0) else [0]
            b_move = _score_black_candidates(state, focus_ys=focus, prefer_uncommitted=1.3, vertical_bonus=1.25)
        else:  # d3_outer_h4_squeeze
            # Hammer adjacent diagonal + horizontal + vertical zone around y=6 and y=13
            focus = [6] if (ply % 3 != 2) else [13]
            b_move = _score_black_candidates(state, focus_ys=focus, prefer_uncommitted=1.4, vertical_bonus=1.35)

        if b_move < 0:
            break
        ok, err, _w, u_rad, rew = validate_and_apply_breaker(
            state, b_move, policy_fn, max_radius=MAX_RADIUS, max_rewire=MAX_REWIRE
        )
        max_used_radius = max(max_used_radius, u_rad)
        total_rewires += rew
        if not ok:
            fail_reason = err
            fail_ply = ply + 1
            break

        _, win_es, s1, s2, _ = state.uncovered_edge_stats()
        max_win_es = max(max_win_es, win_es)
        worst_s1 = max(worst_s1, s1)
        worst_s2 = max(worst_s2, s2)
        ledger_sizes.append(len(state.ledger) // 2)

    survived = max_plies if fail_ply < 0 else fail_ply - 1
    avg_pairs = (sum(ledger_sizes) / len(ledger_sizes)) if ledger_sizes else 0.0
    _, final_win_es, _, _, worst_y = state.uncovered_edge_stats()
    diag = ""
    if fail_reason:
        focus_y = (state.history[-1][0] // W) if state.history else worst_y
        diag = (
            f"Scenario={mode} FAILED at ply {fail_ply}/{max_plies}: {fail_reason}\n"
            f"Recent moves (b,w): {state.history[-6:]}\n"
            f"max_window8_es={max_win_es:.4f}, worst_s1={worst_s1}, worst_s2={worst_s2}\n"
            f"{state.render_ascii(focus_y=focus_y, radius=5)}"
        )

    return {
        "scenario": mode,
        "survived": survived,
        "max_plies": max_plies,
        "passed": fail_ply < 0,
        "fail_reason": fail_reason,
        "max_window8_es": max_win_es,
        "final_window8_es": final_win_es,
        "worst_s1": worst_s1,
        "worst_s2": worst_s2,
        "max_used_radius": max_used_radius,
        "avg_pairs": avg_pairs,
        "total_rewires": total_rewires,
        "diag": diag,
    }


def _run_vct_stage2(policy_fn) -> tuple[float, list[str]]:
    """Run vct_t32 residual-hypergraph falsification at snapshots along strong matches."""
    probe_scenarios = [
        (TORUS_16, "dual_center_atk2", [10, 18, 24]),
        (TORUS_20, "greedy_uncovered", [12, 20, 28]),
        (TORUS_20, "ledger_burn_v7", [12, 20]),
    ]
    total_probes = 0
    survived_probes = 0
    vct_fails: list[str] = []

    for torus, scenario, checkpoints in probe_scenarios:
        state = GameState(torus=torus)
        L = torus.L
        max_p = max(checkpoints)
        for ply in range(1, max_p + 1):
            if scenario == "dual_center_atk2":
                focus = [3] if ((ply - 1) % 2 == 0) else [(3 + L // 2) % L]
                b_move = _score_black_candidates(state, focus_ys=focus, prefer_uncommitted=1.25, vertical_bonus=1.2)
            elif scenario == "ledger_burn_v7":
                burn = 0.45 if ((ply - 1) % 3 == 1) else 0.0
                b_move = _score_black_candidates(state, focus_ys=None, prefer_uncommitted=1.05, vertical_bonus=1.6, ledger_burn_bonus=burn)
            else:
                b_move = _score_black_candidates(state, focus_ys=None, prefer_uncommitted=1.35, vertical_bonus=1.15)
            if b_move < 0:
                break
            ok, _, _, _, _ = validate_and_apply_breaker(
                state, b_move, policy_fn, max_radius=MAX_RADIUS, max_rewire=MAX_REWIRE
            )
            if not ok:
                break
            if ply in checkpoints:
                total_probes += 1
                is_win, diag = probe_residual_vct(state, max_prep=2, vcf_depth=10, max_nodes=200_000, timeout_sec=2.5)
                if is_win:
                    vct_fails.append(f"[{scenario} L={L} @ply={ply}] {diag}")
                else:
                    survived_probes += 1

    if total_probes == 0:
        return 0.0, vct_fails
    return survived_probes / total_probes, vct_fails


def _load_policy(program_path: str):
    spec = importlib.util.spec_from_file_location("candidate_policy_v2", program_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load module from {program_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.choose_response_and_pairs


def evaluate(program_path: str) -> EvaluationResult:
    try:
        policy_fn = _load_policy(program_path)
    except Exception as exc:
        return EvaluationResult(
            metrics={
                "combined_score": 0.0,
                "survival_rate": 0.0,
                "vct_pass_rate": 0.0,
                "max_window8_es": 99.0,
                "locality_score": 0.0,
                "ledger_density": 0.0,
            },
            artifacts={"error": f"Import/Load error: {exc}\n{traceback.format_exc()}"},
        )

    results = []
    for torus, scenario, max_plies, seed in BASE_SUITE:
        results.append(
            run_match(
                torus=torus,
                policy_fn=policy_fn,
                scenario=scenario,
                max_plies=max_plies,
                max_radius=MAX_RADIUS,
                max_rewire=MAX_REWIRE,
                seed=seed,
            )
        )
    results.append(_run_historical_stress(TORUS_20, policy_fn, "free_stone_shield_y12", max_plies=34))
    results.append(_run_historical_stress(TORUS_20, policy_fn, "d3_outer_h4_squeeze", max_plies=34))

    n = len(results)
    survival_rate = sum(r["survived"] / r["max_plies"] for r in results) / n
    pass_count = sum(1 for r in results if r["passed"])
    worst_win_es = max(r["max_window8_es"] for r in results)
    avg_win_es = sum(r["max_window8_es"] for r in results) / n
    worst_s1 = max(r["worst_s1"] for r in results)
    worst_s2 = max(r["worst_s2"] for r in results)
    max_used_rad = max(r["max_used_radius"] for r in results)
    avg_pairs_ratio = sum(r["avg_pairs"] / 40.0 for r in results) / n

    contract_violations = [
        r for r in results if r["fail_reason"] and not r["fail_reason"].startswith("BLACK_WINS")
    ]
    if contract_violations:
        first_v = contract_violations[0]
        return EvaluationResult(
            metrics={
                "combined_score": 0.01 * survival_rate,
                "survival_rate": round(survival_rate, 4),
                "vct_pass_rate": 0.0,
                "max_window8_es": round(worst_win_es, 4),
                "locality_score": 0.0,
                "ledger_density": round(min(1.0, avg_pairs_ratio), 4),
            },
            artifacts={"contract_violation": first_v["diag"]},
        )

    # Stage 1 score (0 .. 65)
    survival_pts = 35.0 * survival_rate + 10.0 * (pass_count / n)
    es_term = max(0.0, 1.0 - min(worst_win_es, 4.0) / 4.0)
    avg_es_term = max(0.0, 1.0 - min(avg_win_es, 3.0) / 3.0)
    threat_penalty = min(1.0, 0.35 * worst_s1 + 0.06 * worst_s2)
    es_pts = (11.0 * es_term + 9.0 * avg_es_term) * (1.0 - 0.5 * threat_penalty)
    stage1_pts = survival_pts + es_pts

    # Stage 2 VCT Gate (0 .. 25): only triggered once Stage 1 survival >= 0.85
    vct_pass_rate = 0.0
    vct_fails: list[str] = []
    vct_pts = 0.0
    if survival_rate >= 0.85:
        vct_pass_rate, vct_fails = _run_vct_stage2(policy_fn)
        vct_pts = 25.0 * vct_pass_rate

    # Locality bonus (0 .. 10)
    locality_score = max(0.0, min(1.0, (MAX_RADIUS + 1 - max_used_rad) / float(MAX_RADIUS)))
    locality_pts = 10.0 * locality_score * survival_rate

    combined = round(stage1_pts + vct_pts + locality_pts, 4)

    artifacts: dict[str, str] = {}
    summary = [
        f"Score={combined:.2f}/100 | passed={pass_count}/{n} | survival={survival_rate:.3f} "
        f"| vct_pass_rate={vct_pass_rate:.3f} | worst_win8_ES={worst_win_es:.3f} | s1={worst_s1} s2={worst_s2} | rad={max_used_rad}/{MAX_RADIUS}"
    ]
    for r in results:
        tag = "PASS" if r["passed"] else f"FAIL@{r['survived']+1}"
        summary.append(
            f"  - {r['scenario']:<22} {tag:<9} win8_ES={r['max_window8_es']:.3f} s1={r['worst_s1']} s2={r['worst_s2']} rad={r['max_used_radius']}"
        )
    artifacts["benchmark_summary"] = "\n".join(summary)

    failed = [r for r in results if not r["passed"]]
    if failed:
        failed.sort(key=lambda r: r["survived"])
        artifacts["primary_counterexample"] = failed[0]["diag"]
    if vct_fails:
        artifacts["vct_counterexamples"] = (
            "Stage-2 C++ vct_t32 found EXACT Maker winning VCT lines in the residual uncovered hypergraph!\n"
            + "\n".join(vct_fails[:3])
        )

    return EvaluationResult(
        metrics={
            "combined_score": combined,
            "survival_rate": round(survival_rate, 4),
            "vct_pass_rate": round(vct_pass_rate, 4),
            "max_window8_es": round(worst_win_es, 4),
            "locality_score": round(locality_score, 4),
            "ledger_density": round(min(1.0, avg_pairs_ratio), 4),
        },
        artifacts=artifacts,
    )


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.join(THIS_DIR, "seed_policy.py")
    out = evaluate(target)
    print("METRICS:", out.metrics)
    for k, v in (out.artifacts or {}).items():
        print(f"\n--- ARTIFACT: {k} ---\n{v}")
