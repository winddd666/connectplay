#!/usr/bin/env python3
"""Test our new 512-bit DFPN solver on the hard cost=0 models + cyclic L=3..4!"""

import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from itertools import product

from explore_pareto import DIRECTIONS, dir_states, model_str, pat_str, reflect_model
from solve_cost0 import targets12_with_meta, verify_dag

DFPN = "/tmp/w12_pareto/slanted_dfpn"


def run_dfpn_one(args):
    tid, label, m, L, cyclic, limit_k, node_lim, emit = args
    edges, _ = targets12_with_meta(m, L, shift=(not cyclic), cyclic=cyclic)
    if len(edges) > 512:
        return (tid, label, "TOO_BIG", None, None)
    parts = [label, str(limit_k), str(node_lim), str(emit), str(len(edges))]
    for e in edges:
        parts.append(str(len(e)))
        parts.extend(str(v) for v in e)
    inp = " ".join(parts) + "\n"
    t0 = time.time()
    res = subprocess.run([DFPN], input=inp, text=True, capture_output=True, check=True)
    dt = time.time() - t0
    status_line = None
    rows = []
    for line in res.stdout.splitlines():
        if line.startswith("DAG "):
            rows.append([int(x) for x in line.split()[1:]])
        else:
            status_line = line
    verified = None
    if status_line and " BLACK " in status_line and emit:
        _, free, depth, used = verify_dag(edges, rows)
        verified = (used.bit_count(), free.bit_count(), depth, len(rows))
    return (tid, label, status_line, dt, verified)


def main():
    opts = [dir_states(d, 0) for d in DIRECTIONS]
    cost0 = [m for m in product(*opts)]
    reps = sorted([m for m in cost0 if model_str(m) <= model_str(reflect_model(m))], key=model_str)

    test_ids = [62, 262, 237, 162, 187, 287, 307, 306, 310, 311]
    print("=== DFPN test on Open shift=True L=4,5,6,7,8 (limit_k=0 exact, 150k nodes) ===")
    jobs = []
    for tid in test_ids:
        m = reps[tid]
        for L in (4, 6, 8, 10):
            jobs.append((tid, f"M{tid}_openL{L}", m, L, False, 0, 150000, 1))
    with ProcessPoolExecutor(max_workers=8) as ex:
        for tid, label, st, dt, ver in ex.map(run_dfpn_one, jobs):
            print(f"  {label:14s}: {st}  ({dt:.2f}s)  ver={ver}", flush=True)

    print("\n=== DFPN test on Cyclic L=3,4 (limit_k=0 exact, 200k nodes) ===")
    jobs2 = []
    for tid in test_ids:
        m = reps[tid]
        for L in (3, 4):
            jobs2.append((tid, f"M{tid}_cycL{L}", m, L, True, 0, 200000, 1))
    with ProcessPoolExecutor(max_workers=8) as ex:
        for tid, label, st, dt, ver in ex.map(run_dfpn_one, jobs2):
            print(f"  {label:14s}: {st}  ({dt:.2f}s)  ver={ver}", flush=True)


if __name__ == "__main__":
    main()
