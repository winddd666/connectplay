"""Autonomous Overnight CEGIS Flywheel Controller for H_4^* (4 x inf) Inductive Invariants.

Runs cycles automatically until ANY stop condition triggers:
  1. Wall-clock deadline: 09:00:00 Asia/Shanghai (exact unix timestamp check).
  2. Credit safety floor: Account 2 Shared credits left < MIN_CREDITS_FLOOR (1500).
  3. Breakthrough achieved: A candidate passes PROVED_UNSAT ledger retirement + 100-trial
     4x11 bombardment (100%) + full leak-free 4x19 (13-window) strict Z3 audit (100%)!
"""

from __future__ import annotations

import datetime
import json
import os
import random
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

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
from run_flywheel import BANK_PATH, VENV_BIN, harvest_new_counterexamples  # noqa: E402

LOG_MD = os.path.join(THIS_DIR, "FLYWHEEL_LOG.md")
QUOTAS_JSON = "/home/xzq/.local/share/magpie/config/magpie/quotas.json"
MIN_CREDITS_FLOOR = 1500
MAX_BANK_SIZE = 20
ITERS_PER_CYCLE = 30
AUDIT_TRIALS = 40


def now_bj() -> datetime.datetime:
    return datetime.datetime.now(ZoneInfo("Asia/Shanghai"))


def get_deadline_bj() -> datetime.datetime:
    now = now_bj()
    target = now.replace(hour=9, minute=0, second=0, microsecond=0)
    if target <= now:
        target += datetime.timedelta(days=1)
    return target


def get_account2_credits_left() -> int | None:
    try:
        q = json.load(open(QUOTAS_JSON, "r", encoding="utf-8"))
        for k, v in q.items():
            if "241880457" in k:
                for w in v.get("quota", {}).get("windows", []):
                    if w.get("name") == "Shared credits":
                        return int(w.get("limit", 0) - w.get("amount", 0))
    except Exception:
        return None
    return None


def trim_bank_if_needed() -> int:
    if not os.path.exists(BANK_PATH):
        return 0
    try:
        bank = json.load(open(BANK_PATH, "r", encoding="utf-8"))
    except Exception:
        return 0
    if len(bank) > MAX_BANK_SIZE:
        bank = bank[-MAX_BANK_SIZE:]
        with open(BANK_PATH, "w", encoding="utf-8") as f:
            json.dump(bank, f, indent=2)
    return len(bank)


def log_md(line: str) -> None:
    ts = now_bj().strftime("%Y-%m-%d %H:%M:%S CST")
    entry = f"- `[{ts}]` {line}\n"
    with open(LOG_MD, "a", encoding="utf-8") as f:
        f.write(entry)
    print(entry, end="", flush=True)


def run_deep_100_trial_audit(best_path: str, seed_base: int) -> tuple[int, int]:
    """Deep 100-trial hostile Z3 audit when a candidate achieves 100% on 40 trials."""
    geom = H4StripGeometry(max_pair_dy=3)
    add_inv_fn = load_inv(best_path)
    rng = random.Random(seed_base)
    center_cells = [cid(x, CENTER_Y) for x in range(W)]
    center_band = [cid(x, y) for y in range(CENTER_Y - 3, CENTER_Y + 4) for x in range(W)]

    closed = 0
    total = 0
    for t in range(100):
        s = z3.Solver()
        s.set("timeout", 2000)
        sv = Z3StripVars(geom, f"deep_{t}")
        sv.add_well_formed_constraints(s)
        for win in geom.windows:
            add_inv_fn(s, geom, sv, win)
        s.add(z3.Or([z3.And(z3.Not(sv.B[c]), z3.Not(sv.W[c]), z3.Not(sv.cell_paired[c])) for c in center_cells]))
        sub = rng.sample(center_band, k=16)
        s.add(z3.PbGe([(sv.B[c], 1) for c in sub], rng.randint(4, 9)))
        s.add(z3.PbLe([(sv.W[c], 1) for c in center_band], rng.randint(1, 6)))
        if s.check() != z3.sat:
            continue
        B_set, W_set, P_set = extract_model_state(s.model(), sv)
        paired = {u for pid in P_set for u in geom.cand_pairs[pid]}
        uncomm = [c for c in center_cells if c not in B_set and c not in W_set and c not in paired]
        for b_move in uncomm:
            total += 1
            st, _ = check_local_inductive_response(
                geom, add_inv_fn, B_set, W_set, P_set, b_move, radius=3, max_rewire=1, timeout_ms=2500
            )
            if st == "SAT":
                closed += 1
    return closed, total


def main() -> None:
    deadline = get_deadline_bj()
    start_cycle = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    current_seed = (
        sys.argv[2]
        if len(sys.argv) > 2
        else os.path.join(THIS_DIR, "runs/flywheel_cycle_01/best/best_program.py")
    )

    if not os.path.exists(LOG_MD):
        with open(LOG_MD, "w", encoding="utf-8") as f:
            f.write("# G7 H4* Z3 CEGIS Flywheel Overnight Log\n\n")

    log_md(
        f"**Overnight Flywheel Started** | start_cycle=cycle_{start_cycle:02d} "
        f"| deadline={deadline.strftime('%Y-%m-%d %H:%M:%S CST')} | credit_floor={MIN_CREDITS_FLOOR}"
    )

    cycle_idx = start_cycle
    while True:
        now = now_bj()
        if now >= deadline:
            log_md(f"**STOP (Deadline Reached)**: {now.strftime('%H:%M:%S CST')} >= 09:00 CST.")
            break

        # Leave ~15 min buffer before deadline if very close
        remaining_mins = (deadline - now).total_seconds() / 60.0
        if remaining_mins < 12.0:
            log_md(f"**STOP (Near Deadline)**: only {remaining_mins:.1f} min left before 09:00 CST.")
            break

        credits_left = get_account2_credits_left()
        if credits_left is not None and credits_left < MIN_CREDITS_FLOOR:
            log_md(f"**STOP (Credit Floor Reached)**: Account 2 left={credits_left} < {MIN_CREDITS_FLOOR}.")
            break

        bank_sz = trim_bank_if_needed()
        cycle_name = f"cycle_{cycle_idx:02d}"
        out_dir = os.path.join(THIS_DIR, "runs", f"flywheel_{cycle_name}")
        log_md(
            f"**Start {cycle_name}** | seed=`{os.path.basename(os.path.dirname(os.path.dirname(current_seed)))}/{os.path.basename(current_seed)}` "
            f"| bank_size={bank_sz} | credits_left={credits_left} | mins_to_9am={remaining_mins:.0f}"
        )

        # Launch one flywheel cycle via run_flywheel.py (includes >=99.9 auto early-stop!)
        cmd = [
            os.path.join(VENV_BIN, "python"),
            os.path.join(THIS_DIR, "run_flywheel.py"),
            cycle_name,
            current_seed,
            str(ITERS_PER_CYCLE),
        ]
        t0 = time.time()
        proc = subprocess.run(cmd, capture_output=False, check=False)
        elapsed_m = (time.time() - t0) / 60.0

        # Resolve best program produced in this cycle
        cand_best = os.path.join(out_dir, "best", "best_program.py")
        if not os.path.exists(cand_best):
            # Fallback to latest checkpoint best_program.py if early-stopped
            cps_dir = os.path.join(out_dir, "checkpoints")
            if os.path.isdir(cps_dir):
                cps = sorted(
                    [os.path.join(cps_dir, d) for d in os.listdir(cps_dir) if d.startswith("checkpoint_")],
                    key=lambda p: int(p.rsplit("_", 1)[1]),
                )
                if cps and os.path.exists(os.path.join(cps[-1], "best_program.py")):
                    cand_best = os.path.join(cps[-1], "best_program.py")

        if not os.path.exists(cand_best):
            log_md(f"**WARN {cycle_name}**: no best_program.py found (rc={proc.returncode}), pausing 30s and retrying.")
            time.sleep(30)
            cycle_idx += 1
            continue

        # Fresh-seed 40-trial strict audit & counterexample harvesting
        seed_base = 10000 + cycle_idx * 137
        ret_status, closed, total, added = harvest_new_counterexamples(
            cand_best, n_trials=AUDIT_TRIALS, seed_base=seed_base
        )
        new_credits = get_account2_credits_left()
        spent = (credits_left - new_credits) if (credits_left is not None and new_credits is not None) else -1
        ratio = (closed / total) if total > 0 else 0.0

        log_md(
            f"**Done {cycle_name}** ({elapsed_m:.1f}m, spent={spent} cr, left={new_credits}) | "
            f"ledger_retirement=`{ret_status}` | 40-trial_closure=`{closed}/{total}` ({ratio*100:.1f}%) | "
            f"harvested_new_CE=`{added}` | best=`{cand_best}`"
        )

        # Advance seed to this cycle's best if it preserved PROVED_UNSAT
        if ret_status == "PROVED_UNSAT":
            current_seed = cand_best

        # Escalation check: if PROVED_UNSAT and 100% closure on 40 fresh trials -> run 100-trial deep audit!
        if ret_status == "PROVED_UNSAT" and total > 0 and closed == total:
            log_md(f"🎉 **{cycle_name} HIT 100% ON 40-TRIAL AUDIT!** Running 100-trial deep Z3 verification...")
            d_closed, d_total = run_deep_100_trial_audit(cand_best, seed_base=seed_base + 777)
            log_md(f"**Deep 100-trial result ({cycle_name})**: `{d_closed}/{d_total}` ({(d_closed/max(1,d_total))*100:.2f}%)")
            if d_total > 0 and d_closed == d_total:
                log_md(f"🏆 **MAJOR BREAKTHROUGH**: `{cand_best}` passed PROVED_UNSAT + 100/100 deep audit! Stopping flywheel for full 4x19 & SAT/Lean verification.")
                break

        cycle_idx += 1
        time.sleep(5)


if __name__ == "__main__":
    main()
