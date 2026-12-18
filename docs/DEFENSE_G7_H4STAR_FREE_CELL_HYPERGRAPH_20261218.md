# Seam-Free $4 \times \infty$ ($\mathcal{H}_4^*$) Free-Cell Hypergraph Conservation, Sharp Double-Fork Horizon Phase Transitions, and Window Live-Edge Potential Crossover Theorems

**Date**: 2026-12-18
**Base Commit**: `6627658` (`docs/AUDIT_PR45_HELLY_FREE_MOVE_LIMITATIONS_20261218.md`, auditing PR #45 `49c7ff2`)
**Scope**: Complete resolution of all 4 audit findings in `6627658`, formal derivation of 9 structural theorems on the Free-Cell Hypergraph $\mathcal{F}(B, W, \mathcal{P})$ (verified in `< 1s` by the pure-stdlib 10-check zero-trust suite `certificates/defense-g7-h4star-helly-v2/verify_all.py`), a $328\times$-accelerated $4/7$-Boolean Free-Cell Partition 2-QBF engine with unrestricted multi-pair Hales–Jewett inner packing (`tools/g7_h4star_helly/adversarial_box_2qbf.py`), and `1.096M`-state one-sided `df-pn` red-team verification.

## 1. Resolution of PR #45 Audit Findings (`6627658`)

1. **Cross-Window `(2, 2)` 10-Row Span & True Intersecting `(2, 2)` 2-Helly (Audit Defect 1)**:
   - An overlapping diagonal $D_4^+(9..12)$ and vertical $V_7(x=3, 12..18)$ share cell $\begin{pmatrix} 3 \\ 12 \end{pmatrix}$ and span $10 > 7$ rows, escaping single-window $4 \times 7$ scans.
   - Simultaneously, demanding bridges between row-overlapping edges with $F(e_1) \cap F(e_2) = \emptyset$ (or colinear $V_7$s sharing identical 2-cell free sets $|F(V_a) \cap F(V_b)| = 2$, where a single forced reply kills both) creates spurious false-death conflicts.
   - **Exact Criterion**: Two live `er == 2` edges $(e_1, e_2)$ form an immediate 1-move double-threat fork if and only if $|F(e_1) \cap F(e_2)| = 1$ and no active pair $p \in \mathcal{P}$ bridges $(e_1 \setminus e_2)$ and $(e_2 \setminus e_1)$.

2. **`g=6` Move-11 Free-Move Rewiring False Death (Audit Defect 2)**:
   - Resolved under $\Phi_{v2}$ via $w = \begin{pmatrix} 0 \\ 11 \end{pmatrix} + \left\{\begin{pmatrix} 1 \\ 13 \end{pmatrix}, \begin{pmatrix} 3 \\ 13 \end{pmatrix}\right\}$ and under $\Phi_{v4}$ via $w = \begin{pmatrix} 0 \\ 10 \end{pmatrix}$ (`0` depth-5 pure-stone VCF).

3. **Higher-Order Multi-Edge Free-Cell VCFs, `V7-Split-1` Dichotomy & Non-Adjacent `V7` Gap-Skipping (Audit Defect 3)**:
   - Characterized and proved the logical independence of `V7-Barrel-2`, `V7-Ladder-2`, and `4-Edge Triangle FreeVCF_3` (Check 3), closed the **Non-Adjacent Overlapping `V7` Gap-Skipping Obstruction** ($1 \le y_b - y_a \le 5$ and $y_c - y_a \le 6$, Check 7), and proved the **Exact `V7-Split-1` Dichotomy** & **Non-Degenerate `V7-Barrel` Characterization** (Check 9).

4. **9 / 10,000 Heuristic Controller Losses on `4 × 24` (Audit Defect 4)**:
   - Upgraded `tools/g7_h4star_helly/h4star_helly_controller.cpp` with 64-bit pair-signature bridge-aware `LocalVCF` + 1024-slot Zobrist cache, 1-Quiet-Move VCT shield, conflict-driven 2-pair DFS repair, `Retirement-WarmLock`, non-degenerate general overlapping `V7` barrel/ladder/`V7-Split-1` detection, and attacked-only (`b_cnt >= 1`) `win_raw_es` window centrality: **`0 / 10,000` Black wins (`100.00%` survival, `9 / 9` audit failure seeds cured)**, **`0` Black wins across `223,944` 14-ply top-6 adversarial DFS nodes**, **`12 / 12` deterministic `df-pn` crack regressions (`R1..R12`) `100% BLOCKED`**, and **`0` Black wins across `1,096,635` unique Zobrist DAG states** on uncut `4 × 12 (buf=0)`.

## 2. Nine Exact Structural Theorems on $\mathcal{H}_4^*$

### Theorem 1 (Free-Cell Hypergraph Exact Conservation — Check 1)

For every live edge $e \in \mathcal{H}_4^*$, $F(e) := e \setminus (B \cup W \cup \mathrm{supp}(\mathcal{P}))$ satisfies $|F(e)| = \mathrm{eff\_rem}(e)$. Under every internal or straddling pair retirement $(b = u_r,\ w = v_r,\ \mathcal{P}' = \mathcal{P} \setminus \{p_r\})$,

$$B' \cup W' \cup \mathrm{supp}(\mathcal{P}') \equiv B \cup W \cup \mathrm{supp}(\mathcal{P}),$$

so every surviving live edge ($v_r \notin e$) satisfies $F'(e) \equiv F(e)$ identically (`2,400 / 2,400` retirements verified).

### Theorem 2 (Logical Independence of Higher-Order Free-Cell Motifs — Check 3)

`V7-Barrel-2`, `V7-Ladder-2`, and `4-Edge Triangle FreeVCF_3` are pairwise logically independent above $\min_e |F(e)| \ge 2 \land \text{fork22} = 0$, each admitting an exact depth-3/4 pure-stone Black VCF win; outlawing `V7-Ladder-2` inductively collapses multi-rung vertical quiet ladders.

### Theorem 3 ($4 \times 7$ Window Free-Cell Parity & Horizon Radius $R_{\mathrm{edit}} \ge 6$ — Check 4)

Across all `19,160` partitions $(n_B, n_W, n_S, n_I, n_F)$ of a 28-cell $4 \times 7$ window $W_k$:

$$2(n_B + n_S + n_I) + n_F = 28 + \Delta_{\mathrm{bal}}(W_k) \implies n_F \equiv \Delta_{\mathrm{bal}}(W_k) \pmod 2.$$

Thus $R_{\mathrm{edit}} = 4$ is strictly falsified (confirmed by the 2-QBF Iter-14 witness where $W_{[3..9]}$ has unique remaining free cell $\begin{pmatrix} 2 \\ 3 \end{pmatrix}$ at $|3 - 8| = 5 > 4$), whereas even $C_{\mathrm{bal}} = 4$ forces $n_F \ge 2$ pre-move ($\ge 1$ remaining free cell within $|y - c_y| \le 6$).

### Theorem 4 (The Dual-Window Pinch False-Death Theorem — Check 6)

Any uniform per-window raw stone-balance cap $\Delta_{\mathrm{bal}}(W_k) \le C_{\mathrm{bal}}$ suffers an unavoidable **global false-death** on completely dead boards (`0` live edges, `real_VCF = False`, unsolvable even at full-board $R_{\mathrm{edit}} = \infty$): on `4 × 19` ($c_y = 9$) with $\mathcal{P}_0 = \emptyset$, row $9$ having $\begin{pmatrix} 0 \\ 9 \end{pmatrix}$ free and $\begin{pmatrix} 1 \\ 9 \end{pmatrix}, \begin{pmatrix} 2 \\ 9 \end{pmatrix}, \begin{pmatrix} 3 \\ 9 \end{pmatrix} \in W_0$, and $W_{[3..9]}, W_{[9..15]}$ both at $\Delta_{\mathrm{bal}} = 4$ with every edge containing a White stone, Black playing $b = \begin{pmatrix} 0 \\ 9 \end{pmatrix}$ pushes both windows to $\Delta_{\mathrm{bal}} = 5$ with row $9$ full and zero pairs to release, so no single White stone $w$ can restore both windows. Consequently, a true infinite-strip closed invariant $\Phi^*$ **must** be formulated purely on live hyperedges ($\Psi \equiv 0$ on dead windows), never on dead-edge stone counts.

### Theorem 5 (Zombie-Pair Elimination & Polymorphic Auto-Unpair Conservation — Check 7)

1. Deleting any active **True Zombie Pair** $p \in \mathcal{P}$ ($\forall e_0 \supseteq p,\ e_0 \cap W \neq \emptyset$) leaves the live-edge set invariant (`live'(e) == live(e)`), monotonically expands $F'(e) \supseteq F(e)$, and never creates a new `(2, 2)`, `V7-Barrel`, `V7-Ladder`, or `Tri4E` motif (`1,000 / 1,000` randomized hypergraph states verified).
2. Playing White stone $w$ while automatically unpairing whatever active pair held $w$ never wakes up any surviving edge $e \not\ni w$ (since any cover pair of $e$ touching $w$ would imply $w \in e$, which is killed by $w \in W'$).

### Theorem 6 (Non-Adjacent `V7` Gap-Skipping & Sharp `7 / 8 / 9`-Row Double-Fork Horizon — Checks 7 & 8)

1. **Gap-Skipping Obstruction**: Adjacent-only `V7-Barrel-2` $(y, y+1, y+2)$ and `V7-Ladder-2` $(y, y+1)$ can be bypassed by stride-2/stride-3 overlapping `er == 3` vertical edges (e.g. $V_{[3..9]}$ and $V_{[6..12]}$ at `er = 3` while $V_{[4..10]}$ and $V_{[5..11]}$ sit at `er = 4`), forcing generalized overlapping checks across all $1 \le y_b - y_a \le 5$ and $y_c - y_a \le 6$.
2. **13-Row Column Pigeonhole Lemma & Sharp `7 / 8 / 9`-Row Phase Transition**: Exhaustively across all $2^{12} = 4,096$ column free-cell masks on $[c_y - 6 .. c_y + 6]$ under `No V7-Double` ($1 \le y_b - y_a \le 5$), when both $V_{[c_y - 6 .. c_y]}$ and $V_{[c_y .. c_y + 6]}$ have $|F| \le 3$, the maximum vertical span between any free cell in $V_{[c_y - 6 .. c_y]} \setminus \{c_y\}$ and any free cell in $V_{[c_y .. c_y + 6]} \setminus \{c_y\}$ is **at most $7$** (extremal mask $\{1, 5, 6, 7, 8\} \implies 8 - 1 = 7$). Combining this with our $328\times$-faster $4/7$-Boolean Free-Cell Partition 2-QBF engine across **all $3^{68} \approx 2.78 \times 10^{32}$ pair-free states** of `4 × 17` (`adversarial_box_2qbf.py --mode double-fork-phase`) yields an **exact universal `SAT -> UNSAT` phase transition**:
   - Single-column dual-`V7` span: $\max \Delta y = \mathbf{7}$;
   - Interior columns $b_x \in \{1, 2\}$ (`V7` reach $6$ + diagonal reach $2$): `SAT` (`real_VCF = True`) for $\text{gap} \le 7$, **`UNIVERSAL UNSAT` at $\text{gap} = 8 = 6 + 2$** (`2.46s`);
   - Boundary columns $b_x \in \{0, 3\}$ (`V7` reach $6$ + diagonal reach $3$): `SAT` (`real_VCF = True`) for $\text{gap} \le 8$, **`UNIVERSAL UNSAT` at $\text{gap} = 9 = 6 + 3$** (`2.45s`).

### Theorem 7 (Arbitrary-State VCF Chain Extension & Discounted Single-Endpoint Pair Weight)

On arbitrary unreachable pre-states (without bounded-depth Free-VCF exclusion), any finite motif list of depth $d$ admits a depth-$(d+1)$ forcing precursor chain across adjacent windows, and single-endpoint pair touches on cold `raw_rem == 4` edges must carry strictly lower potential weight than real Black stones so cover-pair locking remains strictly potential-decreasing.

### Theorem 8 (Exact `V7-Split-1` Quiet-Fork Dichotomy & Non-Degenerate `V7-Barrel` Characterization — Check 9)

1. **`V7-Split-1` Dichotomy**: Exhaustively across all $\sum_{\Delta y = 1}^{5} 2^{7 + \Delta y} = 7,936$ column free-cell masks (`1,854` valid masks with $|F(V_0)|, |F(V_{\Delta y})| \in \{2, 3\}$):
   - Playing a shared free cell $q \in F(V_0) \cap F(V_{\Delta y})$ simultaneously drops both $V_0, V_{\Delta y}$ to $|F'| \le 2$ with **disjoint** remaining free sets $F'(V_0) \cap F'(V_{\Delta y}) = \emptyset$ (preventing any single White stone $w$ from killing both $V_0$ and $V_{\Delta y}$) **if and only if** $|F(V_0) \cap F(V_{\Delta y})| = 1$ (**`945 / 945`** masks when $|F(V_0) \cap F(V_{\Delta y})| = 1$, vs. **`0 / 909`** masks when $|F(V_0) \cap F(V_{\Delta y})| = 0$ [`517`] or $\ge 2$ [`392`]).
   - On pure `(|F|=3, |F|=3)` pairs (`683` masks with zero pre-existing `|F|=2` threats), $q \in F(V_0) \cap F(V_{\Delta y})$ creates a 1-move quiet disjoint `(2, 2)` vertical split **if and only if** $|F(V_0) \cap F(V_{\Delta y})| = 1$ (`349 / 349` vs. `0 / 334`).
2. **Non-Degenerate `V7-Barrel` Characterization**: For any three overlapping vertical edges $V_a, V_b, V_c$ ($y_a < y_b < y_c,\ y_c - y_a \le 6$) with $|F| \in \{2, 3\}$, whenever $(V_i \triangle V_j) \cap F = \emptyset$ for any pair, $F(V_i) = F(V_j)$ collapses $\{F(V_a), F(V_b), F(V_c)\}$ to $\le 2$ distinct hyperedges (`100%` verified across all degenerate masks); true `V7-Barrel` requires pairwise non-empty free-cell symmetric differences.

### Theorem 9 (Scalar $4 \times 7$ Window Live-Edge Potential Crossover & Impossibility Theorem — Check 10)

Consider the general scalar $4 \times 7$ window live-edge potential $\Psi_{w_2, w_3}(W_k) := \sum_{e \subseteq W_k \text{ live}} (w_2 [|F(e)| = 2] + w_3 [|F(e)| = 3]) \le C_\Psi$ together with all depth-3 structural motifs (`fork22`, `coupled(gap <= 9)`, `V7-Split-1`, non-degenerate `V7-Barrel`, `V7-Ladder-2`, `Tri4E`), evaluated under our **Exact Z3 Unrestricted Multi-Pair Hales–Jewett Inner Packing Oracle** (`adversarial_box_2qbf.py --mode exact-psi-crossover`, which uncovered genuine `7`–`9`-pair coordinated Hales–Jewett mini-packings invisible to `|A| <= 2` greedy locking):

1. **5-Edge Cross-Window `Tri4E`-Precursor VCF at $\max_k \Psi_{3, 1}(W_k) = \max_k \Psi_{2, 1}(W_k) = 3$**:
   - The 5-edge configuration on `4 × 17` consisting solely of $D_4^-(5..8)$ ($|F| = 2$ on $\left\{\begin{pmatrix} 0 \\ 8 \end{pmatrix}, \begin{pmatrix} 3 \\ 5 \end{pmatrix}\right\}$), $V_7(x=0, 7..13)$ ($|F| = 3$ on $\left\{\begin{pmatrix} 0 \\ 8 \end{pmatrix}, \begin{pmatrix} 0 \\ 10 \end{pmatrix}, \begin{pmatrix} 0 \\ 13 \end{pmatrix}\right\}$), and the $|F| = 3$ triangle $\{H_4(13),\ D_4^+(13..16),\ D_4^-(12..15)\}$ has **only `5` live edges on the entire board**, satisfies **every** depth-3 motif, and achieves $\max_k \Psi_{3, 1}(W_k) = \max_k \Psi_{2, 1}(W_k) = \mathbf{3}$ (at most `3` live edges in every $4 \times 7$ window), yet Black playing $b = \begin{pmatrix} 0 \\ 8 \end{pmatrix}$ forces a depth-4 pure-stone VCF win (`real_VCF = True`).
2. **Full-Board $R_{\mathrm{edit}} = \infty$ Odd-Pentagon Pinch False-Death Even at $\Psi_{3, 1}(W_k) \le 4$**:
   - Conversely, even relaxing the window cap to $\Psi_{3, 1}(W_k) \le 4$ ($m_3 = 4 > 3$) already admits an exact 2-QBF Iter-4 safe counterexample (`real_VCF = False`, verified on both $b_x = 0$ and $b_x = 1$ with $\mathcal{P}_0 = \emptyset$) where row $8$ becomes `100%` occupied after $b = \begin{pmatrix} 0 \\ 8 \end{pmatrix}$, pinching an Odd Pentagon ($C_5$) of five interlocking $|F| = 3$ edges in $W_2$ (`rows 2..8`) against $\{V_7(0, 8..14), V_7(1, 8..14), D_4^+(11..14)\}$ in `rows 8..16`. Exhaustive subboard matching + cross-pair enumeration in Check 10 proves in `< 0.05s` that `n_w2 == 0` whenever $w \notin \text{rows } 2..7$ and `n_upper == 0` whenever $w \notin \text{rows } 9..16$, establishing **`R_inf_solves = False`** across **all** global multi-pair packings $|P_1| < \infty$.
3. **Structural Impossibility Corollary**: Because the `real_VCF = True` threshold ($\max_k \Psi_{3, 1} = 3$) lies **strictly below** the `R_inf_solves = False` false-death regime ($\Psi_{3, 1} \le 4$), **no** finite depth-3 motif list combined with a 1-ply $\ell_\infty$ per-window scalar edge-count cap can close universally on $\mathcal{H}_4^*$. Universal closure requires **(a)** bounded-depth topology-aware Free-Cell VCF exclusion $\neg\mathrm{HasFreeVCF}_d(\mathcal{F}, \text{bridge})$ ($d \ge 4$) and **(b)** amortized/banked pair surplus across overlapping windows rather than a hard single-window $\ell_\infty$ cliff.

## 3. `1.096M`-State One-Sided `df-pn` Red-Team & `4 × 24` Deep Benchmark

- **12 / 12 Deterministic `df-pn` Regressions (`R1..R12`)**: **`100% BLOCKED`** (curing both `R11` 23-move `4×24` EmptyWin-Pinch via attacked-only `b_cnt >= 1` `win_raw_es` and `R12` 18-move `4×12` Centrality-Guard while preserving intra-window `d_es[c]`).
- **Uncut `4 × 12 (buf=0)` One-Sided `df-pn`**: **`0 BLACK WINS`** across `40,512` expanded nodes and **`1,096,635` unique Zobrist DAG states** (`max_black_moves = 16`, `47.31s`).
- **`4 × 24` Full-Board Adversarial Playouts & 14-Ply DFS**: **`0 / 10,000` Black wins (`100.00%` survival)** and **`0` Black wins across `223,944` 14-ply top-6 adversarial DFS nodes**.
- **Deep `4 × 24 (buf=4)` Horizon Diagnostic (`R13`)**: Pushed one-sided `df-pn` failure depth monotonically from `19 -> 22 -> 23 -> 25` moves, where the 25-move trace `R13` empirically exhibits Theorem 4's Dual-Window Pinch (`bal_cap = 4` forcing `W = (0, 11)` on Turn 23 to keep `local bal_over == 0` in $W_{[5..11]}$ at the cost of leaving an unblocked `raw22_inter` threat on row $8$).

## 4. Reproducibility

```bash
python3 -B certificates/defense-g7-h4star-helly-v2/verify_all.py
python3 -m unittest discover -s tests -p "test_h4star_helly_v2.py" -v
/home/xia/projects/connectplay/.venv-z3/bin/python tools/g7_h4star_helly/adversarial_box_2qbf.py --mode double-fork-phase --H0 8 --R 6 --ext-rows 2
/home/xia/projects/connectplay/.venv-z3/bin/python tools/g7_h4star_helly/adversarial_box_2qbf.py --mode exact-psi-crossover --H0 8 --R 6 --ext-rows 2 --w2 3 --w3 1 --c-psi 4
```
