"""Parallel sweep driver for 1D periodic block cutting + Response Transfer W(H, S)."""
import concurrent.futures
import json
import os
import subprocess
import sys
import time

PY = "/home/xzq/projects/connectplay/.venv/bin/python"
DIR = "/tmp/w12_transfer"

JOBS = [
    # --- Priority 1: W12_TRUE Period-1 & Period-2 for L=2, 3 ---
    ("w12_P1_L2_s0",  [PY, f"{DIR}/w12_cut_cegar.py", "--L", "2", "--period", "1", "--base", "W12_TRUE", "--max-skips", "0",  "--min-hard", "2", "--min-soft", "1", "--max-iters", "800", "--out", f"{DIR}/res_w12_P1_L2_s0.json"]),
    ("w12_P1_L2_s5",  [PY, f"{DIR}/w12_cut_cegar.py", "--L", "2", "--period", "1", "--base", "W12_TRUE", "--max-skips", "5",  "--min-hard", "2", "--min-soft", "1", "--max-iters", "800", "--out", f"{DIR}/res_w12_P1_L2_s5.json"]),
    ("w12_P2_L2_s0",  [PY, f"{DIR}/w12_cut_cegar.py", "--L", "2", "--period", "2", "--base", "W12_TRUE", "--max-skips", "0",  "--min-hard", "2", "--min-soft", "1", "--max-iters", "800", "--out", f"{DIR}/res_w12_P2_L2_s0.json"]),
    ("w12_P2_L2_s11", [PY, f"{DIR}/w12_cut_cegar.py", "--L", "2", "--period", "2", "--base", "W12_TRUE", "--max-skips", "11", "--min-hard", "3", "--min-soft", "2", "--max-iters", "800", "--out", f"{DIR}/res_w12_P2_L2_s11.json"]),
    ("w12_P1_L3_s0",  [PY, f"{DIR}/w12_cut_cegar.py", "--L", "3", "--period", "1", "--base", "W12_TRUE", "--max-skips", "0",  "--min-hard", "2", "--min-soft", "1", "--max-iters", "800", "--out", f"{DIR}/res_w12_P1_L3_s0.json"]),
    ("w12_P1_L3_s8",  [PY, f"{DIR}/w12_cut_cegar.py", "--L", "3", "--period", "1", "--base", "W12_TRUE", "--max-skips", "8",  "--min-hard", "3", "--min-soft", "2", "--max-iters", "800", "--out", f"{DIR}/res_w12_P1_L3_s8.json"]),

    # --- Priority 2: 46/48 relaxations on L=2, 3 ---
    ("w46hd_P1_L3_s8",  [PY, f"{DIR}/w12_cut_cegar.py", "--L", "3", "--period", "1", "--base", "W12_46_WIDE_HD",  "--max-skips", "8", "--min-hard", "3", "--min-soft", "2", "--max-iters", "600", "--out", f"{DIR}/res_w46hd_P1_L3_s8.json"]),
    ("w46h2_P1_L3_s8",  [PY, f"{DIR}/w12_cut_cegar.py", "--L", "3", "--period", "1", "--base", "W12_46_WIDE_H2",  "--max-skips", "8", "--min-hard", "3", "--min-soft", "2", "--max-iters", "600", "--out", f"{DIR}/res_w46h2_P1_L3_s8.json"]),
    ("w46dp2_P1_L3_s8", [PY, f"{DIR}/w12_cut_cegar.py", "--L", "3", "--period", "1", "--base", "W12_46_WIDE_DP2", "--max-skips", "8", "--min-hard", "3", "--min-soft", "2", "--max-iters", "600", "--out", f"{DIR}/res_w46dp2_P1_L3_s8.json"]),
    ("w46v2_P1_L3_s8",  [PY, f"{DIR}/w12_cut_cegar.py", "--L", "3", "--period", "1", "--base", "W12_46_WIDE_V2",  "--max-skips", "8", "--min-hard", "3", "--min-soft", "2", "--max-iters", "600", "--out", f"{DIR}/res_w46v2_P1_L3_s8.json"]),

    # --- Priority 3: W12_TRUE Period-2 L=3 & Period-1/2 L=4, 5, 6, 8, 10 ---
    ("w12_P2_L3_s17", [PY, f"{DIR}/w12_cut_cegar.py", "--L", "3", "--period", "2", "--base", "W12_TRUE", "--max-skips", "17", "--min-hard", "3", "--min-soft", "2", "--max-iters", "500", "--out", f"{DIR}/res_w12_P2_L3_s17.json"]),
    ("w12_P1_L4_s0",  [PY, f"{DIR}/w12_cut_cegar.py", "--L", "4", "--period", "1", "--base", "W12_TRUE", "--max-skips", "0",  "--min-hard", "3", "--min-soft", "2", "--max-iters", "400", "--out", f"{DIR}/res_w12_P1_L4_s0.json"]),
    ("w12_P1_L4_s11", [PY, f"{DIR}/w12_cut_cegar.py", "--L", "4", "--period", "1", "--base", "W12_TRUE", "--max-skips", "11", "--min-hard", "3", "--min-soft", "2", "--max-iters", "400", "--out", f"{DIR}/res_w12_P1_L4_s11.json"]),
    ("w12_P1_L5_s14", [PY, f"{DIR}/w12_cut_cegar.py", "--L", "5", "--period", "1", "--base", "W12_TRUE", "--max-skips", "14", "--min-hard", "3", "--min-soft", "2", "--max-iters", "300", "--out", f"{DIR}/res_w12_P1_L5_s14.json"]),
    ("w12_P1_L6_s17", [PY, f"{DIR}/w12_cut_cegar.py", "--L", "6", "--period", "1", "--base", "W12_TRUE", "--max-skips", "17", "--min-hard", "3", "--min-soft", "2", "--max-iters", "200", "--out", f"{DIR}/res_w12_P1_L6_s17.json"]),
    ("w12_P1_L8_s23", [PY, f"{DIR}/w12_cut_cegar.py", "--L", "8", "--period", "1", "--base", "W12_TRUE", "--max-skips", "23", "--min-hard", "3", "--min-soft", "2", "--max-iters", "100", "--out", f"{DIR}/res_w12_P1_L8_s23.json"]),
    ("w12_P1_L10_s29",[PY, f"{DIR}/w12_cut_cegar.py", "--L", "10","--period", "1", "--base", "W12_TRUE", "--max-skips", "29", "--min-hard", "3", "--min-soft", "2", "--max-iters", "100", "--out", f"{DIR}/res_w12_P1_L10_s29.json"]),

    # --- Priority 4: Exact Unrestricted Full-Orbit L=2 ---
    ("full_L2_s5_nosoft", [PY, f"{DIR}/fast_cegar.py", "--L", "2", "--max-skips", "5", "--no-soft", "--min-hard", "2", "--max-iters", "3000", "--out", f"{DIR}/res_full_L2_s5_nosoft.json"]),
    ("full_L2_s0_soft",   [PY, f"{DIR}/fast_cegar.py", "--L", "2", "--max-skips", "0", "--min-hard", "2", "--min-soft", "1", "--max-iters", "2500", "--out", f"{DIR}/res_full_L2_s0_soft.json"]),
]


def run_job(job):
    name, cmd = job
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        dt = time.time() - t0
        tail = "\n".join(proc.stdout.strip().splitlines()[-3:])
        return name, proc.returncode, dt, tail
    except subprocess.TimeoutExpired as e:
        dt = time.time() - t0
        out = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        tail = "\n".join(out.strip().splitlines()[-3:])
        return name, -1, dt, f"TIMEOUT({dt:.0f}s): {tail}"


def main():
    t0 = time.time()
    summary = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(run_job, j): j[0] for j in JOBS}
        for fut in concurrent.futures.as_completed(futs):
            name, rc, dt, tail = fut.result()
            print(f"=== DONE {name} (rc={rc}, {dt:.1f}s) ===\n{tail}\n", flush=True)
            summary.append({"name": name, "rc": rc, "elapsed": dt, "tail": tail})
            with open(f"{DIR}/sweep_summary.json", "w") as f:
                json.dump(summary, f, indent=2)
    print(f"ALL {len(JOBS)} JOBS FINISHED in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
