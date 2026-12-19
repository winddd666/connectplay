"""OpenEvolve evaluator for H_4^* (4 x inf) Persistent Local Pairing Ledger policies."""

from __future__ import annotations

import importlib.util
import os
import sys
import traceback

from openevolve.evaluation_result import EvaluationResult

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

from h4_env import H4Torus, run_match  # noqa: E402


# Pre-build tori once per worker process
TORUS_20 = H4Torus(L=20)
TORUS_16 = H4Torus(L=16)

SUITE = [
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


def _load_policy(program_path: str):
    spec = importlib.util.spec_from_file_location("candidate_policy", program_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load module from {program_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "choose_response_and_pairs"):
        raise AttributeError("Missing function `choose_response_and_pairs`")
    return mod.choose_response_and_pairs


def evaluate(program_path: str) -> EvaluationResult:
    try:
        policy_fn = _load_policy(program_path)
    except Exception as exc:
        return EvaluationResult(
            metrics={
                "combined_score": 0.0,
                "survival_rate": 0.0,
                "pass_count": 0.0,
                "max_window8_es": 99.0,
                "locality_score": 0.0,
                "ledger_density": 0.0,
            },
            artifacts={"error": f"Import/Load error: {exc}\n{traceback.format_exc()}"},
        )

    results = []
    for torus, scenario, max_plies, seed in SUITE:
        res = run_match(
            torus=torus,
            policy_fn=policy_fn,
            scenario=scenario,
            max_plies=max_plies,
            max_radius=MAX_RADIUS,
            max_rewire=MAX_REWIRE,
            seed=seed,
        )
        results.append(res)

    n = len(results)
    survival_rate = sum(r["survived"] / r["max_plies"] for r in results) / n
    pass_count = sum(1 for r in results if r["passed"])
    worst_win_es = max(r["max_window8_es"] for r in results)
    avg_win_es = sum(r["max_window8_es"] for r in results) / n
    worst_s1 = max(r["worst_s1"] for r in results)
    worst_s2 = max(r["worst_s2"] for r in results)
    max_used_rad = max(r["max_used_radius"] for r in results)
    avg_pairs_ratio = sum(r["avg_pairs"] / (SUITE[i][0].N / 2.0) for i, r in enumerate(results)) / n

    # Check if any scenario failed due to contract violation (exception / illegal pair / radius)
    contract_violations = [
        r for r in results if r["fail_reason"] and not r["fail_reason"].startswith("BLACK_WINS")
    ]
    if contract_violations:
        first_v = contract_violations[0]
        return EvaluationResult(
            metrics={
                "combined_score": 0.01 * survival_rate,
                "survival_rate": round(survival_rate, 4),
                "pass_count": float(pass_count),
                "max_window8_es": round(worst_win_es, 4),
                "locality_score": 0.0,
                "ledger_density": round(min(1.0, avg_pairs_ratio), 4),
            },
            artifacts={
                "contract_violation": first_v["diag"],
                "summary": f"Contract violation in {len(contract_violations)}/{n} scenarios: {first_v['fail_reason']}",
            },
        )

    # Smooth tiered fitness (0 .. 100):
    # 1) Survival & pass completion: up to 60 pts
    survival_pts = 48.0 * survival_rate + 12.0 * (pass_count / n)

    # 2) Residual uncovered ES suppression in every 4x8 window: up to 28 pts
    # Lower worst_win_es and fewer naked size-1 / size-2 threats are strongly rewarded
    es_term = max(0.0, 1.0 - min(worst_win_es, 4.0) / 4.0)
    avg_es_term = max(0.0, 1.0 - min(avg_win_es, 3.0) / 3.0)
    threat_penalty = min(1.0, 0.35 * worst_s1 + 0.06 * worst_s2)
    es_pts = (16.0 * es_term + 12.0 * avg_es_term) * (1.0 - 0.5 * threat_penalty)

    # 3) Locality compactness bonus (smaller radius = easier Step 2 SAT/GFP closure): up to 12 pts
    locality_score = max(0.0, min(1.0, (MAX_RADIUS + 1 - max_used_rad) / float(MAX_RADIUS)))
    locality_pts = 12.0 * locality_score * survival_rate

    combined = round(survival_pts + es_pts + locality_pts, 4)

    # Build concise, high-signal counterexample artifacts for LLM feedback
    failed = [r for r in results if not r["passed"]]
    artifacts: dict[str, str] = {}
    summary_lines = [
        f"Score={combined:.2f}/100 | passed={pass_count}/{n} | survival={survival_rate:.3f} "
        f"| worst_win8_ES={worst_win_es:.3f} (avg={avg_win_es:.3f}) | worst_s1={worst_s1} | worst_s2={worst_s2} "
        f"| max_radius={max_used_rad}/{MAX_RADIUS} | avg_ledger_density={avg_pairs_ratio:.3f}"
    ]
    for r in results:
        tag = "PASS" if r["passed"] else f"FAIL@{r['survived']+1}"
        summary_lines.append(
            f"  - {r['scenario']:<20} {tag:<9} win8_ES={r['max_window8_es']:.3f} s1={r['worst_s1']} s2={r['worst_s2']} rad={r['max_used_radius']} rew={r['total_rewires']}"
        )
    artifacts["benchmark_summary"] = "\n".join(summary_lines)

    if failed:
        # Sort by earliest failure so LLM fixes the most glaring vulnerability first
        failed.sort(key=lambda r: r["survived"])
        artifacts["primary_counterexample"] = failed[0]["diag"]
        if len(failed) > 1:
            artifacts["secondary_counterexample"] = failed[1]["diag"]
    else:
        # All scenarios passed! Give feedback on the tightest window to push ES even lower
        tightest = max(results, key=lambda r: r["max_window8_es"])
        artifacts["improvement_target"] = (
            f"All {n}/{n} scenarios SURVIVED! Tightest scenario is {tightest['scenario']} "
            f"(max_window8_es={tightest['max_window8_es']:.4f}, worst_s1={tightest['worst_s1']}, "
            f"worst_s2={tightest['worst_s2']}, max_radius={tightest['max_used_radius']}). "
            f"Next objective: drive max_window8_es well below 0.50 with zero size-1 threats and smaller radius."
        )

    return EvaluationResult(
        metrics={
            "combined_score": combined,
            "survival_rate": round(survival_rate, 4),
            "pass_count": float(pass_count),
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
