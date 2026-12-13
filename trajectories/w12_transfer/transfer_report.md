# Width-12 Slanted Strip 1D Periodic Block Cutting & Response Transfer `W(H, S)` Report

All code, compiled binaries, and verified UNSAT proof certificates live in `/tmp/w12_transfer/`.
No repository files or `/tmp/slanted_*` files were modified.

## 1. Fast C++ `W(H, S)` Private-Leaf Equivalence Verified

- **Equivalence**: In Maker-Breaker without pass-counting, every soft target $s \in S$ is equivalent to adding a unique degree-1 private leaf vertex $p_s$ (forming hard edge $s \cup \{p_s\}$). White playing $p_s$ cancels $s$ without touching any other edge; Black playing $p_s$ is never optimal unless $s = \emptyset$ (in which case $\{p_s\}$ is size-1 and Black wins immediately).
- **Upgraded Solver**: `/tmp/w12_transfer/slanted_zone_wh.cpp` (768-bit `Mask`, Proof-Zone Pruning + exact integer Erdős-Selfridge $\sum 2^{-|r_e|} < 1/2$ White-win cutoff + bounded Hales-Jewett residual-pairing White-win cutoff, solving `W12_TRUE` internal `L=3` in 1 node vs >500k nodes).
- **Verification**: `/tmp/w12_transfer/test_equiv.py` independently verified **2,011 / 2,011** cases (edge cases + 2,000 random `(H, S)` instances) against `connectplay.response_transfer.safe` (**100% match**, WHITE=1,034, BLACK=977, 977/977 emitted attack DAGs verified bottom-up `(B, F)`).

## 2. Exact Geometric Structure of the Tilted Cut $t = y + \lfloor r/2 \rfloor = \lfloor x/2 \rfloor$

Partitioning $\mathbb{Z}^2$ under $\Lambda = \mathbb{Z}(12, 0) + \mathbb{Z}(2L, L)$ into disjoint blocks $B_{m,k}$ of area $N = 12L$ ($48L$ physical 7-in-a-row orbits):
- **Constant Crossing Defect Invariant**: For EVERY $L \ge 2$, **exactly 28** out of $48L$ physical 7-in-a-row orbits lack a $\ge 4$-cell single-block intersection (`ge4 = 48L - 28`):
  - $L = 2$: $68/96 = 70.83\%$ (`>15/16` needs $\ge 91/96$, skips $\le 5$)
  - $L = 3$: $116/144 = 80.56\%$ (`>15/16` needs $\ge 136/144$, skips $\le 8$)
  - $L = 4$: $164/192 = 85.42\%$ (`>15/16` needs $\ge 181/192$, skips $\le 11$)
  - $L = 5$: $212/240 = 88.33\%$ (`>15/16` needs $\ge 226/240$, skips $\le 14$)
  - $L = 6$: $260/288 = 90.28\%$ (`>15/16` needs $\ge 271/288$, skips $\le 17$)
  - $L = 8$: $356/384 = 92.71\%$ (`>15/16` needs $\ge 361/384$, skips $\le 23$)
  - $L = 10$: $452/480 = 113/120 = 94.17\% > 15/16 = 93.75\%$ (even with ZERO soft targets and ZERO $<4$-cell targets! However, the 120-cell, 162-edge pure $\ge 4$-cell block hits `BUDGET_EXCEEDED` at 300k nodes and has no static pairing, so no WHITE claim is made for $L \ge 4$ without a complete finite strategy certificate).
- **W12_TRUE Cut Structure**: For $L \ge 3$, every cut $t = kL$ splits 34 of the $19L$ `W12_TRUE` targets: 24 seven-cell H/D+ targets (each has a $\ge 4$-cell half), 4 four-cell `(2+2)` splits (`H 0123`, `H 89ab`, `D- 0369`, `D- 258b`), and 6 four-cell `(1+3)/(3+1)` splits (`D+ 0123`, `D+ 89ab`, `D- 147a` x 2). Baseline `nat_3hard` breaks on $L=2$ (468n), $L=3$ (246n), $L=4$ (6,505n), and $L=5$ (459,463n, top-cut move `t=L-1, r=5`).
- **Static Pairing Counting Bound**: Even with arbitrary private-leaf soft transfers, static pairing covers at most $6 \cdot (N/2) = 3N$ out of $4N$ orbits ($75\%$), because each physical pair lies on at most 6 seven-in-a-rows and each soft-leaf pair covers only 1 orbit.

## 3. Exact Z3 + Verified Attack-DAG UNSAT Proofs (22 Proof Files, 100% Self-Audited)

No `W(H, S)`-safe $>15/16$ or $48/48$ construction was found across $L \in \{2, 3, 4, 5, 6, 8, 10\}$ (Period-1 or Period-2 A/B, `W12_TRUE` or 46/48 relaxations). Every UNSAT proof below was independently audited by `/tmp/w12_transfer/audit_w12_transfer.py` (bottom-up pure-Python `(B, F)` DAG check on every core + independent Z3 UNSAT re-check):

### A. Full Unrestricted All-Orbit `L = 2` ($N = 24$, ALL 96 $\mathbb{Z}^2$ orbits, NO fixed strip base)
| Proof File | Scope | Coverage Target | Transfer Mode | Verified Attack DAGs | Verdict |
|---|---|---|---:|---:|---|
| `L2_s0_nosoft.json` | All 96 orbits | 96/96 (100%) | Hard only (`minH=2`) | 201 | **EXACT UNSAT** |
| `res_full_L2_s5_nosoft.json` | All 96 orbits | $\ge 91/96$ ($>15/16$) | Hard only (`minH=2`) | 3,114 | **EXACT UNSAT** |
| `b2_full_L2_s0_m3s2.json` | All 96 orbits | 96/96 (100%) | `W(H,S)` (`minH=3, minS=2`, soft on `lt4`) | 27 | **EXACT UNSAT** |
| `b2_full_L2_s5_m3s2_ms10.json` | All 96 orbits | $\ge 91/96$ ($>15/16$) | `W(H,S)` (`minH=3, minS=2`, soft on `lt4`, $\le 10$ soft orbits) | 1,446 | **EXACT UNSAT** |

### B. 1D Strip-Only `W12_TRUE` Cutting Along $S_0$ (Period-1 & Period-2 A/B across $L \in \{2, 3, 4, 5, 6, 8, 10\}$)
| Proof File | Period | $L$ | Coverage | Constraints | Verified DAGs | Verdict |
|---|---:|---:|---|---|---:|---|
| `s1d_P1_L2_s0_exact.json` | P1 | 2 | 96/96 (100%) | **Exact unrestricted** (`minH=2, minS=1`) | 445 | **EXACT UNSAT** |
| `s1d_P1_L2_s5_m3s2.json` | P1 | 2 | $\ge 91/96$ ($>15/16$) | `minH=3, minS=2` | 146 | **EXACT UNSAT** |
| `s1d_P2_L2_s11_m3s2.json` | P2 A/B | 2 | $\ge 181/192$ ($>15/16$) | `minH=3, minS=2` | 1,512 | **EXACT UNSAT** |
| `s1d_P1_L3_s0_m3s2.json` | P1 | 3 | 144/144 (100%) | `minH=3, minS=2` | 53 | **EXACT UNSAT** |
| `s1d_P2_L3_s0_m3s2.json` | P2 A/B | 3 | 288/288 (100%) | `minH=3, minS=2` | 220 | **EXACT UNSAT** |
| `s1d_P1_L4_s0_m3s2.json` | P1 | 4 | 192/192 (100%) | `minH=3, minS=2` | 39 | **EXACT UNSAT** |
| `s1d_P2_L4_s0_m3s2.json` | P2 A/B | 4 | 384/384 (100%) | `minH=3, minS=2` | 83 | **EXACT UNSAT** |
| `s1d_P1_L5_s0_m3s2.json` | P1 | 5 | 240/240 (100%) | `minH=3, minS=2` | 59 | **EXACT UNSAT** |
| `s1d_P2_L5_s0_m3s2.json` | P2 A/B | 5 | 480/480 (100%) | `minH=3, minS=2` | 224 | **EXACT UNSAT** |
| `s1d_P1_L6_s0_m3s2.json` | P1 | 6 | 288/288 (100%) | `minH=3, minS=2` | 51 | **EXACT UNSAT** |
| `s1d_P1_L8_s0_m3s2.json` | P1 | 8 | 384/384 (100%) | `minH=3, minS=2` (100% in 3-row boundary bands!) | 29 | **EXACT UNSAT** |
| `s1d_P2_L8_s0_m3s2.json` | P2 A/B | 8 | 768/768 (100%) | `minH=3, minS=2` | 84 | **EXACT UNSAT** |
| `s1d_P1_L10_s0_m3s2.json` | P1 | 10 | 480/480 (100%) | `minH=3, minS=2` (100% in 3-row boundary bands!) | 30 | **EXACT UNSAT** |
| `s1d_P2_L10_s0_m3s2.json` | P2 A/B | 10 | 960/960 (100%) | `minH=3, minS=2` | 134 | **EXACT UNSAT** |

**Universal Boundary Obstruction ($L \ge 6$):** In `s1d_P1_L8_s0_m3s2.json` (29 cores) and `s1d_P1_L10_s0_m3s2.json` (30 cores), **100% of the UNSAT cores lie strictly inside the two 3-row boundary bands $\{0, 1, 2\}$ and $\{L-3, L-2, L-1\}$** (whose `W12_TRUE` internal + crossing hypergraph is identical for all $L \ge 6$). Thus 1D strip-only `W12_TRUE` 100% covering with `minH=3, minS=2` is impossible for **ALL $L \ge 2$**!

### C. 2D Cross-Strip `W12_TRUE` Cutting (allowing transfers across adjacent strips $S_m \leftrightarrow S_{m\pm 1}$)
| Proof File | Period | $L$ | Coverage | Constraints | Verified DAGs | Verdict |
|---|---:|---:|---|---|---:|---|
| `b2_w12_P1_L2_s0_m3s2.json` | P1 | 2 | 96/96 (100%) | `minH=3, minS=2`, 2D cross-strip | 20 | **EXACT UNSAT** |
| `b2_w12_P2_L2_s0_m3s2.json` | P2 A/B | 2 | 192/192 (100%) | `minH=3, minS=2`, 2D cross-strip | 22 | **EXACT UNSAT** |
| `res_w12_P1_L4_s0.json` | P1 | 4 | 192/192 (100%) | `minH=3, minS=2`, 2D cross-strip | 72 | **EXACT UNSAT** |
| `b2_w12_P2_L4_s0_m3s2.json` | P2 A/B | 4 | 384/384 (100%) | `minH=3, minS=2`, 2D cross-strip | 448 | **EXACT UNSAT** |

(Note: An apparent `L=10` 2D cross-strip candidate `b2_w12_P1_L10_s0_m3s2.json.cand1.json` survived 3M center-biased nodes only because `order()` started at row 5; restricting to boundary rows `0..2` immediately refuted it in **21 nodes**!)

## 4. Reproducible Audit Command

```sh
/home/xzq/projects/connectplay/.venv/bin/python /tmp/w12_transfer/test_equiv.py
/home/xzq/projects/connectplay/.venv/bin/python /tmp/w12_transfer/audit_w12_transfer.py
```
