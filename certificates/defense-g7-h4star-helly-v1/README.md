# G7 Seam-Free `4 × ∞` ($\mathcal{H}_4^*$) Certificates: 2-Helly Pair Duality, Straddle Balance & Dual-Center Frontier (`v1`)

Run `python3 -B certificates/defense-g7-h4star-helly-v1/verify_all.py` from the repository root (pure Python standard library; zero third-party dependencies).

## Included Artifacts & Zero-Trust Verifications

1. **`verify_all.py` — Pure-Stdlib Five-Check Zero-Trust Verifier**:
   - **Check 1**: Exhaustively verifies the exact zero-leak pigeonhole reduction from $\mathbb{Z}^2$ 7-in-a-row to $\mathcal{H}_4^*$ on vertical strips $S_k = \{4k, 4k+1, 4k+2, 4k+3\} \times \mathbb{Z}$, confirming the `4 : 4 : 4 : 1` line-multiplicity weights (`16` translation classes per row).
   - **Check 2**: Verifies the **Exact Boolean Pair-Resolution Duality**, **2-Helly Quantifier Elimination** (`¬bridged(e_1, e_2; P)`), and **ES Pair-Cancellation Formula** ($\Delta V^* = |d_{\text{ES}}(u) - d_{\text{ES}}(v)| - w_{\text{shared}}(u, v)$) against brute-force $2^m$ orientation truth tables.
   - **Check 3**: Verifies the **Exact Boundary-Straddling Stone-Balance Law** $\Delta_{\text{bal}}(W_k) = |B \cap W_k| - |W \cap W_k| + |\mathcal{P}_{\text{straddle}}(W_k)| = \max_z (|B_z \cap W_k| - |W_z \cap W_k|)$ and strict non-increase $\Delta(\Delta_{\text{bal}}) \in \{0, -2\}$ across internal, external, and boundary-straddling pair retirements.
   - **Check 4**: Verifies the constructive **Move-1 Empty-Board `UNSAT` Collapse** of degenerate `edge_eff_rem` invariants (`q_all(eff_rem == 3) <= 1`), the **`V7` Span-3 Pigeonhole Lemma**, and independently replays the 40-node exact **`R = 0` Same-Row Black-Win Proof Tree** (`falsifications/black_win_h4star_radius_0.json`).
   - **Check 5**: Zero-trust verifies the full `WHITE_WINS` policy DAG `cert_uncut_h4star_4x9.json.gz` (`32,556` visited states) via `tools/g7_frontier/verify_batch_policy.py` and audits the $D_2$-orbit zero-trust manifests `cert_uncut_h4star_4x10_summary.json` ($N = 40$) and `cert_uncut_h4star_4x11_summary.json` ($N = 44, \Delta y = 10$).
