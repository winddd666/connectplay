# Zero-Trust Verification Suite: `defense-g7-h4star-helly-v2`

Pure-stdlib zero-trust verification package resolving all four defects identified in `docs/AUDIT_PR45_HELLY_FREE_MOVE_LIMITATIONS_20261218.md` (`6627658`) and verifying the theorems discovered via the two-pronged zero-randomness verification (`one_sided_dfpn_redteam.cpp` + `adversarial_box_2qbf.py`).

## Verified Claims (`python3 -B certificates/defense-g7-h4star-helly-v2/verify_all.py`)

1. **Check 1 — Free-Cell Hypergraph Conservation Identity & Motif Monotonicity**:
   Verifies across `2,400` internal and boundary-straddling pair retirements that $F'(e) \equiv F(e)$ for every surviving hyperedge $e$, preserving cross-window `(2, 2)` 2-Helly bridging, `V7-Barrel-2`, `V7-Ladder-2`, and `4-Edge Triangle FreeVCF_3` monotonically ($\Delta \le 0$).
2. **Check 2 — Resolution of PR #45 Audit Defects 1 & 2**:
   Verifies exact rejection of the 10-row cross-window `D4+(9..12) + V7(3, 12..18)` fork (Defect 1) and clean local $\Phi_{v4}$ closure of the `g = 6` Move 11 `2-3` domino false-death state (Defect 2) with zero forcing VCF.
3. **Check 3 — Logical Independence & Exact VCF Proofs of Three Higher-Order Motifs**:
   Proves logical independence and pure-stone VCF lethality for `V7-Barrel-2`, `V7-Ladder-2` (multi-rung quiet ladder compression discovered by one-sided `df-pn`), and `4-Edge Triangle FreeVCF_3`.
4. **Check 4 — `4 x 7` Window Free-Cell Parity & Horizon Radius Theorem**:
   Exhaustively proves $n_F \equiv \Delta_{\text{bal}}(W_k) \pmod{2}$ across all `19,160` window partitions (forcing even $C_{\text{bal}} = 4$ and edit horizon $R_{\text{edit}} \ge 6$), and verifies the exact 2-QBF Iter-14 counterexample that falsifies $R_{\text{edit}} = 4$ and closes at $R_{\text{edit}} = 6$.
5. **Check 5 — 2-Pair Saddle-Point Barrier & Simultaneous Conflict Resolution**:
   Demonstrates the non-monotonic `fork22: 0 -> 1 -> 0` barrier that defeats 1-by-1 greedy pair hill-climbing and verifies simultaneous 2-pair conflict-driven closure.
