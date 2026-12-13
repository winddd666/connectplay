"""Run exact (limit_k=0) cyc3_canon64 on all 6 root orbits r=0..5 of W12_TRUE cyclic L=3."""
import concurrent.futures
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, "/tmp/w12_cyc3")
from inspect_w12 import W12_TRUE, build_edges

OUT = Path("/tmp/w12_cyc3/cyc3_exact_results.json")
edges, _ = build_edges(W12_TRUE, 3, cyclic=True)


def run_orbit(args):
    r, node_limit, pb = args
    label = f"W12_TRUE_cyc3_exact_r{r}"
    lines = [f"{label} {r} -1 3 0 {node_limit} {pb} {len(edges)}"]
    for e in edges:
        lines.append(f"{len(e)} " + " ".join(map(str, e)))
    t0 = time.time()
    res = subprocess.run(
        ["/tmp/w12_cyc3/cyc3_canon64"],
        input="\n".join(lines) + "\n",
        text=True,
        capture_output=True,
        check=True,
    )
    out = res.stdout.strip()
    dt = time.time() - t0
    return {"orbit_r": r, "raw": out, "wall_s": round(dt, 2), "node_limit": node_limit, "pb": pb}


if __name__ == "__main__":
    results = {}
    if OUT.exists():
        results = json.loads(OUT.read_text())
    # Run all 6 orbits with 60M node limit (~3-5 min max per orbit), 4 in parallel
    jobs = [(r, 60_000_000, 64) for r in range(6) if str(r) not in results]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(run_orbit, j): j[0] for j in jobs}
        for fut in concurrent.futures.as_completed(futs):
            rec = fut.result()
            results[str(rec["orbit_r"])] = rec
            OUT.write_text(json.dumps(results, indent=2, sort_keys=True))
            print(rec["raw"], flush=True)
    print("ALL 6 ORBITS FINISHED.", flush=True)
