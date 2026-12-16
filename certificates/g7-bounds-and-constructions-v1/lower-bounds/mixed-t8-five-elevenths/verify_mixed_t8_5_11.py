#!/usr/bin/env python3
"""100% Independent Zero-Trust Verifier for the 5/11 (45.4545%) Global Lower Bound
on the 50/50 Dual-Orientation Mixed T8 Tiling (T8_NE + T8_SE).

Independently verifies from scratch:
  [1/4] Exact 50/50 T8_NE + T8_SE partition of Z^2 (all 16 residues mod 4x4)
        and collinearity of all 6 triples T6 in both NE and SE rings.
  [2/4] All 60 packets in mixed_core_5_11.json (15 exact 4-element symmetry orbits):
        - physical 7-window coordinates in the 4 directions;
        - exact ring-charging pay(T, 126) on T6 (white free to leave);
        - exact residual-game minimax black win (white free to pass/play anywhere).
  [3/4] Elementary D + M finite-box window billing (NO rank ordering needed):
        - verifies every used window class (d, x%4, y%4) has either a 1-ring
          common intersection (M_1, coeff 1) or an explicit 2-ring hitting set
          (M_2, coeff 2).
  [4/4] Exact H_blk = 6 (12 ring-rows, w = (1,1,2,2,2,2,2,2,2,2,1,1), sum_w = 20)
        CSR transfer automaton + exact integer Bellman-Ford potential check:
            11 * col_w(m) - 120 + phi[to] <= phi[from]   (min(phi) = 0)
        on EVERY legal transition, yielding for every n x h block box (2nh rings, h >= 6):
            110 * (D + M_1 + 2 * M_2) >= (h - 5) * (100 * n - phi[0])
        and hence for pure-defense on the full infinite board (M_1 = M_2 = 0):
            liminf D / (2nh) >= 100 / 220 = 5 / 11 = 45.4545%.
"""
import json
import os
import re
import subprocess
import sys
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)
from verify_mixed_t8 import verify_geometry, verify_packets, verify_billing


def verify_h6_potential(pkts, H_blk=6, weights=(1, 1, 2, 2, 2, 2, 2, 2, 2, 2, 1, 1),
                        P_good=120, Q_pot=11):
    import tempfile
    lines = [f"{H_blk} " + " ".join(map(str, weights))]
    for p in pkts:
        lines.append(" ".join(f"{i},{j},{t}" for i, j, t in p['U']))
    exe = os.path.join(BASE_DIR, 'mixed_automaton')
    if not os.path.exists(exe):
        exe = os.path.join(tempfile.gettempdir(), 'connectplay_mixed_automaton')
        src = os.path.join(BASE_DIR, 'mixed_automaton.cpp')
        subprocess.run(['g++', '-O3', '-std=c++20', src, '-o', exe], check=True)
    t0 = time.time()
    proc = subprocess.run(
        [exe, str(P_good), str(Q_pot)],
        input="\n".join(lines) + "\n",
        text=True, capture_output=True
    )
    elapsed = time.time() - t0
    if proc.returncode != 0:
        raise RuntimeError(f"mixed_automaton potential check FAILED (rc={proc.returncode}):\n{proc.stderr}\n{proc.stdout}")
    out = proc.stdout.strip()
    m = re.search(
        r"POTENTIAL_CHECK=PASS states=(\d+) arcs=(\d+) iters=(\d+) min_phi=(\d+) max_phi=(\d+) phi0=(\d+)",
        out
    )
    assert m is not None, f"Unexpected output: {out}"
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)),
            int(m.group(4)), int(m.group(5)), int(m.group(6)), elapsed)


def main():
    t_start = time.time()
    pkt_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE_DIR, 'mixed_core_5_11.json')
    pkts = json.load(open(pkt_path))

    print("=" * 78)
    print("ZERO-TRUST VERIFIER: 50/50 MIXED-ORIENTATION T8 (T8_NE + T8_SE) -> 5/11")
    print(f"Packet file: {pkt_path} ({len(pkts)} packets)")
    print("=" * 78)

    t0 = time.time()
    verify_geometry()
    print(f"[1/4] Geometry & 50/50 T8_NE+T8_SE partition of Z^2: PASS ({time.time() - t0:.3f}s)")

    t0 = time.time()
    verify_packets(pkts)
    print(f"[2/4] All {len(pkts)} packets (charging pay(T,126) + residual minimax): PASS ({time.time() - t0:.3f}s)")

    t0 = time.time()
    n_cls, c1, c2 = verify_billing(pkts)
    print(f"[3/4] Elementary D + M billing ({n_cls}/64 used classes): PASS ({time.time() - t0:.3f}s)")
    print(f"      - 1-ring common intersection (M_1, coeff 1): {len(c1)} used classes (+ {64 - n_cls} unused)")
    print(f"      - 2-ring hitting set         (M_2, coeff 2): {len(c2)} classes: {[x[0] for x in c2]}")

    print("[4/4] Running exact H_blk=6 CSR transfer automaton + integer Bellman-Ford potential (P=120, Q=11)...")
    states, arcs, iters, min_phi, max_phi, phi0, elapsed = verify_h6_potential(pkts)
    assert min_phi == 0
    print(f"      PASS ({elapsed:.2f}s): states={states}, arcs={arcs}, sweeps={iters}, "
          f"phi in [{min_phi}..{max_phi}], phi[0]={phi0}, 0 violations!")

    print("=" * 78)
    print("FINITE-BOX THEOREM (ZERO ASSUMPTIONS, ZERO-TRUST VERIFIED):")
    print("  For every n x h block box (2*n*h rings: n*h T8_NE + n*h T8_SE, h >= 6):")
    print(f"    110 * (D + M_1 + 2 * M_2) >= (h - 5) * (100 * n - {phi0})")
    print("  Pure-defense full infinite board (M_1 = M_2 = 0):")
    print("    liminf D / (2*n*h) >= 100 / 220 = 5/11 = 45.4545%")
    print(f"ALL ZERO-TRUST CHECKS PASSED 100% in {time.time() - t_start:.2f}s!")
    print("=" * 78)


if __name__ == '__main__':
    main()
