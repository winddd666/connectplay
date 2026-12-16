#!/usr/bin/env python3
"""One-click zero-trust verifier for all certificates in g7-bounds-and-constructions-v1.

Usage:
  python3 -B verify_all.py          # run ALL 15 standalone verifiers (takes ~3.5 minutes)
  python3 -B verify_all.py --fast   # skip the two ~1-2 min large C++ CSR automata (still runs 13 verifiers in ~35s)
"""
import os
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))

FAST_SCRIPTS = [
    # Positive constructions (G7 + G8 control)
    "constructions/verify_vert_4x4_9531.py",
    "constructions/verify_vert_w10_9500.py",
    "constructions/verify_vert_w10_9417.py",
    "constructions/verify_phase1.py",
    "constructions/verify_diag_strict.py",
    "constructions/verify_slope21_records.py",
    "constructions/verify_rect4x4_b2.py",
    "constructions/verify_g8_100.py",
    # Non-T8 lower bounds & critical-crowding charging law
    "lower-bounds/non-t8-critical-crowding/verify_sq16_5_11.py",
    "lower-bounds/non-t8-critical-crowding/verify_sq16_finite_box_dm.py",
    "lower-bounds/non-t8-critical-crowding/verify_task_b_attacks.py",
    "lower-bounds/non-t8-critical-crowding/verify_rect4x4_b2_cert.py",
    "lower-bounds/non-t8-critical-crowding/verify_vert_w10_nont8.py",
    # Mixed T8 9/20 pure-Python (28s)
    "lower-bounds/mixed-t8-five-elevenths/verify_mixed_t8.py",
]

HEAVY_SCRIPTS = [
    # Unidirectional T8 7/16 (H=6 pure-Python + H=7 C++ CSR, ~67s)
    "lower-bounds/t8-seven-sixteenths/verify_seven_sixteenths.py",
    # Mixed T8 5/11 (H_blk=6 C++ CSR, ~108s)
    "lower-bounds/mixed-t8-five-elevenths/verify_mixed_t8_5_11.py",
]


def main():
    fast_only = "--fast" in sys.argv[1:]
    scripts = list(FAST_SCRIPTS) + ([] if fast_only else HEAVY_SCRIPTS)
    t_all = time.time()
    print(f"Running {len(scripts)} zero-trust verifiers (fast_only={fast_only})...\n")
    for idx, rel in enumerate(scripts, 1):
        path = os.path.join(BASE, rel)
        t0 = time.time()
        print(f"[{idx:02d}/{len(scripts):02d}] {rel} ...", flush=True)
        proc = subprocess.run([sys.executable, "-B", path], capture_output=True, text=True)
        dt = time.time() - t0
        if proc.returncode != 0:
            print(f"  [FAIL] ({dt:.2f}s) rc={proc.returncode}")
            print(proc.stdout)
            print(proc.stderr)
            raise SystemExit(1)
        last_line = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()][-1]
        print(f"  [PASS] ({dt:.2f}s) {last_line}")
    print(f"\nALL {len(scripts)}/{len(scripts)} VERIFIERS PASSED in {time.time() - t_all:.2f}s.")


if __name__ == "__main__":
    main()
