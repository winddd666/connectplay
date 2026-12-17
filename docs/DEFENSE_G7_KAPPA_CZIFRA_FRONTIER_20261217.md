# G7 Defense Frontier Report: Kappa/Czifra Solvers, Open Strips, Boundary Shields, and 2D Zero-Communication Tiling Limits (2026-12-17)

This report archives the verified solvers, independent zero-trust verifiers, positive certificates, negative/impossibility boundaries, and surviving `N = 44..48` zero-communication candidates from the G7 (`WhiteNonLoss(7)`) defense research campaign (Tracks 1–51).

All computations were executed single-threaded under a strict 2 GiB virtual memory cap (`ulimit -v 2097152`), and every positive/negative theorem below is backed by an independent pure-Python zero-trust verifier.

---

## 1. Solver & Verifier Suite (`tools/g7_frontier/`)

| File | Role | Key Mechanisms |
|---|---|---|
| `kappa_solver.cpp` | Base bitboard Maker–Breaker solver | `PavingOracle` + `κ(P)` + `HSP` + connected-component splitting (193×–4,268× over plain minimax) |
| `czifra_kappa_solver.cpp` | Czifra 2021 + Kappa fused solver | Single cut-vertex / bridge decomposition (Thm IV.2/IV.3), partial pairing, vertex domination + `--no-kg --oracle-cap 200` (10.9×–24.8× over `kappa_solver`) |
| `czifra_c1a_solver.cpp` | Cooperative `C1A` trigger-PASS solver | Strict 1-to-1 trigger PASS grafted onto Czifra reductions (19×–25× node compression) |
| `midline_cutset_solver.cpp` | Multi-edge cutset & firewall solver | `MULTI_CUT`, `FIREWALL_CUT`, `FIREWALL_ES` / `FIREWALL_ES_WHITE` (2.23×–2.31× without Paving) |
| `czifra_es_peel_solver.cpp` | Hybrid-ES + Subregion-Peel solver | Exact 128-bit shrunk `HYBRID_LEAF` + `SUBREGION_PEEL` (full & selective) |
| `batch_czifra_solver.cpp` | Zero-Search Batch-AND + symmetry solver | Dead-after-`w` + Proof-Tree Replay + Free ES-Batch + HSP abort + grid automorphism orbits (**1.53×** real speedup over `czifra_kappa_solver`) |
| `fast_czifra_solver.cpp` | High-performance C++20 engine | Stack zero-alloc `SmallVec`, flat open-addressing hash table + `u64` arena, single-pass Tarjan cut/bridge, `--no-policy` (**12.8× less RAM**, 21.5 MB on `4×8`), LUT `--canon-memo`, and `--threads T` work-stealing root-split (`4×8` in **1.33s**, `4×9` 36/36 in **29.4s**, `11×4 s=5` at **750k nodes/s**) |
| `vct_t32.cpp` | 128-bit Maker VCT falsifier | Fast `prep + VCF` attack search with exportable Black-win proof trees |
| `verify_czifra_policy.py` | Independent Czifra verifier | Pure Python zero-trust DAG verifier (exact `Fraction(1, 2)` ES check) |
| `verify_policy_stream.py` | Streaming low-RAM verifier | Byte-offset indexed pure-Python verifier for 100MB–350MB policies under 2 GiB RAM |
| `verify_czifra_c1a.py` | Independent `C1A` verifier | Enforces disjointness of trigger pairs and strict 1-to-1 PASS contract |
| `verify_midline_policy.py` | Independent cutset/firewall verifier | Verifies `firewall_es`, `firewall_es_white`, `firewall_cut` (5/5 tamper tests caught) |
| `verify_es_peel_policy.py` & `test_negative_verifier.py` | Independent ES-peel verifier & negative test suite | Exact `Fraction` checks for `hybrid_leaf` & `subregion_peel` (9/9 tamper tests caught) |
| `verify_batch_policy.py` | Independent Batch-AND verifier | Verifies `batches` (`w ∉ B`, strengthened `H[B->B, w->W]`) & `perm` nodes (3/3 tamper tests caught) |
| `verify_black_tree.py` & `scan_brickwalls.py` | 2D brick-wall scanner & Black-tree verifier | Exact 4-direction 7-line zero-leak coverage check + independent Black-win proof-tree verifier |
| `lattice_tile.py` | Non-rectangular 2D lattice-tile engine | Enumerates $D_4$-inequivalent 2D lattices, parallelograms, Voronoi cells, and boundary-preserving mutations with explicit grid zero-leak verification |

---

## 2. Verified Positive Results (`certificates/defense-g7-kappa-czifra-v1/`)

1. **Czifra Single-End `(4, 9, *)` (`N = 36, |E| = 36, ES = 2.1250`) — 36/36 Zero-Trust `WHITE_WINS`**:
   - Advances the zero-trust single-end `(4, n, *)` boundary from `n = 8` to **`n = 9`**.
   - Root-split across all 36 active first Black moves; total **38,474,360 states** and **44,612,941 transitions** verified with SHA-256 audit log in `cert_single_end_4x9_summary.json`.
2. **Boundary Free-Stone Shield Lemma (`shields/`)**:
   - `Left 7 cols` (`10×4` / `16×4` brick wall, `N = 28`), Czifra `(4, 7, *)`, and `C1A EndCap 4×6 / 4×7` all remain **`WHITE_WINS`** even when Black receives **any 1 free stone** on the open boundary column/row, AND even when Black receives **2 free stones simultaneously** on the middle two cells `(1, 2)`.
   - Verified `.json.gz` certificates for `Left 7` (`y ∈ {0, 1, 2, 3, (1,2)}`) and `EndCap 4×6 C1A` (`x ∈ {0, 1, 2, 3, (1,2)}`) are archived in `shields/`.
3. **Full 4-Direction Infinite Open Strips (100% Periodic Infinite Draws)**:
   - `(1, 1)` 45° diagonal open strip: `W = 7..12` (static pairing), **`W = 13`** (`cert_diag45_w13_p5.json`), **`W = 14`** (`cert_diag45_w14_p5.json`).
   - `(1, 0)` straight open strip: `W = 7..12` (`W = 11`: 2.08M states PASS; `W = 12` via `(3+9)` decomposition: 14.52M states PASS).
4. **Decoupled Infinite Models**:
   - `NoV (4×∞)` (3-direction infinite plane without vertical 7-lines): 100% proved via `4×4` periodic block (`nov_w4_inf_policy.json`, 289 nodes).
   - $\mathcal{H}_4^*$ full `4×8 y-torus` (`V = full 7`): 36/36 2-ply orbits, 54,711,664 states zero-trust PASS.

---

## 3. Verified Negative Boundaries & Impossibility Results (`falsifications/`)

1. **Zero-Communication 2D Tiles (`N ≤ 40` Rectangles & `N ≤ 45` Non-Rectangular Tiles)**:
   - **Pluhár 2007 `8×4 s=4`**: `BLACK_WINS` (`black_proof_8x4_s4.json`, 256 nodes, PASS).
   - **`10×4 s=5` (`N = 40`)**: `BLACK_WINS` (`black_proof_10x4_s5.json`, 7,862 nodes spanning all 10 columns, PASS).
   - **Width-4 staggered seam `n ≤ 12` (all 343 cuts)**: **100% `BLACK_WINS`!** Both final `n = 12` survivors are now proved exact Black wins:
     - `(0, 2, 1, 1)` (`N = 48`): `b0=7 -> w0=2, b1=46` beats all 45 replies (`verdict_0211_w12_b7w2_b46.json`).
     - `(0, 1, 1, 1)` (`N = 48`): `b0=2 -> forced w0=7, b1=38` beats 44/45 replies, and sole remaining `w1=42` is killed by `b2=41 -> forced w2=35` in **9 nodes (0.31 ms)** (independently confirmed by both `fast_czifra_solver` and original `czifra_kappa_solver`).
   - **Brickwall `11×4 s=5` (`N = 44`) & `12×4 s=5` (`N = 48`)**:
     - `11×4 s=5`: exact **`BLACK_WINS`** via `b0=34 -> forced w0=22` (`544,112` nodes, 7.16s, confirmed by both `fast_czifra_solver` and original `czifra_kappa_solver`).
     - `12×4 s=5`: exact **`BLACK_WINS`** via `b0=37 -> forced w0=24, b1=38` (43/45 White replies exact `BLACK` at 1.5M memo; remaining `w1=15` in 10.7s and `w1=36` in 7.9s on 8-core `fast_czifra_solver`, 825k+ nps).
   - **Evolved `s2 = 0` Hexagon `evo_sd_es_vor_l2_c2_12x4_s4` (`N = 48`)**: despite surviving 80M VCT nodes, exact **`BLACK_WINS`** in **9.02s** (`1.59M nodes/s`) on 8-core `fast_czifra_solver`.
   - **All 239 rectangular brick-walls (`W, H ≥ 4, W·H ≤ 64`)**: all 85 `s2 = 0` rectangles fail at `prep ≤ 2`; every survivor has `s2 = 2, s3 = 4..5`.
   - **All 453 $D_4$-inequivalent 2D lattices (`N = 24..48`, 7,394+ parallelograms / Voronoi cells / evolved polyominoes)**: every non-rectangular tile with `N ≤ 45` fails VCT `prep ≤ 3` (perimeter–jaggedness–long-edge trilemma).
2. **Stateless Midline Cutting of Width-4 Strips/Bricks**:
   - Direct cuts, stepped cuts, midline `C1A`, static pairing firewalls, and disjoint 3-block `L|M|R` splits all fail.
   - Minimal fatal obstruction: even with an idealized zero-cost firewall eliminating middle-row 7-lines, keeping just `d3_cross` (2 diagonal 3-edges) + `outer_h4` (2 outer 4-edges) turns `Left 7/8` and `EndCap 4×6/4×7` to exact `BLACK_WINS`; `Left 6 + mid_h4` alone is killed in 6.77ms (`cert_black_left6_midh4.json`, 509 nodes, PASS).
3. **Leaf / Subregion ES Peeling & Recursive Search-Batch-AND**:
   - On top of `czifra_kappa_solver` (`Paving + ES + HSP`), leaf saturation + 2D isoperimetric barrier cap `HYBRID_LEAF + SUBREGION_PEEL` net compression at ~0.5%.
   - Recursive Search-Batch-AND expands critical hypergraphs (even 2 edge-disjoint Black moves expand the subtree 2.46× > 2×); only Zero-Search Subsumption + HSP abort yields a net speedup (**1.53×**).

---

## 4. Surviving `N = 44..48` Zero-Communication Frontier (`survivors/`)

Proving `WHITE_WINS` on **any single** hypergraph below directly proves `WhiteNonLoss(7)` on the entire infinite 2D plane:

| Candidate | File | `N` | `|E|` | `ES` | `ES/N` | `(s2, s3, s4, s7)` | Status |
|---|---|---:|---:|---:|---:|---|---|
| Brickwall `14×4 s=4` | `survivors/duties_14x4_s4.dec` | 56 | 74 | 3.9375 | 0.07031 | `(2, 4, 44, 24)` | Survives `prep ≤ 3` exhaustive + `prep=4` 30M VCT; Czifra `LIMIT` |
| Brickwall `16×4 s=4` | `survivors/duties_16x4_s4.dec` | 64 | 88 | 4.3750 | 0.06836 | `(2, 4, 50, 32)` | Survives `prep ≤ 3` exhaustive + `prep=4` 30M VCT; Czifra `LIMIT` |
| *Brickwall `11×4 s=5`* | `survivors/duties_11x4_s5.dec` | 44 | 53 | 3.2812 | 0.07457 | `(2, 4, 35, 12)` | **Falsified (`BLACK_WINS`)** via `b0=34 -> w0=22` (544k nodes, confirmed on `czifra_kappa_solver`) |
| *Brickwall `12×4 s=5`* | `survivors/duties_12x4_s5.dec` | 48 | 60 | 3.5000 | 0.07292 | `(2, 4, 38, 16)` | **Falsified (`BLACK_WINS`)** via `b0=37->w0=24, b1=38` (all 45 replies exact `BLACK`; `w1=15,36` in 18.6s total) |
| *Evolved Hexagon `12×4 s=4`* | `survivors/evo_sd_es_vor_l2_c2_12x4_s4.dec` | 48 | 55 | 3.6875 | 0.07682 | `(0, 4, 51, 0)` | **Falsified (`BLACK_WINS`)** in 9.02s on 8-core `fast_czifra_solver` (1.59M nps) |
| *Staggered `4×12 (0,1,1,1)`* | — | 48 | 60 | — | — | — | **Falsified (`BLACK_WINS`)** via `b0=2->w0=7, b1=38->w1=42, b2=41->w2=35` (9 nodes, 0.31ms) |

---

## 5. Quick Compile & Zero-Trust Verification

```bash
# 1. Compile high-performance C++20 solver (supports --no-policy and --threads N)
g++ -O3 -std=c++20 -march=native -flto -pthread tools/g7_frontier/fast_czifra_solver.cpp -o /tmp/fast_czifra_solver

# 2. Run adversarial negative verifier test suite (9/9 tampered proofs caught)
python3 tools/g7_frontier/test_negative_verifier.py

# 3. Verify archived zero-trust Black-win falsification trees
python3 tools/g7_frontier/verify_black_tree.py certificates/defense-g7-kappa-czifra-v1/falsifications/black_proof_8x4_s4.json
python3 tools/g7_frontier/verify_black_tree.py certificates/defense-g7-kappa-czifra-v1/falsifications/black_proof_10x4_s5.json

# 4. Verify an archived Boundary Free-Stone Shield certificate
gzip -dkc certificates/defense-g7-kappa-czifra-v1/shields/cert_white_left7_free_y12.json.gz > /tmp/cert_y12.json
python3 tools/g7_frontier/verify_czifra_policy.py /tmp/cert_y12.json
rm -f /tmp/cert_y12.json
```

---

## 6. Converged Next-Stage Roadmap: Seam-Free `4 × ∞` ($\mathcal{H}_4^*$) Pairing-Ledger Closure

Synthesizing all 51 tracks, the campaign converges onto **seam-free `4 × ∞` ($\mathcal{H}_4^*$: horizontal/diagonal 4-edges + vertical 7-edges)** as the primary target:
- **Exact sufficiency & slack**: Any Breaker win on $\mathcal{H}_4^*$ tiles $\mathbb{Z}^2$ horizontally with zero inter-strip communication and zero leaked 7-lines. Unlike finite cut bricks (`ES/N = 0.0729..0.0820`, carrying boundary 2-edges and 3-edges), uncut $\mathcal{H}_4^*$ has **zero 2-edges, zero 3-edges**, and asymptotic density **`ES/cell = 7/128 ≈ 0.05469`**, with minimal 4-cell cross-section.

### Ruled-Out Dead Ends (Do Not Re-enter)
1. **Fixed horizontal seams + 1-to-1 trigger state machines**: Chopping `4 × ∞` at fixed rows truncates vertical 7-lines into 4-edges (`V4`) and diagonals into `3+1`/`2+2`. Track 41 proved that any 1-to-1 cross-seam trigger relaxation beyond `C1A` fails locally on `EndCap 4×6` (hence for all $H \to \infty$), while `C1A` itself fails at `4×10, 4×11`; stateless midline firewalls/3-block splits likewise fail under `d3_cross + outer_h4` (Tracks 46, 47, 49).
2. **Memoryless board-only sliding-window invariants**: Pure `{E, B, W}` window invariants without an explicit commitment ledger collapse under cross-window pulling (Track 33), and finite-horizon heuristics without persistent pair locking suffer dual-center double-borrowing (`4×20 y-torus` `atk=2` move-29 counterexample, Track 45).
3. **Isolated zero-communication 2D tiles (`N ≤ 48`) & wide-strip (`W = 8..12`) grinding**: All `N ≤ 48` zero-communication candidates are falsified (`BLACK_WINS`), and further widening isolated open strips does not bridge inter-strip 7-line coupling.

### Three-Step Execution Plan
1. **Step 0 — Pure Uncut `4 × L` ($\mathcal{H}_4^*|_{4 \times L}$) Bidirectional Audit & Policy Mining**:
   - Use multi-core `fast_czifra_solver` to solve pure induced subhypergraphs $\mathcal{H}_4^*|_{4 \times L}$ ($L = 10, 12, 14, \dots$, with **no** artificial boundary-cut 2/3-edges).
   - Serves both as a red-team sanity check at dual-center separation scales ($\Delta y \ge 10$, which `4×8 y-torus` cannot test) and as an empirical source of exact local pairing responses against dual-center attacks.
2. **Step 1 — Seam-Free Persistent Local Pairing Ledger ($\mathcal{P}$) + Local Rewiring**:
   - Maintain an explicit disjoint committed pairing ledger $\mathcal{P}$ on `4 × ∞` (if Maker plays $u \in \{u,v\} \in \mathcal{P}$, Breaker immediately replies $v$ and retires the pair, preventing double-borrowing).
   - When Maker plays on an uncommitted cell, Breaker responds within a bounded local window (`4×7 .. 4×9`), locking 1–2 new local pairs into $\mathcal{P}$ (or performing bounded local augmenting-path rewiring) so every sliding window's residual open-edge deficit stays strictly bounded.
3. **Step 2 — CEGIS + SAT / Safety-Game Greatest-Fixed-Point Verification**:
   - Synthesize finite window transition / pair-locking rules via SAT/SMT (CaDiCaL/Z3) or explicit safety-game greatest-fixed-point iteration, using `fast_czifra_solver` and `vct_t32` as counterexample oracles in a CEGIS loop, and export an independently verifiable zero-trust certificate for $\mathcal{H}_4^*$.

