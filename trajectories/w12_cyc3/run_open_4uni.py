"""Test W12_4UNIFORM and W12_TRUE on finite open shifted windows L=6..24 using open_zone768."""
import concurrent.futures
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, "/tmp/w12_cyc3")
from inspect_w12 import W12_4UNIFORM, W12_TRUE, build_edges

BIN = "/tmp/w12_cyc3/open_zone768"
OUT = Path("/tmp/w12_cyc3/open_window_results.json")


def run_job(job):
    label, model_name, L, cyclic, rm, hm, lk, lim = job
    model = W12_4UNIFORM if model_name == "W12_4UNIFORM" else W12_TRUE
    edges, _ = build_edges(model, L, shift=(not cyclic), cyclic=cyclic)
    lines = [f"{label} {rm} {hm} {lk} {lim} 1 {len(edges)}"]
    for e in edges:
        lines.append(f"{len(e)} " + " ".join(map(str, e)))
    t0 = time.time()
    res = subprocess.run(
        [BIN], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True
    )
    dt = time.time() - t0
    out_lines = res.stdout.splitlines()
    header = out_lines[0] if out_lines else ""
    dag_lines = [l for l in out_lines[1:] if l.startswith("DAG ")]
    dag_path = None
    if dag_lines:
        dag_path = f"/tmp/w12_cyc3/dag_{label}.txt"
        Path(dag_path).write_text("\n".join(dag_lines) + "\n")
    return {
        "label": label,
        "model": model_name,
        "L": L,
        "cyclic": cyclic,
        "V": 12 * L,
        "E": len(edges),
        "root_move": rm,
        "heur_mode": hm,
        "limit_k": lk,
        "node_limit": lim,
        "header": header,
        "dag_rows": len(dag_lines),
        "dag_path": dag_path,
        "wall_s": round(dt, 2),
    }


if __name__ == "__main__":
    results = {}
    if OUT.exists():
        results = json.loads(OUT.read_text())

    jobs = [
        # Calibrate W12_4UNIFORM cyclic L=4
        ("4UNI_cycL4_h0_k3", "W12_4UNIFORM", 4, True, -1, 0, 3, 5_000_000),
        ("4UNI_cycL4_h0_k4", "W12_4UNIFORM", 4, True, -1, 0, 4, 5_000_000),
    ]
    # W12_4UNIFORM open shifted L=8, 10, 12, 14, 16, 20, 24 with unpinned, r=5, r=6, r=4
    for L in (8, 10, 12, 14, 16, 20, 24):
        mid = L // 2
        jobs.append((f"4UNI_openL{L}_unp_h0_k3", "W12_4UNIFORM", L, False, -1, 0, 3, 4_000_000))
        jobs.append((f"4UNI_openL{L}_r5_h0_k3", "W12_4UNIFORM", L, False, 12 * mid + 5, 0, 3, 4_000_000))
        jobs.append((f"4UNI_openL{L}_r6_h0_k3", "W12_4UNIFORM", L, False, 12 * mid + 6, 0, 3, 4_000_000))
        jobs.append((f"4UNI_openL{L}_r5_h0_k4", "W12_4UNIFORM", L, False, 12 * mid + 5, 0, 4, 4_000_000))
    # W12_TRUE open shifted L=12, 16, 20, 24
    for L in (12, 16, 20, 24):
        mid = L // 2
        jobs.append((f"TRUE_openL{L}_unp_h0_k3", "W12_TRUE", L, False, -1, 0, 3, 3_000_000))
        jobs.append((f"TRUE_openL{L}_r5_h0_k3", "W12_TRUE", L, False, 12 * mid + 5, 0, 3, 3_000_000))

    pending = [j for j in jobs if j[0] not in results]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        futs = {ex.submit(run_job, j): j[0] for j in pending}
        for fut in concurrent.futures.as_completed(futs):
            rec = fut.result()
            results[rec["label"]] = rec
            OUT.write_text(json.dumps(results, indent=2, sort_keys=True))
            print(f"{rec['header']} (dag={rec['dag_rows']})", flush=True)
    print("OPEN WINDOW SWEEP FINISHED.", flush=True)
