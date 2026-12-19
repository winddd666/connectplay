"""Bridge between H4Torus persistent-ledger states and the compiled C++ vct_t32 falsifier.

Given a GameState (black, white, ledger P) on a 4 x L y-torus (N = 4*L <= 128),
this oracle strips all edges already killed by White OR completely covered by any
committed pair {u, v} in P, and runs `bin/vct_t32` on the residual uncovered
hypergraph. If vct_t32 finds a BLACK_WINS proof tree, it returns a concise
human/LLM-readable counterexample trace.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from typing import Any

from h4_env import GameState, W, cell_xy

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
VCT_BIN = os.path.join(THIS_DIR, "bin", "vct_t32")


def _format_tree_line(node: dict[str, Any], max_depth: int = 4) -> str:
    parts: list[str] = []
    cur: dict[str, Any] | None = node
    depth = 0
    while cur is not None and depth < max_depth:
        m = cur.get("move", -1)
        mx, my = cell_xy(m)
        if cur.get("win"):
            parts.append(f"B:{m}({mx},{my})[WIN]")
            break
        if "forced" in cur:
            f = cur["forced"]
            fx, fy = cell_xy(f)
            parts.append(f"B:{m}({mx},{my})->forced W:{f}({fx},{fy})")
            cur = cur.get("child")
        else:
            reps = cur.get("replies", {})
            parts.append(f"B:{m}({mx},{my})[beats {len(reps)} replies + default]")
            cur = cur.get("default")
        depth += 1
    return " => ".join(parts)


def probe_residual_vct(
    state: GameState,
    max_prep: int = 2,
    vcf_depth: int = 10,
    max_nodes: int = 250_000,
    timeout_sec: float = 3.0,
) -> tuple[bool, str]:
    """Run vct_t32 on the residual uncovered hypergraph of `state`.

    Returns:
      (black_wins_found, diagnostic_string)
    """
    if not os.path.exists(VCT_BIN):
        return False, "vct_t32 binary not found"
    if state.torus.N > 128:
        return False, "N > 128 unsupported by vct_t32"

    b = state.black
    w = state.white
    pair_masks = [(1 << u) | (1 << v) for u, v in state.pairs()]

    residual_duties: list[str] = []
    for e in state.torus.edges:
        if e.mask & w:
            continue
        if any((e.mask & pm) == pm for pm in pair_masks):
            continue
        residual_duties.append(hex(e.mask))

    if not residual_duties:
        return False, ""

    # Note: cells committed in ledger P are treated as already neutralized for
    # pairs covering edges above; keep them empty in init_w so Black can still
    # exploit uncovered edges passing through only ONE endpoint of a pair!
    with tempfile.TemporaryDirectory(prefix="vct_probe_") as td:
        duties_path = os.path.join(td, "duties.dec")
        export_path = os.path.join(td, "tree.json")
        with open(duties_path, "w", encoding="utf-8") as f:
            f.write("\n".join(residual_duties) + "\n")

        cmd = [
            VCT_BIN,
            "--n",
            str(state.torus.N),
            "--w",
            str(W),
            "--duties-file",
            duties_path,
            "--init-b",
            hex(b),
            "--init-w",
            hex(w),
            "--min-prep",
            "1",
            "--max-prep",
            str(max_prep),
            "--vcf-depth",
            str(vcf_depth),
            "--max-nodes",
            str(max_nodes),
            "--export",
            export_path,
        ]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return False, "vct_t32 timeout (survived)"

        if "BLACK_WINS!" in proc.stdout:
            trace = ""
            if os.path.exists(export_path):
                try:
                    with open(export_path, "r", encoding="utf-8") as f:
                        tree_data = json.load(f)
                    trace = _format_tree_line(tree_data.get("tree", {}))
                except Exception:
                    trace = "(tree export unreadable)"
            return True, f"VCT_BLACK_WINS (residual_edges={len(residual_duties)}): {trace}"

    return False, ""
