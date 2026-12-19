"""Round-3 Evaluator for H_4^* (4 x inf):
- 10 scenarios (including historical free-stone shield & d3+outer_h4 squeeze)
- Stage-2 C++ vct_t32 residual-hypergraph falsifier upgraded to `max_prep=3, vcf_depth=12`
- Stronger pressure on worst 4x8 sliding-window uncovered ES (< 1.0 target) and pair radius <= 4
"""

from __future__ import annotations

import importlib.util
import os
import sys
import traceback

from openevolve.evaluation_result import EvaluationResult

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

from evaluator_v2 import BASE_SUITE, _run_historical_stress  # noqa: E402
from h4_env import (  # noqa: E402
    GameState,
    H4Torus,
    _score_black_candidates,
    run_match,
    validate_and_apply_breaker,
)
from vct_oracle import probe_residual_vct  # noqa: E402


TORUS_20 = H4Torus(L=20)
TORUS_16 = H4Torus(L=16)

MAX_RADIUS = 4
MAX_REWIRE = 2


def _run_vct_stage2_prep3(policy_fn) -> tuple[float, list[str]]:
    """Run vct_t32 (max_prep=3, vcf_depth=12) on residual uncovered hypergraphs."""
    probe_scenarios = [
        (TORUS_16, "dual_center_atk2", [10, 18, 24]),
        (TORUS_20, "greedy_uncovered", [12, 20, 28]),
        (TORUS_20, "ledger_burn_v7", [14, 22]),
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
                is_win, diag = probe_residual_vct(
                    state, max_prep=3, vcf_depth=12, max_nodes=350_000, timeout_sec=3.5
                )
                if is_win:
                    vct_fails.append(f"[{scenario} L={L} @ply={ply}] {diag}")
                else:
                    survived_probes += 1

    if total_probes == 0:
        return 0.0, vct_fails
    return survived_probes / total_probes, vct_fails


def _load_policy(program_path: str):
    spec = importlib.util.spec_from_file_location("candidate_policy_v3", program_path)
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

    # 1) Stage 1 survival (0 .. 35)
    survival_pts = 27.0 * survival_rate + 8.0 * (pass_count / n)

    # 2) Stage 2 C++ vct_t32 (max_prep=3) gate (0 .. 30)
    vct_pass_rate = 0.0
    vct_fails: list[str] = []
    vct_pts = 0.0
    if survival_rate >= 0.85:
        vct_pass_rate, vct_fails = _run_vct_stage2_prep3(policy_fn)
        vct_pts = 30.0 * vct_pass_rate

    # 3) Sliding 4x8 window residual ES compression (0 .. 25)
    # Strongly reward driving worst_win_es from ~2.2 down toward < 1.0 and cutting worst_s2
    es_term = max(0.0, 1.0 - min(worst_win_es, 3.0) / 3.0)
    avg_es_term = max(0.0, 1.0 - min(avg_win_es, 2.5) / 2.5)
    threat_penalty = min(1.0, 0.45 * worst_s1 + 0.08 * worst_s2)
    es_pts = (15.0 * es_term + 10.0 * avg_es_term) * (1.0 - 0.55 * threat_penalty)

    # 4) Strict locality compactness (0 .. 10): rad <= 4 gets >= 0.25, rad <= 2 gets 1.0, rad > 4 gets 0.0
    if max_used_rad > MAX_RADIUS:
        locality_score = 0.0
    else:
        locality_score = max(0.0, min(1.0, (MAX_RADIUS + 1 - max_used_rad) / float(MAX_RADIUS)))
    locality_pts = 10.0 * locality_score * survival_rate

    combined = round(survival_pts + vct_pts + es_pts + locality_pts, 4)

    artifacts: dict[str, str] = {}
    summary = [
        f"Score={combined:.2f}/100 | passed={pass_count}/{n} | survival={survival_rate:.3f} "
        f"| vct_prep3_pass={vct_pass_rate:.3f} | worst_win8_ES={worst_win_es:.3f} (avg={avg_win_es:.3f}) "
        f"| s1={worst_s1} s2={worst_s2} | rad={max_used_rad}/{MAX_RADIUS} | ledger_dens={avg_pairs_ratio:.3f}"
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
        artifacts["vct_prep3_counterexamples"] = (
            "Stage-2 C++ vct_t32 (max_prep=3) found EXACT Maker winning VCT lines in the residual uncovered hypergraph!\n"
            + "\n".join(vct_fails[:3])
        )
    elif pass_count == n and vct_pass_rate >= 1.0:
        tightest = max(results, key=lambda r: r["max_window8_es"])
        artifacts["next_frontier_target"] = (
            f"10/10 survived & 100% vct_t32(prep=3) passed! Now tighten the invariant for Step-2 SAT/GFP closure:\n"
            f"1) Drive worst_win8_ES ({worst_win_es:.3f}, tightest={tightest['scenario']}) below 1.2 -> 0.8 by locking cleaner non-poison pairs.\n"
            f"2) Keep max_used_radius <= 4 (currently {max_used_rad}) and reduce worst_s2 ({worst_s2}) to <= 1."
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
