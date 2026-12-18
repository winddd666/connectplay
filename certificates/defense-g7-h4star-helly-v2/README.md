# G7 Seam-Free `4 × ∞` ($\mathcal{H}_4^*$) v2 Zero-Trust Verification Suite

Pure-Python-stdlib zero-trust verification suite (`verify_all.py`, zero Z3 / third-party dependency, runs in `< 2.5s`) for the 11 structural theorems on Free-Cell Hypergraph conservation, horizon parity, Dual-Window Pinch, Zombie-Pair Elimination, sharp `7 / 8 / 9`-row Double-Fork Horizon, `V7-Split-1` Dichotomy, Scalar `4 × 7` Window Live-Edge Potential Crossover & Impossibility, Free-Cell VCF Dominance & Pair-Interleaving Compression, and Banked-Reserve Window Potential Odd-Pentagon Pinch Resolution on $\mathcal{H}_4^*$:

- **Check 1**: Exact Free-Cell Hypergraph Conservation Identity ($F'(e) \equiv F(e)$ and motif monotonicity across `2,400 / 2,400` internal and straddling pair retirements).
- **Check 2**: Complete resolution of `docs/AUDIT_PR45_HELLY_FREE_MOVE_LIMITATIONS_20261218.md` (`6627658`) Defect 1 (`10`-row cross-window `(2, 2)` fork) and Defect 2 (`g=6` Move-11 false death).
- **Check 3**: Logical independence and exact pure-stone VCF proofs of the three higher-order Free-Cell Hypergraph motifs (`V7-Barrel-2`, `V7-Ladder-2`, and `4-Edge Triangle FreeVCF_3`).
- **Check 4**: Exhaustive verification of the `4 × 7` Window Free-Cell Parity Theorem ($n_F \equiv \Delta_{\mathrm{bal}}(W_k) \pmod 2$ across all `19,160` integer partitions of $28$) and the 2-QBF Iter-14 $R_{\mathrm{edit}} = 4 \to 6$ horizon witness.
- **Check 5**: Exact 1-pair greedy hill-climbing saddle-point barrier (`fork22: 0 -> 1 -> 0`) and simultaneous 2-pair conflict resolution.
- **Check 6**: Constructive proof of the **Dual-Window Pinch False-Death Theorem** ($\Delta_{\mathrm{bal}}(W_k) \le 4$ suffers an unavoidable global false-death on safe dead boards when $W_{[c_y-6..c_y]}$ and $W_{[c_y..c_y+6]}$ saturate simultaneously with $\mathcal{P}_0 = \emptyset$).
- **Check 7**: **Zombie-Pair Elimination Theorem** (`1,000` randomized hypergraph states) and the **Non-Adjacent Overlapping `V7` Gap-Skipping VCF Witness** ($V_{[3..9]}$ and $V_{[6..12]}$ at `er = 3` separated by $V_{[4..10]}$ at `er = 4`).
- **Check 8**: Exhaustive verification of the **13-Row Column Pigeonhole Lemma** (`4,096` column masks) and the **Sharp `7 / 8 / 9`-Row Double-Fork VCT Horizon Phase Transition** ($6 + 2 = 8$ for interior columns $b_x \in \{1, 2\}$, $6 + 3 = 9$ for boundary columns $b_x \in \{0, 3\}$).
- **Check 9**: Exhaustive verification of the **Exact `V7-Split-1` Dichotomy** across all `7,936` column free-cell masks (`945 / 945` shared-cell disjoint splits when $|F(V_a) \cap F(V_b)| = 1$ vs. `0 / 909` when $|F(V_a) \cap F(V_b)| \neq 1$, including `349 / 349` pure `(3, 3) -> (2, 2)` quiet splits) and **Non-Degenerate `V7-Barrel` Characterization** (collapse to $\le 2$ hyperedges whenever $(V_i \triangle V_j) \cap F = \emptyset$).
- **Check 10**: Constructive & exhaustive pure-stdlib proof of the **Scalar `4 × 7` Window Live-Edge Potential Crossover & Impossibility Theorem** (5-edge cross-window `Tri4E`-precursor depth-4 VCF at $\max_k \Psi_{3,1}(W_k) = \max_k \Psi_{2,1}(W_k) = 3$ vs. full-board $R_{\mathrm{edit}} = \infty$ multi-pair Hales–Jewett false-death of the Iter-4 Odd-Pentagon Pinch witness at $\Psi_{3,1}(W_k) \le 4$ with `real_VCF = False`).
- **Check 11**: Zero-trust verification of the **Free-Cell VCF Dominance & Pair-Interleaving Compression Theorem** across `150` randomized paired hypergraph states ($\min_e |F(e)| \ge 2$): proves `0 / 150` leaks between depth-3 Bridge-Aware Free-Cell VCF and arbitrary unbounded pair-interleaved forcing trees ($\neg\mathrm{HasFreeVCF}_d \implies \neg\mathrm{InterleavedForcingWin}_d$), and `0 / 150` leaks against equal-depth pure raw-stone VCF ($\neg\mathrm{HasFreeVCF}_d \implies \neg\mathrm{RawVCF}_d$).
- **Check 12**: Constructive verification of the **Banked-Reserve Window Potential Law** ($\Psi_{3,1}(W_k) \le 3 + \min(2, |\mathcal{P}_{\mathrm{res}}(W_k)|)$): proves Garden-of-Eden exclusion of Check 10's zero-reserve saturated pre-states ($W_0, W_1, W_2, W_8$ at $\Psi = 4 > 3 + 0$) and verifies the explicit minimal **4-pair Hales–Jewett reserve packing** solving the pinched Odd-Pentagon witness via $w = \begin{pmatrix} 0 \\ 10 \end{pmatrix}$ ($\Psi(W_2) = 5 \le 3 + 2$, $\Psi(W_8) = 0$).

## Run

```bash
python3 -B certificates/defense-g7-h4star-helly-v2/verify_all.py
python3 -m unittest discover -s tests -p "test_h4star_helly_v2.py" -v
```
