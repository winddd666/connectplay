# G7 Seam-Free `4 × ∞` ($\mathcal{H}_4^*$) v2 Zero-Trust Verification Suite

Pure-Python-stdlib zero-trust verification suite (`verify_all.py`, zero Z3 / third-party dependency, runs in `< 1s`) for the Free-Cell Hypergraph conservation, horizon parity, Dual-Window Pinch, Zombie-Pair Elimination, and sharp `8 / 9`-row Double-Fork Horizon theorems on $\mathcal{H}_4^*$:

- **Check 1**: Exact Free-Cell Hypergraph Conservation Identity ($F'(e) \equiv F(e)$ and motif monotonicity across `2,400 / 2,400` internal and straddling pair retirements).
- **Check 2**: Complete resolution of `docs/AUDIT_PR45_HELLY_FREE_MOVE_LIMITATIONS_20261218.md` (`6627658`) Defect 1 (`10`-row cross-window `(2, 2)` fork) and Defect 2 (`g=6` Move-11 false death).
- **Check 3**: Logical independence and exact pure-stone VCF proofs of the three higher-order Free-Cell Hypergraph motifs (`V7-Barrel-2`, `V7-Ladder-2`, and `4-Edge Triangle FreeVCF_3`).
- **Check 4**: Exhaustive verification of the `4 × 7` Window Free-Cell Parity Theorem ($n_F \equiv \Delta_{\mathrm{bal}}(W_k) \pmod 2$ across all `19,160` integer partitions of $28$) and the 2-QBF Iter-14 $R_{\mathrm{edit}} = 4 \to 6$ horizon witness.
- **Check 5**: Exact 1-pair greedy hill-climbing saddle-point barrier (`fork22: 0 -> 1 -> 0`) and simultaneous 2-pair conflict resolution.
- **Check 6**: Constructive proof of the **Dual-Window Pinch False-Death Theorem** ($\Delta_{\mathrm{bal}}(W_k) \le 4$ suffers an unavoidable global false-death on safe dead boards when $W_{[c_y-6..c_y]}$ and $W_{[c_y..c_y+6]}$ saturate simultaneously with $\mathcal{P}_0 = \emptyset$).
- **Check 7**: **Zombie-Pair Elimination Theorem** (`1,500` randomized hypergraph states) and the **Non-Adjacent Overlapping `V7` Gap-Skipping VCF Witness** ($V_{[3..9]}$ and $V_{[6..12]}$ at `er = 3` separated by $V_{[4..10]}$ at `er = 4`).
- **Check 8**: Exhaustive verification of the **13-Row Column Pigeonhole Lemma** (`4,096` column masks) and the **Sharp `8 / 9`-Row Double-Fork VCT Horizon Phase Transition** ($6 + 2 = 8$ for interior columns $b_x \in \{1, 2\}$, $6 + 3 = 9$ for boundary columns $b_x \in \{0, 3\}$).

## Run

```bash
python3 -B certificates/defense-g7-h4star-helly-v2/verify_all.py
python3 -m unittest discover -s tests -p "test_h4star_helly_v2.py" -v
```
