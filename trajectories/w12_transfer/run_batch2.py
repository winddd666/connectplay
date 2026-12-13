"""Batch 2 parallel sweep: exact UNSAT proofs + breakthrough hunt across L=2..10, P1 & P2."""
import concurrent.futures
import json
import subprocess
import time

PY = "/home/xzq/projects/connectplay/.venv/bin/python"
DIR = "/tmp/w12_transfer"

JOBS = [
    # === A. W12_TRUE 100% (skips=0) Period-1 (minH=3, minS=2) across L=2..10 ===
    ("w12_P1_L2_s0_m3s2",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "2",  "--period", "1", "--base", "W12_TRUE", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/b2_w12_P1_L2_s0_m3s2.json"]),
    ("w12_P1_L3_s0_m3s2",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "3",  "--period", "1", "--base", "W12_TRUE", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/b2_w12_P1_L3_s0_m3s2.json"]),
    ("w12_P1_L5_s0_m3s2",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "5",  "--period", "1", "--base", "W12_TRUE", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/b2_w12_P1_L5_s0_m3s2.json"]),
    ("w12_P1_L6_s0_m3s2",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "6",  "--period", "1", "--base", "W12_TRUE", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/b2_w12_P1_L6_s0_m3s2.json"]),
    ("w12_P1_L8_s0_m3s2",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "8",  "--period", "1", "--base", "W12_TRUE", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/b2_w12_P1_L8_s0_m3s2.json"]),
    ("w12_P1_L10_s0_m3s2", [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "10", "--period", "1", "--base", "W12_TRUE", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/b2_w12_P1_L10_s0_m3s2.json"]),

    # === B. W12_TRUE 100% (skips=0) Period-2 A/B (minH=3, minS=2) across L=2..5 ===
    ("w12_P2_L2_s0_m3s2",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "2",  "--period", "2", "--base", "W12_TRUE", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/b2_w12_P2_L2_s0_m3s2.json"]),
    ("w12_P2_L3_s0_m3s2",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "3",  "--period", "2", "--base", "W12_TRUE", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/b2_w12_P2_L3_s0_m3s2.json"]),
    ("w12_P2_L4_s0_m3s2",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "4",  "--period", "2", "--base", "W12_TRUE", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/b2_w12_P2_L4_s0_m3s2.json"]),
    ("w12_P2_L5_s0_m3s2",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "5",  "--period", "2", "--base", "W12_TRUE", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/b2_w12_P2_L5_s0_m3s2.json"]),

    # === C. W12_TRUE 100% (skips=0) UNRESTRICTED (minH=2, minS=1) for L=2, 3, 4 ===
    ("w12_P1_L2_s0_exact", [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "2",  "--period", "1", "--base", "W12_TRUE", "--max-skips", "0", "--min-hard", "2", "--min-soft", "1", "--out", f"{DIR}/b2_w12_P1_L2_s0_exact.json"]),
    ("w12_P1_L3_s0_exact", [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "3",  "--period", "1", "--base", "W12_TRUE", "--max-skips", "0", "--min-hard", "2", "--min-soft", "1", "--out", f"{DIR}/b2_w12_P1_L3_s0_exact.json"]),
    ("w12_P1_L4_s0_exact", [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "4",  "--period", "1", "--base", "W12_TRUE", "--max-skips", "0", "--min-hard", "2", "--min-soft", "1", "--out", f"{DIR}/b2_w12_P1_L4_s0_exact.json"]),

    # === D. W12_TRUE >15/16 (skips <= 3L-1) exact no-soft & low-soft breakthrough hunt ===
    ("w12_P1_L2_s5_m3s2",      [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "2", "--period", "1", "--base", "W12_TRUE", "--max-skips", "5",  "--min-hard", "3", "--min-soft", "2", "--out", f"{DIR}/b2_w12_P1_L2_s5_m3s2.json"]),
    ("w12_P1_L3_s8_m3s2_ms8",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "3", "--period", "1", "--base", "W12_TRUE", "--max-skips", "8",  "--min-hard", "3", "--min-soft", "2", "--max-soft-orbits", "8", "--out", f"{DIR}/b2_w12_P1_L3_s8_ms8.json"]),
    ("w12_P1_L3_s8_nosoft",    [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "3", "--period", "1", "--base", "W12_TRUE", "--max-skips", "8",  "--no-soft", "--min-hard", "2", "--out", f"{DIR}/b2_w12_P1_L3_s8_nosoft.json"]),
    ("w12_P1_L4_s11_ms8",      [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "4", "--period", "1", "--base", "W12_TRUE", "--max-skips", "11", "--min-hard", "3", "--min-soft", "2", "--max-soft-orbits", "8", "--out", f"{DIR}/b2_w12_P1_L4_s11_ms8.json"]),
    ("w12_P1_L5_s14_ms8",      [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "5", "--period", "1", "--base", "W12_TRUE", "--max-skips", "14", "--min-hard", "3", "--min-soft", "2", "--max-soft-orbits", "8", "--out", f"{DIR}/b2_w12_P1_L5_s14_ms8.json"]),
    ("w12_P1_L6_s17_ms8",      [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "6", "--period", "1", "--base", "W12_TRUE", "--max-skips", "17", "--min-hard", "3", "--min-soft", "2", "--max-soft-orbits", "8", "--out", f"{DIR}/b2_w12_P1_L6_s17_ms8.json"]),

    # === E. 46/48 Relaxations >15/16 on L=3 & L=4 (low-soft breakthrough hunt) ===
    ("w46hd_P1_L3_s8_ms8",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "3", "--period", "1", "--base", "W12_46_WIDE_HD",  "--max-skips", "8",  "--min-hard", "3", "--min-soft", "2", "--max-soft-orbits", "8", "--out", f"{DIR}/b2_w46hd_P1_L3_s8_ms8.json"]),
    ("w46h2_P1_L3_s8_ms8",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "3", "--period", "1", "--base", "W12_46_WIDE_H2",  "--max-skips", "8",  "--min-hard", "3", "--min-soft", "2", "--max-soft-orbits", "8", "--out", f"{DIR}/b2_w46h2_P1_L3_s8_ms8.json"]),
    ("w46v2_P1_L3_s8_ms8",  [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "3", "--period", "1", "--base", "W12_46_WIDE_V2",  "--max-skips", "8",  "--min-hard", "3", "--min-soft", "2", "--max-soft-orbits", "8", "--out", f"{DIR}/b2_w46v2_P1_L3_s8_ms8.json"]),
    ("w46hd_P1_L4_s11_ms8", [PY, f"{DIR}/w12_cut_cegar_v2.py", "--L", "4", "--period", "1", "--base", "W12_46_WIDE_HD",  "--max-skips", "11", "--min-hard", "3", "--min-soft", "2", "--max-soft-orbits", "8", "--out", f"{DIR}/b2_w46hd_P1_L4_s11_ms8.json"]),

    # === F. Full Unrestricted (no fixed base!) L=2 ===
    ("full_L2_s0_m3s2",      [PY, f"{DIR}/fast_cegar.py", "--L", "2", "--max-skips", "0", "--min-hard", "3", "--min-soft", "2", "--soft-max-piece", "3", "--out", f"{DIR}/b2_full_L2_s0_m3s2.json"]),
    ("full_L2_s5_m3s2_ms10", [PY, f"{DIR}/fast_cegar.py", "--L", "2", "--max-skips", "5", "--min-hard", "3", "--min-soft", "2", "--soft-max-piece", "3", "--max-soft-orbits", "10", "--out", f"{DIR}/b2_full_L2_s5_m3s2_ms10.json"]),
    ("full_L2_s6_nosoft",    [PY, f"{DIR}/fast_cegar.py", "--L", "2", "--max-skips", "6", "--no-soft", "--min-hard", "2", "--max-iters", "3000", "--out", f"{DIR}/b2_full_L2_s6_nosoft.json"]),
]


def run_job(job):
    name, cmd = job
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        dt = time.time() - t0
        lines = proc.stdout.strip().splitlines()
        tail = "\n".join(lines[-2:]) if lines else proc.stderr.strip()[-200:]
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
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(run_job, j): j[0] for j in JOBS}
        for fut in concurrent.futures.as_completed(futs):
            name, rc, dt, tail = fut.result()
            print(f"[{name}] rc={rc} ({dt:.1f}s): {tail}", flush=True)
            summary.append({"name": name, "rc": rc, "elapsed": dt, "tail": tail})
            with open(f"{DIR}/batch2_summary.json", "w") as f:
                json.dump(summary, f, indent=2)
    print(f"BATCH 2 COMPLETE ({len(JOBS)} jobs in {time.time()-t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
