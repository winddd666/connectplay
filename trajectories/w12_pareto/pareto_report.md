# Width-12 Slanted Strip (`S_m = {12m <= x - 2y <= 12m + 11}`): Complete Pareto-Frontier Classification, Open-Window Refutation Bundle, and `>=4`-Cell Core Analysis

All scripts, JSON bundles, verified open-window attack DAGs, and standalone zero-trust audit tools are in `/tmp/w12_pareto/`.

---

## 1. Exact Projections & Per-Direction Pareto Frontiers (`skip <= 2`)

Under strip coordinate `r = x - 2y in {0, ..., 11}` and rules-v1 directions oriented toward increasing `r`:
- **H** `(1, 0)`, `delta_r = +1`: `start = 0..5` give full 7-cell strips (`0123456..56789ab`); `start = 6..11` split into `(6+1), (5+2), (4+3), (4+3), (5+2), (6+1)`.
- **D+** `(-1, -1)`, `delta_r = +1`: identical residue projections to H (but distinct 2D geometry: `dy = -1` vs `dy = 0`).
- **V** `(0, -1)`, `delta_r = +2`: decouples into even (`{0,2,4,6,8,a}`) and odd (`{1,3,5,7,9,b}`) residues; `start = 0..11` yield pieces of sizes `(6,1), (5,2), (4,3), (4,3), (5,2), (6,1)` on each parity.
- **D-** `(1, -1)`, `delta_r = +3`: **Exact uniqueness theorem for `max_skip <= 3`**:
  - `start in {0, 3, 6, 9}` have strip intersections `{0369, 036}`, `{0369, 369}`, `{0369, 69, 0}`, `{0369, 03, 9}` — EVERY alternative to `0369` is a proper subset of `0369`!
  - Symmetrically for `{1, 4, 7, 10}` (`147a`) and `{2, 5, 8, 11}` (`258b`).
  - Therefore, skipping 1, 2, or even 3 classes in D- leaves at least one class in each mod-3 residue class, which still requires a subset of `0369` / `147a` / `258b`, whose weakest choice (`0369, 147a, 258b`) already covers all 12 classes at **cost 0**. Hence **D- has exactly 1 Pareto-minimal family `{0369, 147a, 258b}` at cost 0, and 0 new families at cost 1 or cost 2**.

| Direction | `cost = 0` | `cost = 1` | `cost = 2` | Total (`<= 2`) |
| --- | ---: | ---: | ---: | ---: |
| **H** `(1, 0)` | 5 | 26 | 61 | 92 |
| **D+** `(-1, -1)` | 5 | 26 | 61 | 92 |
| **V** `(0, -1)` | 25 | 40 | 46 | 111 |
| **D-** `(1, -1)` | 1 | 0 | 0 | 1 |

---

## 2. Full 4-Direction Model Counts & Global Cross-Cost Pareto Theorem

Modulo the unique non-trivial strip-preserving $D_4$ symmetry, the half-turn $(x, y) \mapsto (11 - x, -y)$ ($r \mapsto 11 - r$, shifted cut $t \mapsto 5 - t$):

| Skip Cost | Coverage | Total Models | Mod Half-Turn Symmetry | `min_len = 2` (mod sym) | `min_len = 3` (mod sym) | `min_len >= 4` (mod sym) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **0** | 48/48 (100.00%) | **625** | **315** (5 self-sym) | 273 | 41 | **1** (`W12_TRUE`) |
| **1** | 47/48 (97.92%) | **7,500** | **3,750** (0 self-sym) | 3,210 | 532 | **8** |
| **2** | 46/48 (95.83% > 15/16) | **43,700** | **21,867** (34 self-sym) | 18,346 | 3,453 | **68** |
| **Total `<= 2`** | `>= 46/48` | **51,825** | **25,932** | 21,829 | 4,026 | **77** |

### Global Cross-Cost Pareto Frontier (`cost <= K`)
For each budget $K \in \{0, 1, 2\}$, we computed the exact set of models $F$ with $\text{cost}(F) \le K$ that are not dominated by any strictly weaker model $G$ with $\text{cost}(G) \le K$:
- **`K <= 0`**: all **625** cost=0 models (**315** mod sym).
- **`K <= 1`**: all **7,500** cost=1 models (**3,750** mod sym) — every cost=0 model is strictly dominated by a cost=1 relaxation.
- **`K <= 2`**: all **43,700** cost=2 models (**21,867** mod sym) — every cost=0 and cost=1 model is strictly dominated by a cost=2 relaxation.

**Logical Consequence**:
- Refuting a cost=2 model (or an even weaker minimal sub-model $S \preceq M$) on an **open** window automatically refutes EVERY stronger cost=0, cost=1, and cost=2 model dominating $S$ on the infinite strip $S_0$.
- Conversely, because some cost=2 models survive (notably all 68 `>=4`-cell models), cost=0 and cost=1 models dominating a surviving cost=2 model are still tested at their own level.

---

## 3. Verified Open-Window Refutation Bundle (`witness_dags.json`)

Using `/tmp/w12_pareto/slanted_zone` on **open shifted windows** (`shift=True`, `cyclic=False`, `L = 4..9`), extracting the exact minimal sub-model $S$ of patterns actually used by each winning Black strategy DAG, remapping to $S$, and minimizing redundant sub-models, we obtained **176 minimal sub-model open-window attack DAGs** in `/tmp/w12_pareto/witness_dags.json`.

Every one of the 176 DAGs was independently verified by `/tmp/w12_pareto/audit_w12_pareto.py` (pure-Python arbitrary-bitmask bottom-up `(B, F)` implication verification + physical $\mathbb{Z}^2$ rules-v1 7-in-a-row collinearity audit + exact dominance propagation across all 25,932 canonical models):

| Cost | Refuted (mod sym) | Unrefuted (mod sym) | Refuted by `min_len` | Unrefuted by `min_len` |
| ---: | ---: | ---: | --- | --- |
| **0** (48/48) | **272 / 315** (**86.35%**) | 43 | `{2: 263, 3: 9}` | `{2: 10, 3: 32, 4: 1}` |
| **1** (47/48) | **3,112 / 3,750** (**82.99%**) | 638 | `{2: 2998, 3: 114}` | `{2: 212, 3: 418, 4: 8}` |
| **2** (46/48) | **17,075 / 21,867** (**78.09%**) | 4,792 | `{2: 16378, 3: 697}` | `{2: 1968, 3: 2756, 4: 68}` |
| **Total `<= 2`** | **20,459 / 25,932** (**78.89%**) | 5,473 | `{2: 19639, 3: 820}` | `{2: 2190, 3: 3206, 4: 77}` |

### Why 10 `min_len = 2` cost=0 models (e.g. `01///`) survive L <= 10 DFS/PNS
The 10 surviving `min_len = 2` cost=0 models all have a boundary 2-cell target (`H:01` or `D+:01`, e.g. `01,6789ab/0123,89ab/0246,1357,468a,579b/0369,147a,258b`) paired with `>=4`-cell or sparse `3`-cell targets in the other directions. Choosing `01` on the left simultaneously relaxes the right edge from 4-cell `89ab` to 6-cell `6789ab`, while on the left playing `0` forces White to `1` — killing `V:1357`, `D-:147a`, and the adjacent `D+:0123` simultaneously. Thus these 10 `min_len = 2` and 32 `min_len = 3` cost=0 models (plus their cost=1/2 relaxations) remain open under our current search budgets (`BUDGET_EXCEEDED`, NOT claimed WHITE).

---

## 4. Exact Surviving `>= 4`-Cell Core (`1 + 8 + 68 = 77` Models Mod Symmetry)

All 77 `>=4`-cell models across `cost <= 2` (`1` at cost=0: `W12_TRUE`, `8` at cost=1, `68` at cost=2; full catalog in `/tmp/w12_pareto/ge4_core_results.json`) share the exact D- family `{0369, 147a, 258b}`.

### Key Weakest 46/48 (`cost = 2`) `>= 4`-Cell Pareto Extremes
- **V drops a 4-cell target to 3 targets (`18` targets/row, `Phi_row = 0.6875`)**:
  - `G10`: `H=W12_TRUE, D+=W12_TRUE, V={0246,1357,468a}, D-={0369,147a,258b}`
  - `G11`: `H=W12_TRUE, D+=W12_TRUE, V={0246,1357,579b}, D-={0369,147a,258b}`
- **V widens two 4-cell targets to 5-cell (`19` targets/row, `9` 4-cell, `Phi_row = 0.6875`)**:
  - `G09`: `V={0246,1357,2468a,3579b}`
- **H (or D+) widens BOTH 4-cell targets to 5-cell — ALL targets in that direction `>= 5` cells! (`Phi_row = 0.6875`)**:
  - `G76` (`cost=(2,0,0,0)`): `H={01234,1234567,2345678,3456789,456789a,789ab}`
  - `G36` (`cost=(0,2,0,0)`): `D+={01234,1234567,2345678,3456789,456789a,789ab}`
- **Both H and D+ widen `89ab` to 5-cell `789ab` (`Phi_row = 0.6875`)**:
  - `G49` (`cost=(1,1,0,0)`): `H={...,789ab}, D+={...,789ab}`
- **H or D+ drops two 7-cell targets (`17` targets/row, fewest total targets, `Phi_row = 0.7344`)**:
  - `G30, G32, G33, G35, G56..G65, G70, G72, G73, G75`

### Rigorous Defense / Obstruction Results on the `>= 4`-Cell Core
1. **Infinite-Strip Static Pairing Impossibility (Theorem — Proven for ALL 51,825 models at `cost <= 2`)**:
   - Because any pair `{u, v}` in $\mathbb{Z}^2$ lies along a single direction, pairs covering distinct directions are disjoint.
   - Across ALL 51,825 models with `cost <= 2` (and in particular all 77 `>=4`-cell models), the minimum number of pairs per 12-cell `(2, 1)`-row is `>= 9` pairs = **`>= 18` cells per 12-cell row** (`2 H + 2 D+ + 2 V + 3 D-` for `W12_TRUE` and every `>=4`-cell relaxation). Hence **no model with `cost <= 2` admits a static periodic pairing on `S_0`**.
2. **Exact Finite Open-Window Static Disjoint Pairing Phase Transition (`shift = True`)**:
   - **`open L = 2`**: **77 / 77** `>=4`-cell models admit an **explicit, independently verified disjoint pairing** (stored in `ge4_core_results.json` and audited by `audit_w12_pareto.py`).
   - **`open L = 3`**: **77 / 77** `>=4`-cell models (including `W12_TRUE`!) admit an **explicit, independently verified disjoint pairing**! (6 extremes `G10, G11, G27, G49, G67, G76` were also independently confirmed exact `WHITE` by `slanted_zone k=0` DFS.)
   - **`open L = 4` & `L = 5`**: **0 / 77** `>=4`-cell models admit a static disjoint pairing (**exact Z3 UNSAT** for all 77/77 models!).
3. **Finite-Window Maker-Breaker Tests (`open L = 4..14` and `cyclic L = 3..6`)**:
   - Across 275 deep tests on the 25 weakest/canonical extremes (`open L = 4, 6, 8, 10, 12, 14` with `slanted_zone k=5, 250k nodes`; `cyclic L = 3` with `slanted_pns k=0, 100k`; `cyclic L = 4, 5, 6` with `slanted_zone k=5, 600k nodes`) plus 385 sweep tests across all 77 models (`open L = 6, 8, 10` and `cyclic L = 3, 4` with `k=4, 50k`):
     - **0 BLACK** attacks were found on any `>=4`-cell model within these budgets (6 exact `WHITE` on `open L = 3`, 3 `UNKNOWN` at bounded `k`, remaining `BUDGET_EXCEEDED`).
     - **Important**: We strictly do NOT claim `WHITE` on any `BUDGET_EXCEEDED` / `UNKNOWN` instance (in particular, `cyc3-solver` reported a verified `BLACK` on `W12_TRUE cyclic L=4` using a specialized search; whether any `>=4`-cell model is broken on an **open** window or dynamically defensible on the infinite strip remains open beyond our finite `open L = 3` certified pairings).

---

## 5. Artifacts & Independent Verification Command

All files in `/tmp/w12_pareto/`:
- `pareto_report.md` — this report.
- `pareto_classification.json` — exact per-direction, per-cost, global cross-cost Pareto counts, and exact refuted/unrefuted breakdowns.
- `witness_dags.json` — 176 minimal sub-model open-window (`shift=True`, `L=4..9`) attack DAGs covering 20,459 / 25,932 canonical `cost <= 2` models.
- `ge4_core_results.json` — full catalog of all 77 `>=4`-cell models, static pairing lower bounds, explicit verified `open L=2` & `open L=3` disjoint pairings (154 total), exact Z3 `L=4/5` static-pairing UNSAT results, and `open L=3..14` / `cyclic L=3..6` solver results.
- `audit_w12_pareto.py` — standalone zero-trust pure-Python auditor (zero solver trust).
- `slanted_zone.cpp` / `slanted_zone`, `slanted_pns.cpp` / `slanted_pns`, `explore_pareto.py`, `harvest_all_witnesses.py`, `analyze_ge4_core.py`.

Re-run standalone zero-trust verification:
```bash
/home/xzq/projects/connectplay/.venv/bin/python /tmp/w12_pareto/audit_w12_pareto.py
```
