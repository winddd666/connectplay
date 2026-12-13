"""Sweep open shifted windows for W12_4UNIFORM and W12_TRUE using open_zone768."""
import concurrent.futures
import subprocess
import sys

sys.path.insert(0, "/tmp/w12_cyc3")
from inspect_w12 import W12_4UNIFORM, W12_TRUE, build_edges

BIN = "/tmp/w12_cyc3/open_zone768"


def run_one(args):
    label, model, L, root_move, heur_mode, limit_k, node_limit = args
    edges, _ = build_edges(model, L, shift=True)
    lines = [f"{label} {root_move} {heur_mode} {limit_k} {node_limit} 0 {len(edges)}"]
    for e in edges:
        lines.append(f"{len(e)} " + " ".join(map(str, e)))
    res = subprocess.run(
        [BIN], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True
    )
    return res.stdout.strip()


if __name__ == "__main__":
    jobs = []
    # First test W12_4UNIFORM across L=8,10,12,14,16,20,24 with center root_move r=4, r=5 and unpinned
    for L in (8, 10, 12, 14, 16, 20, 24):
        mid = L // 2
        for heur_mode, lk in [(0, 4), (1, 4), (2, 3), (2, 4)]:
            rm = 12 * mid + 4
            jobs.append((f"4UNI_L{L}_r4_h{heur_mode}_k{lk}", W12_4UNIFORM, L, rm, heur_mode, lk, 500000))
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        for out in ex.map(run_one, jobs):
            print(out, flush=True)
