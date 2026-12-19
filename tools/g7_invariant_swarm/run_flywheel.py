"""Automated CEGIS Flywheel Runner for H_4^* Finite-Window Inductive Invariants.

One cycle does:
  1. Run OpenEvolve Swarm against `evaluator_inv_v2.py` (which includes the persistent
     `counterexample_bank.json` + exact universal ledger-retirement Z3 UNSAT check).
  2. Automatically run the strict Z3 auditor (35 randomized hostile trials + exact retirement check)
     on the winning `best_program.py`.
  3. Automatically harvest any newly discovered counterexamples into `counterexample_bank.json`
     so the next flywheel cycle can NEVER repeat the same blind spot!
"""

from __future__ import annotations

import glob
import json
import os
import random
import signal
import subprocess
import sys
import time

import z3

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

from audit_invariant_strict import audit_ledger_retirement_exact, load_inv  # noqa: E402
from inv_env import (  # noqa: E402
    CENTER_Y,
    H4StripGeometry,
    W,
    Z3StripVars,
    check_local_inductive_response,
    cid,
    extract_model_state,
)

BANK_PATH = os.path.join(THIS_DIR, "counterexample_bank.json")
VENV_BIN = "/home/xzq/projects/connectplay/.venv/bin"


def harvest_new_counterexamples(best_path: str, n_trials: int = 35, seed_base: int = 9000) -> tuple[str, int, int, int]:
    geom = H4StripGeometry(max_pair_dy=3)
    add_inv_fn = load_inv(best_path)

    ret_status, _ = audit_ledger_retirement_exact(geom, add_inv_fn, timeout_ms=60000)

    bank = []
    if os.path.exists(BANK_PATH):
        try:
            bank = json.load(open(BANK_PATH, "r", encoding="utf-8"))
        except Exception:
            bank = []

    seen_keys = {(tuple(sorted(e["B"])), tuple(sorted(e["W"])), tuple(sorted(e["P"])), e["b_move"]) for e in bank}
    rng = random.Random(seed_base)
    center_cells = [cid(x, CENTER_Y) for x in range(W)]
    center_band = [cid(x, y) for y in range(CENTER_Y - 3, CENTER_Y + 4) for x in range(W)]

    added = 0
    closed = 0
    total = 0

    for t in range(n_trials):
        s = z3.Solver()
        s.set("timeout", 2000)
        sv = Z3StripVars(geom, f"harv_{t}")
        sv.add_well_formed_constraints(s)
        for win in geom.windows:
            add_inv_fn(s, geom, sv, win)
        s.add(z3.Or([z3.And(z3.Not(sv.B[c]), z3.Not(sv.W[c]), z3.Not(sv.cell_paired[c])) for c in center_cells]))
        sub = rng.sample(center_band, k=16)
        s.add(z3.PbGe([(sv.B[c], 1) for c in sub], rng.randint(5, 8)))
        s.add(z3.PbLe([(sv.W[c], 1) for c in center_band], rng.randint(2, 6)))
        if s.check() != z3.sat:
            continue
        B_set, W_set, P_set = extract_model_state(s.model(), sv)
        paired = {u for pid in P_set for u in geom.cand_pairs[pid]}
        uncomm = [c for c in center_cells if c not in B_set and c not in W_set and c not in paired]
        for b_move in uncomm:
            total += 1
            st, _ = check_local_inductive_response(geom, add_inv_fn, B_set, W_set, P_set, b_move, radius=3, max_rewire=1, timeout_ms=2000)
            if st == "SAT":
                closed += 1
            elif st == "UNSAT":
                key = (tuple(sorted(B_set)), tuple(sorted(W_set)), tuple(sorted(P_set)), b_move)
                if key not in seen_keys and added < 6:
                    seen_keys.add(key)
                    bank.append({
                        "tag": f"harvest_t{t}",
                        "B": sorted(B_set),
                        "W": sorted(W_set),
                        "P": sorted(P_set),
                        "b_move": b_move,
                    })
                    added += 1

    with open(BANK_PATH, "w", encoding="utf-8") as f:
        json.dump(bank, f, indent=2)
    return ret_status, closed, total, added


def main() -> None:
    cycle_name = sys.argv[1] if len(sys.argv) > 1 else "cycle_01"
    seed_prog = sys.argv[2] if len(sys.argv) > 2 else os.path.join(THIS_DIR, "seed_invariant_v2.py")
    iters = sys.argv[3] if len(sys.argv) > 3 else "40"

    out_dir = os.path.join(THIS_DIR, "runs", f"flywheel_{cycle_name}")
    os.makedirs(os.path.dirname(out_dir), exist_ok=True)

    cmd = [
        os.path.join(VENV_BIN, "openevolve-run"),
        seed_prog,
        os.path.join(THIS_DIR, "evaluator_inv_v2.py"),
        "--config",
        os.path.join(THIS_DIR, "config_inv_v2.yaml"),
        "--output",
        out_dir,
        "--iterations",
        str(iters),
    ]
    print(f"=== FLYWHEEL {cycle_name}: Launching OpenEvolve ({iters} iters, auto-stop >= 99.9) ===", flush=True)
    proc = subprocess.Popen(cmd)
    early_best_prog: str | None = None
    while proc.poll() is None:
        time.sleep(5)
        cps = sorted(
            glob.glob(os.path.join(out_dir, "checkpoints", "checkpoint_*")),
            key=lambda p: int(p.rsplit("_", 1)[1]),
        )
        if cps:
            info_path = os.path.join(cps[-1], "best_program_info.json")
            if os.path.exists(info_path):
                try:
                    info = json.load(open(info_path, "r", encoding="utf-8"))
                    sc = float(info.get("metrics", {}).get("combined_score", 0.0))
                    if sc >= 99.9:
                        print(f"=== FLYWHEEL {cycle_name}: EARLY STOP! Hit score={sc:.4f} at {os.path.basename(cps[-1])} ===", flush=True)
                        early_best_prog = os.path.join(cps[-1], "best_program.py")
                        proc.send_signal(signal.SIGTERM)
                        try:
                            proc.wait(timeout=15)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                        break
                except Exception:
                    pass

    best_prog = os.path.join(out_dir, "best", "best_program.py")
    if not os.path.exists(best_prog) and early_best_prog and os.path.exists(early_best_prog):
        best_prog = early_best_prog
    print(f"\n=== FLYWHEEL {cycle_name}: Running Strict Z3 Audit & Counterexample Harvesting on {best_prog} ===", flush=True)
    ret_status, closed, total, added = harvest_new_counterexamples(best_prog, n_trials=35)
    print(
        f"FLYWHEEL_AUDIT_DONE | cycle={cycle_name} | ledger_retirement={ret_status} "
        f"| 35-trial_closure={closed}/{total} | newly_harvested_counterexamples={added}",
        flush=True,
    )


if __name__ == "__main__":
    main()
