"""Exact 1D strip-only W(H, S) CEGAR for W12_TRUE (and 46/48 relaxations) across L=2..10, P1 & P2.

Notice: Under pure 1D strip cutting along S_0, every crossing target of W12_TRUE at cut t = k*L
is partitioned strictly within S_0 into B_k and B_{k+1}. We test BOTH:
  - Target-level W12_TRUE cutting (exact 34 crossing W12_TRUE targets, 26 at L=2)
  - Orbit-level strip-only cutting (allowing full physical 7-in-a-row pieces within S_0!)
for Period-1 and Period-2 A/B across L in {2, 3, 4, 5, 6, 8, 10}.
"""
import concurrent.futures
import json
import subprocess
import time

PY = "/home/xzq/projects/connectplay/.venv/bin/python"
DIR = "/tmp/w12_transfer"

JOBS = [
    # 1D strip-only W12_TRUE 100% (skips=0) Period-1, EXACT (minH=2, minS=1) & (minH=3, minS=2)
    ("s1d_P1_L2_s0_exact",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "2",  "--period", "1", "--base", "W12_TRUE", "--strip-only", "--max-skips", "0", "--min-hard", "2", "--min-soft", "1", "--out", f"{DIR}/s1d_P1_L2_s0_exact.json"]),
    ("s1d_P1_L3_s0_exact",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "3",  "--period", "1", "--base", "W12_TRUE", "--strip-only", "--max-skips", "0", "--min-hard", "2", "--min-soft", "1", "--out", f"{DIR}/s1d_P1_L3_s0_exact.json"]),
    ("s1d_P1_L4_s0_exact",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "4",  "--period", "1", "--base", "W12_TRUE", "--strip-only", "--max-skips", "0", "--min-hard", "2", "--min-soft", "1", "--out", f"{DIR}/s1d_P1_L4_s0_exact.json"]),
    ("s1d_P1_L5_s0_m3s2",   [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "5",  "--period", "1", "--base", "W12_TRUE", "--strip-only", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/s1d_P1_L5_s0_m3s2.json"]),
    ("s1d_P1_L6_s0_m3s2",   [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "6",  "--period", "1", "--base", "W12_TRUE", "--strip-only", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/s1d_P1_L6_s0_m3s2.json"]),
    ("s1d_P1_L8_s0_m3s2",   [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "8",  "--period", "1", "--base", "W12_TRUE", "--strip-only", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/s1d_P1_L8_s0_m3s2.json"]),
    ("s1d_P1_L10_s0_m3s2",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "10", "--period", "1", "--base", "W12_TRUE", "--strip-only", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/s1d_P1_L10_s0_m3s2.json"]),

    # 1D strip-only W12_TRUE 100% (skips=0) Period-2 A/B
    ("s1d_P2_L2_s0_exact",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "2",  "--period", "2", "--base", "W12_TRUE", "--strip-only", "--max-skips", "0", "--min-hard", "2", "--min-soft", "1", "--out", f"{DIR}/s1d_P2_L2_s0_exact.json"]),
    ("s1d_P2_L3_s0_m3s2",   [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "3",  "--period", "2", "--base", "W12_TRUE", "--strip-only", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/s1d_P2_L3_s0_m3s2.json"]),
    ("s1d_P2_L4_s0_m3s2",   [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "4",  "--period", "2", "--base", "W12_TRUE", "--strip-only", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/s1d_P2_L4_s0_m3s2.json"]),
    ("s1d_P2_L5_s0_m3s2",   [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "5",  "--period", "2", "--base", "W12_TRUE", "--strip-only", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/s1d_P2_L5_s0_m3s2.json"]),

    # 1D strip-only W12_TRUE >15/16 (skips <= 3L-1) for L=2, 3, 4 (P1 & P2)
    ("s1d_P1_L2_s5_m3s2",   [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "2",  "--period", "1", "--base", "W12_TRUE", "--strip-only", "--max-skips", "5",  "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/s1d_P1_L2_s5_m3s2.json"]),
    ("s1d_P1_L3_s8_m3s2",   [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "3",  "--period", "1", "--base", "W12_TRUE", "--strip-only", "--max-skips", "8",  "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/s1d_P1_L3_s8_m3s2.json"]),
    ("s1d_P2_L2_s11_m3s2",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "2",  "--period", "2", "--base", "W12_TRUE", "--strip-only", "--max-skips", "11", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/s1d_P2_L2_s11_m3s2.json"]),
]


def run_job(job):
    name, cmd = job
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        dt = time.time() - t0
        lines = proc.stdout.strip().splitlines()
        tail = lines[-1] if lines else proc.stderr.strip()[-200:]
        return name, proc.returncode, dt, tail
    except subprocess.TimeoutExpired as e:
        dt = time.time() - t0
        out = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        lines = out.strip().splitlines()
        tail = lines[-1] if lines else ""
        return name, -1, dt, f"TIMEOUT({dt:.0f}s): {tail}"


def main():
    t0 = time.time()
    summary = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(run_job, j): j[0] for j in JOBS}
        for fut in concurrent.futures.as_completed(futs):
            name, rc, dt, tail = fut.result()
            print(f"[{name}] rc={rc} ({dt:.1f}s): {tail}", flush=True)
            summary.append({"name": name, "rc": rc, "elapsed": dt, "tail": tail})
            with open(f"{DIR}/strip1d_summary.json", "w") as f:
                json.dump(summary, f, indent=2)
    print(f"STRIP1D COMPLETE ({len(JOBS)} jobs in {time.time()-t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
