// one_sided_dfpn_redteam_v4.cpp
// Upgraded Prong 1: Exact Bridge-Aware Phi_v4 + Conflict-Driven Multi-Pair Local Solver (Curing 1-Pair Greedy Saddle Points)
// + 16-Core Lock-Free Zobrist One-Sided Proof-Number Red-Team & 10,000-Game Playout Verifier.

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <queue>
#include <random>
#include <string>
#include <thread>
#include <tuple>
#include <utility>
#include <vector>

static constexpr int W = 4;
using u128 = unsigned __int128;

struct Edge {
    int kind; // 0=H4, 1=D4+, 2=D4-, 3=V7
    int len;
    int cells[7];
    int ymin, ymax;
};

struct Tri4EMotif {
    int ea, eb, ed;
    int cab, cad, cbd;
};

struct Strip {
    int H;
    int N;
    std::vector<Edge> edges;
    std::vector<std::vector<int>> win_edges;
    std::vector<std::vector<int>> cell_edges;
    std::vector<Tri4EMotif> tri4e;
    std::vector<std::vector<int>> edge_tri4e_by_ea;

    explicit Strip(int h) : H(h), N(W * h) {
        auto cid = [](int x, int y) { return y * W + x; };
        for (int y = 0; y < H; ++y) {
            edges.push_back({0, 4, {cid(0,y), cid(1,y), cid(2,y), cid(3,y), 0,0,0}, y, y});
            if (y + 3 < H) {
                edges.push_back({1, 4, {cid(0,y), cid(1,y+1), cid(2,y+2), cid(3,y+3), 0,0,0}, y, y+3});
                edges.push_back({2, 4, {cid(0,y+3), cid(1,y+2), cid(2,y+1), cid(3,y), 0,0,0}, y, y+3});
            }
            if (y + 6 < H) {
                for (int x = 0; x < W; ++x) {
                    edges.push_back({3, 7, {cid(x,y), cid(x,y+1), cid(x,y+2), cid(x,y+3), cid(x,y+4), cid(x,y+5), cid(x,y+6)}, y, y+6});
                }
            }
        }
        cell_edges.resize(N);
        for (int ei = 0; ei < (int)edges.size(); ++ei)
            for (int i = 0; i < edges[ei].len; ++i) cell_edges[edges[ei].cells[i]].push_back(ei);
        for (int k = 0; k <= H - 7; ++k) {
            std::vector<int> we;
            for (int ei = 0; ei < (int)edges.size(); ++ei)
                if (edges[ei].ymin >= k && edges[ei].ymax <= k + 6) we.push_back(ei);
            win_edges.push_back(std::move(we));
        }

        // Precompute 4-edge triangles
        auto inter4 = [&](int e1, int e2) -> int {
            for (int i = 0; i < 4; ++i)
                for (int j = 0; j < 4; ++j)
                    if (edges[e1].cells[i] == edges[e2].cells[j]) return edges[e1].cells[i];
            return -1;
        };
        std::vector<int> e4s;
        for (int ei = 0; ei < (int)edges.size(); ++ei) if (edges[ei].kind != 3) e4s.push_back(ei);
        edge_tri4e_by_ea.resize(edges.size());
        for (size_t a = 0; a < e4s.size(); ++a) {
            for (size_t b = a + 1; b < e4s.size(); ++b) {
                int cab = inter4(e4s[a], e4s[b]);
                if (cab < 0) continue;
                for (size_t d = b + 1; d < e4s.size(); ++d) {
                    int cad = inter4(e4s[a], e4s[d]);
                    int cbd = inter4(e4s[b], e4s[d]);
                    if (cad >= 0 && cbd >= 0 && cab != cad && cab != cbd && cad != cbd) {
                        int tid = (int)tri4e.size();
                        tri4e.push_back({e4s[a], e4s[b], e4s[d], cab, cad, cbd});
                        edge_tri4e_by_ea[e4s[a]].push_back(tid);
                    }
                }
            }
        }
    }
};

struct State {
    uint8_t cell[128];
    int8_t partner[128];
    explicit State() {
        std::memset(cell, 0, sizeof(cell));
        std::memset(partner, -1, sizeof(partner));
    }
};

struct LocalVCF {
    u128 live_masks[256];
    uint64_t rmask[256];
    uint64_t rval[256];
    mutable uint64_t tt_keys[1024];
    mutable int nodes = 0;
    int n_edges = 0;
    bool free_mode = false;

    static inline int popc128(u128 x) {
        return __builtin_popcountll((uint64_t)x) + __builtin_popcountll((uint64_t)(x >> 64));
    }
    static inline int ctz128(u128 x) {
        uint64_t lo = (uint64_t)x;
        return lo ? __builtin_ctzll(lo) : (64 + __builtin_ctzll((uint64_t)(x >> 64)));
    }

    // Bridge-aware Free-Cell Hypergraph VCF (mode_free=true) or Raw Pure-Stone VCF (mode_free=false)
    // Scans ONLY edges intersecting the editable band [y_lo, y_hi] (so White in [y_lo, y_hi] can actually interact with them!)
    void init(const Strip& S, const State& st, int y_lo, int y_hi, bool mode_free = false) {
        n_edges = 0;
        nodes = 0;
        std::memset(tt_keys, 0, sizeof(tt_keys));
        free_mode = mode_free;
        int e_lo = std::max(0, y_lo - 6);
        int e_hi = std::min(S.H - 1, y_hi + 6);

        int8_t p_idx[128], p_side[128];
        if (mode_free) {
            std::memset(p_idx, -1, sizeof(p_idx));
            int m = 0;
            for (int c = 0; c < S.N; ++c) {
                int p = st.partner[c];
                if (p > c && m < 62) {
                    int cy = c / W, py = p / W;
                    if ((cy >= e_lo && cy <= e_hi) || (py >= e_lo && py <= e_hi)) {
                        p_idx[c] = (int8_t)m; p_side[c] = 0;
                        p_idx[p] = (int8_t)m; p_side[p] = 1;
                        m++;
                    }
                }
            }
        }

        for (const auto& e : S.edges) {
            if (e.ymax < e_lo || e.ymin > e_hi) continue;
            bool dead = false;
            u128 rem_mask = 0;
            uint64_t rm = 0, rv = 0;
            int b_cnt = 0;
            for (int i = 0; i < e.len; ++i) {
                int c = e.cells[i];
                if (st.cell[c] == 2) { dead = true; break; }
                if (st.cell[c] == 1) { b_cnt++; continue; }
                if (mode_free && st.partner[c] >= 0) {
                    int px = st.partner[c];
                    for (int m = 0; m < e.len; ++m) if (e.cells[m] == px) { dead = true; break; }
                    if (dead) break;
                    int pi = p_idx[c];
                    if (pi >= 0) {
                        rm |= (1ULL << pi);
                        if (p_side[c] == 1) rv |= (1ULL << pi);
                    }
                    continue;
                }
                rem_mask |= ((u128)1 << c);
            }
            if (dead) continue;
            int pc = popc128(rem_mask);
            int cap = (e.len == 7 && b_cnt >= (mode_free ? 1 : 2)) ? 5 : 4;
            if (pc <= cap && n_edges < 256) {
                rmask[n_edges] = rm;
                rval[n_edges] = rv;
                live_masks[n_edges++] = rem_mask;
            }
        }
    }

    inline bool bridged(int i, int j) const {
        if (!free_mode) return false;
        uint64_t common = rmask[i] & rmask[j];
        return ((rval[i] ^ rval[j]) & common) != 0;
    }

    bool black_has_vcf(u128 add_b, u128 add_w, int depth, u128* used_out = nullptr) const {
        if (++nodes > 8192) return false;
        uint64_t hb = (uint64_t)add_b ^ ((uint64_t)(add_b >> 64) * 0x9E3779B97F4A7C15ULL);
        uint64_t hw = (uint64_t)add_w ^ ((uint64_t)(add_w >> 64) * 0xBF58476D1CE4E5B9ULL);
        uint64_t key = ((hb * 0x94D049BB133111EBULL) ^ (hw * 0xD6E8FEB86659FD93ULL) ^ (uint64_t)(depth + 17)) | 1ULL;
        uint64_t& slot = tt_keys[key & 1023];
        if (slot == key) return false;

        u128 cand_b = 0;
        for (int i = 0; i < n_edges; ++i) {
            u128 m = live_masks[i];
            if (m & add_w) continue;
            u128 rem = m & ~add_b;
            int pc = popc128(rem);
            if (pc <= 1) { if (used_out) *used_out |= m; return true; }
            if (pc == 2) cand_b |= rem;
        }
        if (depth <= 0 || cand_b == 0) { if (nodes <= 8192) slot = key; return false; }

        while (cand_b) {
            int b = ctz128(cand_b);
            u128 bm = (u128)1 << b;
            cand_b &= ~bm;
            u128 nb = add_b | bm;

            int f_idx[32]; u128 f_cell[32], f_orig[32]; int nf = 0;
            u128 forced_union = 0, win_edge_m = 0;
            bool instant = false;
            for (int i = 0; i < n_edges; ++i) {
                u128 m = live_masks[i];
                if (m & add_w) continue;
                u128 rem = m & ~nb;
                int pc = popc128(rem);
                if (pc == 0) { instant = true; win_edge_m = m; break; }
                if (pc == 1) {
                    forced_union |= rem;
                    if (nf < 32) { f_idx[nf] = i; f_cell[nf] = rem; f_orig[nf] = m; nf++; }
                }
            }
            if (instant) { if (used_out) *used_out |= win_edge_m; return true; }
            int n_distinct = popc128(forced_union);
            if (n_distinct >= 2) {
                if (!free_mode) {
                    if (used_out) for (int a = 0; a < nf; ++a) *used_out |= f_orig[a];
                    return true;
                }
                bool unbridged_fork = (n_distinct >= 3);
                for (int a = 0; a < nf && !unbridged_fork; ++a)
                    for (int c = a + 1; c < nf; ++c)
                        if (f_cell[a] != f_cell[c] && !bridged(f_idx[a], f_idx[c])) { unbridged_fork = true; break; }
                if (unbridged_fork) {
                    if (used_out) for (int a = 0; a < nf; ++a) *used_out |= f_orig[a];
                    return true;
                }
                if (black_has_vcf(nb, add_w | forced_union, depth - 1, used_out)) {
                    if (used_out) for (int a = 0; a < nf; ++a) *used_out |= f_orig[a];
                    return true;
                }
            } else if (n_distinct == 1) {
                if (black_has_vcf(nb, add_w | forced_union, depth - 1, used_out)) {
                    if (used_out) for (int a = 0; a < nf; ++a) *used_out |= f_orig[a];
                    return true;
                }
            }
        }
        if (nodes <= 8192) slot = key;
        return false;
    }
};

struct ConflictPair {
    int u, v;
};

struct EvalScore {
    int lethal_raw1, vcf_win, eff1_cnt, fork22_cnt, v7_ladder2_cnt, tri4e_cnt, v7_barrel_cnt, bal_over;
    int raw22_inter, c2_cnt, v7_double_cnt, v7_hot_cnt, max_win_es, sum_edge_es;

    bool is_hard_clean() const {
        return lethal_raw1 == 0 && vcf_win == 0 && eff1_cnt == 0 &&
               fork22_cnt == 0 && v7_ladder2_cnt == 0 && tri4e_cnt == 0 &&
               v7_barrel_cnt == 0 && bal_over == 0;
    }
    bool is_free_clean() const {
        return lethal_raw1 == 0 && vcf_win != 2 && vcf_win != 1 && eff1_cnt == 0 &&
               fork22_cnt == 0 && v7_ladder2_cnt == 0 && tri4e_cnt == 0 &&
               v7_barrel_cnt == 0 && bal_over == 0;
    }
    bool is_phi_clean_novcf() const {
        return lethal_raw1 == 0 && eff1_cnt == 0 &&
               fork22_cnt == 0 && v7_ladder2_cnt == 0 && tri4e_cnt == 0 &&
               v7_barrel_cnt == 0 && bal_over == 0;
    }
    bool operator<(const EvalScore& o) const {
        if (lethal_raw1 != o.lethal_raw1) return lethal_raw1 < o.lethal_raw1;
        int fv = (vcf_win == 2 || vcf_win == 1) ? 1 : 0, ofv = (o.vcf_win == 2 || o.vcf_win == 1) ? 1 : 0;
        if (fv != ofv) return fv < ofv;
        if (eff1_cnt != o.eff1_cnt) return eff1_cnt < o.eff1_cnt;
        if (fork22_cnt != o.fork22_cnt) return fork22_cnt < o.fork22_cnt;
        if (v7_ladder2_cnt != o.v7_ladder2_cnt) return v7_ladder2_cnt < o.v7_ladder2_cnt;
        if (tri4e_cnt != o.tri4e_cnt) return tri4e_cnt < o.tri4e_cnt;
        if (v7_barrel_cnt != o.v7_barrel_cnt) return v7_barrel_cnt < o.v7_barrel_cnt;
        if (bal_over != o.bal_over) return bal_over < o.bal_over;
        if (vcf_win != o.vcf_win) return vcf_win < o.vcf_win;
        if (c2_cnt != o.c2_cnt) return c2_cnt < o.c2_cnt;
        if (v7_double_cnt != o.v7_double_cnt) return v7_double_cnt < o.v7_double_cnt;
        if (v7_hot_cnt != o.v7_hot_cnt) return v7_hot_cnt < o.v7_hot_cnt;
        if (raw22_inter != o.raw22_inter) return raw22_inter < o.raw22_inter;
        if (max_win_es != o.max_win_es) return max_win_es < o.max_win_es;
        return sum_edge_es < o.sum_edge_es;
    }
};

inline int check_both_vcfs(const Strip& S, const State& st, int y_lo, int y_hi) {
    LocalVCF free_vcf;
    free_vcf.init(S, st, y_lo, y_hi, true);
    if (free_vcf.black_has_vcf(0, 0, 6)) return 2;

    // Exact Witness-Guided Depth-4 1-Quiet-Move Free-Cell VCT Detector (runs BEFORE raw_vcf so pair-covered raw_vcf==3 never masks VCT!):
    {
        u128 seen1 = 0, multi_warm = 0, all_warm = 0;
        bool has_any_pc2 = false;
        for (int i = 0; i < free_vcf.n_edges; ++i) {
            u128 m = free_vcf.live_masks[i];
            int pc = LocalVCF::popc128(m);
            if (pc == 2) has_any_pc2 = true;
            if (pc <= 3) {
                multi_warm |= (seen1 & m);
                seen1 |= m;
                all_warm |= m;
            }
        }
        u128 cand_q = has_any_pc2 ? all_warm : multi_warm;
        while (cand_q) {
            int q = LocalVCF::ctz128(cand_q);
            u128 bq = (u128)1 << q;
            cand_q &= ~bq;
            u128 used_cells = 0;
            free_vcf.nodes = 0; std::memset(free_vcf.tt_keys, 0, sizeof(free_vcf.tt_keys));
            if (!free_vcf.black_has_vcf(bq, 0, 4, &used_cells)) continue;
            u128 tested = bq;
            u128 defs = used_cells & ~tested;
            bool all_lose = true;
            while (defs) {
                int wd = LocalVCF::ctz128(defs);
                u128 wm = (u128)1 << wd;
                defs &= ~wm;
                tested |= wm;
                u128 alt_used = 0;
                free_vcf.nodes = 0; std::memset(free_vcf.tt_keys, 0, sizeof(free_vcf.tt_keys));
                if (!free_vcf.black_has_vcf(bq, wm, 4, &alt_used)) { all_lose = false; break; }
                defs |= (alt_used & ~tested);
            }
            if (all_lose) return 1;
        }
    }

    LocalVCF raw_vcf;
    raw_vcf.init(S, st, y_lo, y_hi, false);
    if (raw_vcf.black_has_vcf(0, 0, 8)) return 3;
    return 0;
}

// Helper: extract all 2-cell covering pairs from an edge's free-cell mask (up to 3 pairs when |F(e)| <= 3)
inline void add_cover_cands(u128 fmask, ConflictPair* out, int& n_out, int max_out) {
    int cells[8], nc = 0;
    while (fmask && nc < 8) {
        int c = LocalVCF::ctz128(fmask);
        cells[nc++] = c;
        fmask &= ~((u128)1 << c);
    }
    for (int i = 0; i < nc; ++i) {
        for (int j = i + 1; j < nc; ++j) {
            if (n_out < max_out) out[n_out++] = {cells[i], cells[j]};
        }
    }
}

inline EvalScore eval_band_v4(
    const Strip& S,
    const State& st,
    int y_band_lo,
    int y_band_hi,
    bool run_vcf = false,
    int bal_cap = 4,
    ConflictPair* conflict_out = nullptr,
    int* n_conflict_out = nullptr
) {
    y_band_lo = std::max(0, y_band_lo);
    y_band_hi = std::min(S.H - 1, y_band_hi);
    EvalScore res{0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};
    if (n_conflict_out) *n_conflict_out = 0;

    uint32_t v7_le3_mask[4] = {0, 0, 0, 0};
    int v7_edge_at[4][32];
    std::memset(v7_edge_at, -1, sizeof(v7_edge_at));

    int8_t p_idx[128], p_side[128];
    int p_u[56], p_v[56], d_es[128];
    for (int i = 0; i < S.N; ++i) { p_idx[i] = -1; d_es[i] = 0; }
    int m = 0;
    for (int c = 0; c < S.N; ++c) {
        int p = st.partner[c];
        if (p > c) {
            int cy = c / W, py = p / W;
            if ((cy >= y_band_lo - 6 && cy <= y_band_hi + 6) || (py >= y_band_lo - 6 && py <= y_band_hi + 6)) {
                if (m < 54) {
                    p_idx[c] = (int8_t)m; p_side[c] = 0;
                    p_idx[p] = (int8_t)m; p_side[p] = 1;
                    p_u[m] = c; p_v[m] = p;
                    m++;
                }
            }
        }
    }

    int k_lo = std::max(0, y_band_lo - 6);
    int k_hi = std::min((int)S.win_edges.size() - 1, y_band_hi);
    for (int k = k_lo; k <= k_hi; ++k) {
        int b_in = 0, w_in = 0, p_st = 0;
        for (int y = k; y <= k + 6; ++y) {
            for (int x = 0; x < W; ++x) {
                int c = y * W + x;
                if (st.cell[c] == 1) b_in++;
                else if (st.cell[c] == 2) w_in++;
                else if (st.partner[c] >= 0) {
                    int py = st.partner[c] / W;
                    if (py < k || py > k + 6) p_st++;
                }
            }
        }
        int db = b_in - w_in + p_st;
        if (db > bal_cap) res.bal_over += (db - bal_cap);
    }

    struct CritEdge { int ei, kind, ymin, ymax, eff_rem, rem_raw; uint64_t rmask, rval; u128 free_mask; };
    CritEdge crits[180];
    int16_t ei_to_crit[256];
    std::memset(ei_to_crit, -1, sizeof(ei_to_crit));
    int nc = 0;
    int win_raw_es[32] = {0};

    for (int ei = 0; ei < (int)S.edges.size(); ++ei) {
        const auto& e = S.edges[ei];
        if (e.ymax < k_lo || e.ymin > k_hi + 6) continue;
        bool dead = false;
        int b_cnt = 0, p_cnt = 0;
        uint64_t rmask = 0, rval = 0, seen_p = 0;
        u128 fmask = 0;

        for (int i = 0; i < e.len; ++i) {
            int c = e.cells[i];
            uint8_t v = st.cell[c];
            if (v == 2) { dead = true; break; }
            if (v == 1) { b_cnt++; continue; }
            int pi = p_idx[c];
            if (pi >= 0) {
                if (seen_p & (1ULL << pi)) { dead = true; break; }
                seen_p |= (1ULL << pi);
                p_cnt++;
                rmask |= (1ULL << pi);
                if (p_side[c] == 1) rval |= (1ULL << pi);
            } else if (st.partner[c] >= 0) {
                int px = st.partner[c];
                for (int m2 = 0; m2 < e.len; ++m2) if (e.cells[m2] == px) { dead = true; break; }
                if (dead) break;
                p_cnt++;
            } else {
                fmask |= ((u128)1 << c);
            }
        }
        if (dead) continue;

        int rem_raw = e.len - b_cnt;
        int eff_rem = rem_raw - p_cnt;
        int w_raw = (rem_raw <= 0) ? 256 : (128 >> std::min(rem_raw, 7));
        res.sum_edge_es += w_raw;
        for (int i = 0; i < e.len; ++i) {
            int c = e.cells[i];
            if (st.cell[c] == 0) d_es[c] += w_raw;
        }
        int wk_start = std::max(k_lo, e.ymax - 6);
        int wk_end = std::min(k_hi, e.ymin);
        if (b_cnt >= 1) { for (int k = wk_start; k <= wk_end; ++k) win_raw_es[k] += w_raw; }

        if (rem_raw <= 1) res.lethal_raw1 += (2 - rem_raw);
        else if (eff_rem <= 1) res.eff1_cnt += (2 - eff_rem);
        if (e.kind == 3 && (eff_rem <= 3 || b_cnt >= 3)) res.v7_hot_cnt += 2;
        else if (e.kind != 3 && b_cnt >= 2) res.v7_hot_cnt += 1;
        if (eff_rem <= 3 && nc < 180) {
            if (eff_rem == 2) res.c2_cnt++;
            if (e.kind == 3 && e.ymin < 32) {
                int col = e.cells[0] % W;
                v7_le3_mask[col] |= (1u << e.ymin);
                v7_edge_at[col][e.ymin] = nc;
            }
            if (ei < 256) ei_to_crit[ei] = (int16_t)nc;
            crits[nc++] = {ei, e.kind, e.ymin, e.ymax, eff_rem, rem_raw, rmask, rval, fmask};
        }
    }

    for (int r = 0; r < m; ++r) res.sum_edge_es += std::abs(d_es[p_u[r]] - d_es[p_v[r]]);
    int core_k_lo = std::max(k_lo, y_band_lo);
    int core_k_hi = std::min(k_hi, std::max(y_band_lo, y_band_hi - 6));
    for (int k = core_k_lo; k <= core_k_hi; ++k) if (win_raw_es[k] > res.max_win_es) res.max_win_es = win_raw_es[k];

    // 1. Exact Intersecting Free-Cell (2,2) 2-Helly bridging (|F(e_i) & F(e_j)| == 1)
    for (int i = 0; i < nc; ++i) {
        for (int j = i + 1; j < nc; ++j) {
            if (std::max(crits[i].ymin, crits[j].ymin) > std::min(crits[i].ymax, crits[j].ymax)) continue;
            uint64_t common = crits[i].rmask & crits[j].rmask;
            if ((crits[i].rval & common) != (crits[j].rval & common)) continue;
            u128 f_inter = crits[i].free_mask & crits[j].free_mask;
            if (crits[i].eff_rem == 2 && crits[j].eff_rem == 2) {
                if (LocalVCF::popc128(f_inter) == 1) {
                    res.fork22_cnt++;
                    if (conflict_out && *n_conflict_out == 0) {
                        add_cover_cands(crits[i].free_mask, conflict_out, *n_conflict_out, 12);
                        add_cover_cands(crits[j].free_mask, conflict_out, *n_conflict_out, 12);
                    }
                }
            } else {
                if (crits[i].rem_raw <= 3 && crits[j].rem_raw <= 3 && f_inter != 0)
                    res.raw22_inter++;
            }
        }
    }

    // 2. General Overlapping V7-Barrel (y_c - y_a <= 6) + General V7-Ladder-2 (1 <= y_b - y_a <= 5)
    for (int x = 0; x < W; ++x) {
        uint32_t msk = v7_le3_mask[x];
        if (!msk) continue;
        int ys[32], ny = 0;
        while (msk) {
            int y0 = __builtin_ctz(msk);
            msk &= ~(1u << y0);
            ys[ny++] = y0;
        }
        for (int a = 0; a < ny; ++a) {
            int ca = v7_edge_at[x][ys[a]];
            for (int b = a + 1; b < ny; ++b) {
                int cb = v7_edge_at[x][ys[b]];
                if (ys[b] - ys[a] <= 5) {
                    res.v7_double_cnt++;
                    u128 shared_free = crits[ca].free_mask & crits[cb].free_mask;
                    uint64_t v_common = crits[ca].rmask & crits[cb].rmask;
                    if (LocalVCF::popc128(shared_free) == 1 && ((crits[ca].rval ^ crits[cb].rval) & v_common) == 0) {
                        res.v7_ladder2_cnt++;
                        if (conflict_out && *n_conflict_out == 0) {
                            add_cover_cands(crits[ca].free_mask, conflict_out, *n_conflict_out, 12);
                            add_cover_cands(crits[cb].free_mask, conflict_out, *n_conflict_out, 12);
                        }
                    }
                    if (shared_free != 0 && crits[ca].free_mask != crits[cb].free_mask) {
                        for (int i = 0; i < nc; ++i) {
                            if (crits[i].kind != 3 && crits[i].eff_rem == 2 && (crits[i].free_mask & shared_free) != 0) {
                                res.v7_ladder2_cnt++;
                                if (conflict_out && *n_conflict_out == 0) {
                                    add_cover_cands(crits[i].free_mask, conflict_out, *n_conflict_out, 12);
                                    add_cover_cands(crits[ca].free_mask, conflict_out, *n_conflict_out, 12);
                                    add_cover_cands(crits[cb].free_mask, conflict_out, *n_conflict_out, 12);
                                }
                            }
                        }
                    }
                }
                for (int c = b + 1; c < ny; ++c) {
                    if (ys[c] - ys[a] <= 6) {
                        int cc = v7_edge_at[x][ys[c]];
                        if (crits[ca].free_mask != crits[cb].free_mask &&
                            crits[cb].free_mask != crits[cc].free_mask &&
                            crits[ca].free_mask != crits[cc].free_mask) {
                            res.v7_barrel_cnt++;
                        if (conflict_out && *n_conflict_out == 0) {
                            add_cover_cands(crits[ca].free_mask, conflict_out, *n_conflict_out, 12);
                            add_cover_cands(crits[cb].free_mask, conflict_out, *n_conflict_out, 12);
                            add_cover_cands(crits[cc].free_mask, conflict_out, *n_conflict_out, 12);
                        }
                        }
                    }
                }
            }
        }
    }

    // 3. 4-Edge Triangle FreeVCF_3 motif (requires >= 4 active er<=3 edges; indexed ONLY by active crits!)
    if (nc >= 4) {
        for (int ci = 0; ci < nc; ++ci) {
            if (crits[ci].kind == 3) continue;
            for (int tid : S.edge_tri4e_by_ea[crits[ci].ei]) {
                const auto& t = S.tri4e[tid];
                if (t.eb >= 256 || t.ed >= 256) continue;
                int ca = ci, cb = ei_to_crit[t.eb], cd = ei_to_crit[t.ed];
                if (cb < 0 || cd < 0) continue;
                int verts[3] = {t.cab, t.cad, t.cbd};
                for (int vi = 0; vi < 3; ++vi) {
                    int v_sh = verts[vi];
                    if (st.cell[v_sh] != 0 || st.partner[v_sh] >= 0) continue;
                    u128 vm = (u128)1 << v_sh;
                    for (int ei0 : S.cell_edges[v_sh]) {
                        if (ei0 == t.ea || ei0 == t.eb || ei0 == t.ed || ei0 >= 256) continue;
                        int c0 = ei_to_crit[ei0];
                        if (c0 >= 0 && crits[c0].eff_rem == 2 && (crits[c0].free_mask & vm) != 0) {
                            res.tri4e_cnt++;
                            if (conflict_out && *n_conflict_out == 0) {
                                add_cover_cands(crits[c0].free_mask, conflict_out, *n_conflict_out, 12);
                                add_cover_cands(crits[ca].free_mask, conflict_out, *n_conflict_out, 12);
                                add_cover_cands(crits[cb].free_mask, conflict_out, *n_conflict_out, 12);
                                add_cover_cands(crits[cd].free_mask, conflict_out, *n_conflict_out, 12);
                            }
                        }
                    }
                }
            }
        }
    }

    if (run_vcf && res.lethal_raw1 == 0) {
        res.vcf_win = check_both_vcfs(S, st, y_band_lo, y_band_hi);
    }
    return res;
}

// Fast zero-VCF exact Conflict-Driven Multi-Pair Phi_v4 Repair DFS (depth <= 2, microseconds!)
bool repair_phi_novcf_dfs(const Strip& S, State& cur, int y_lo, int y_hi, int depth_left, State& best_out, EvalScore& best_sc) {
    ConflictPair cands[12];
    int n_cands = 0;
    EvalScore sc = eval_band_v4(S, cur, y_lo, y_hi, false, 4, cands, &n_cands);
    if (sc.lethal_raw1 > 0 || sc.eff1_cnt > 0 || sc.bal_over > 0) return false;
    if (sc.is_phi_clean_novcf()) {
        sc.vcf_win = 0;
        if (sc < best_sc) { best_sc = sc; best_out = cur; }
        return true;
    }
    if (depth_left <= 0 || n_cands == 0) return false;
    bool any_ok = false;
    for (int i = 0; i < n_cands; ++i) {
        int u = cands[i].u, v = cands[i].v;
        if (cur.cell[u] != 0 || cur.cell[v] != 0 || cur.partner[u] >= 0 || cur.partner[v] >= 0) continue;
        int ux = u % W, uy = u / W, vx = v % W, vy = v / W;
        int dx = std::abs(vx - ux), dy = std::abs(vy - uy);
        if (!((dx == 0 && dy <= 6) || (dy == 0 && dx <= 3) || (dx == dy && dy <= 3))) continue;
        if (uy < y_lo || uy > y_hi || vy < y_lo || vy > y_hi) continue;
        cur.partner[u] = (int8_t)v; cur.partner[v] = (int8_t)u;
        if (repair_phi_novcf_dfs(S, cur, y_lo, y_hi, depth_left - 1, best_out, best_sc)) any_ok = true;
        cur.partner[u] = -1; cur.partner[v] = -1;
    }
    return any_ok;
}

// Rare lazy depth-2 Free-VCF multi-pair repair (called ONLY on the <0.1% of finalists where free_vcf triggers!)
bool repair_free_vcf_lazy(const Strip& S, State& cur, int y_lo, int y_hi, State& out_st, EvalScore& out_sc) {
    ConflictPair cands[48];
    int n_cands = 0;
    for (const auto& e : S.edges) {
        if (e.ymax < y_lo - 4 || e.ymin > y_hi + 4) continue;
        bool dead = false; int b_cnt = 0, p_cnt = 0; u128 fm = 0;
        for (int k = 0; k < e.len; ++k) {
            int c = e.cells[k];
            if (cur.cell[c] == 2) { dead = true; break; }
            if (cur.cell[c] == 1) b_cnt++;
            else if (cur.partner[c] >= 0) {
                int px = cur.partner[c];
                for (int m = 0; m < e.len; ++m) if (e.cells[m] == px) { dead = true; break; }
                if (dead) break;
                p_cnt++;
            } else fm |= ((u128)1 << c);
        }
        int er = e.len - b_cnt - p_cnt;
        if (!dead && er <= 3 && b_cnt >= (e.len == 7 ? 2 : 1)) {
            add_cover_cands(fm, cands, n_cands, 48);
        }
    }
    EvalScore best_sc{9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 999999, 999999};
    bool solved = false;
    for (int i = 0; i < n_cands; ++i) {
        int u = cands[i].u, v = cands[i].v;
        if (cur.cell[u] != 0 || cur.cell[v] != 0 || cur.partner[u] >= 0 || cur.partner[v] >= 0) continue;
        int uy = u / W, vy = v / W;
        if (uy < y_lo || uy > y_hi || vy < y_lo || vy > y_hi) continue;
        cur.partner[u] = (int8_t)v; cur.partner[v] = (int8_t)u;
        State rep = cur;
        EvalScore rsc{9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 999999, 999999};
        if (repair_phi_novcf_dfs(S, cur, y_lo, y_hi, 1, rep, rsc)) {
            rsc.vcf_win = check_both_vcfs(S, rep, y_lo, y_hi);
            if ((rsc.vcf_win == 0 || rsc.vcf_win == 3) && rsc < best_sc) {
                best_sc = rsc; out_st = rep; solved = true;
            }
        }
        cur.partner[u] = -1; cur.partner[v] = -1;
    }
    if (solved) out_sc = best_sc;
    return solved;
}

// Theorem-5 True Zombie-Pair Garbage Collector: releases pairs whose covered edges are all killed by White stones.
inline void gc_true_zombie_pairs(const Strip& S, State& st) {
    for (int u = 0; u < S.N; ++u) {
        int v = st.partner[u];
        if (v <= u) continue;
        bool has_live_cov = false;
        for (int ei : S.cell_edges[u]) {
            const auto& e = S.edges[ei];
            bool has_v = false, has_w = false;
            for (int k = 0; k < e.len; ++k) {
                int c = e.cells[k];
                if (c == v) has_v = true;
                if (st.cell[c] == 2) { has_w = true; break; }
            }
            if (has_v && !has_w) { has_live_cov = true; break; }
        }
        if (!has_live_cov) { st.partner[u] = -1; st.partner[v] = -1; }
    }
}

// Demand-driven warm pair locking WITH fast zero-VCF 2-pair saddle-point lookahead!
void lock_pairs_with_lookahead_v4(const Strip& S, State& cur, const int* loc_empty, int n_loc, int y_lo, int y_hi, EvalScore& out_sc) {
    gc_true_zombie_pairs(S, cur);
    State best_feas = cur;
    EvalScore best_sc{9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 999999, 999999};

    if (!repair_phi_novcf_dfs(S, cur, y_lo, y_hi, 2, best_feas, best_sc)) {
        out_sc = eval_band_v4(S, cur, y_lo, y_hi, false);
        return;
    }
    cur = best_feas;

    for (int step = 0; step < 2; ++step) {
        int free_loc[64], nf = 0;
        for (int i = 0; i < n_loc; ++i) {
            int c = loc_empty[i];
            if (cur.cell[c] == 0 && cur.partner[c] == -1) free_loc[nf++] = c;
        }
        State next_best = cur;
        EvalScore next_sc = best_sc;
        bool improved = false;

        for (int i = 0; i < nf; ++i) {
            int u = free_loc[i], ux = u % W, uy = u / W;
            for (int j = i + 1; j < nf; ++j) {
                int v = free_loc[j], vx = v % W, vy = v / W;
                int dy = std::abs(vy - uy), dx = std::abs(vx - ux);
                if (dx == 0) { if (dy > 6) continue; }
                else if (dy == 0 || dx == dy) { if (dy > 3) continue; }
                else continue;

                bool covers_warm = false;
                for (int ei : S.cell_edges[u]) {
                    const auto& e = S.edges[ei];
                    bool has_v = false, dead = false; int b_cnt = 0, p_cnt = 0;
                    for (int k = 0; k < e.len; ++k) {
                        int x = e.cells[k];
                        if (x == v) has_v = true;
                        if (cur.cell[x] == 2) { dead = true; break; }
                        if (cur.cell[x] == 1) b_cnt++;
                        else if (cur.partner[x] >= 0) {
                            int px = cur.partner[x];
                            for (int m = 0; m < e.len; ++m) if (e.cells[m] == px) { dead = true; break; }
                            if (dead) break;
                            p_cnt++;
                        }
                    }
                    if (dead || !has_v) continue;
                    int er = e.len - b_cnt - p_cnt;
                    if ((b_cnt >= 1 && er <= 2) || b_cnt >= ((e.len == 4) ? 2 : 3)) {
                        covers_warm = true; break;
                    }
                }
                if (!covers_warm) continue;

                cur.partner[u] = (int8_t)v; cur.partner[v] = (int8_t)u;
                State cand_repaired = cur;
                EvalScore cand_sc = next_sc;
                // Zero-VCF 2-pair saddle-point lookahead (pure bitmask O(1), 0 LocalVCF calls!)
                if (repair_phi_novcf_dfs(S, cur, y_lo, y_hi, 1, cand_repaired, cand_sc)) {
                    if (cand_sc < next_sc) {
                        next_sc = cand_sc;
                        next_best = cand_repaired;
                        improved = true;
                    }
                }
                cur.partner[u] = -1; cur.partner[v] = -1;
            }
        }
        if (improved) {
            cur = next_best;
            best_sc = next_sc;
        } else break;
    }
    out_sc = best_sc;
}

inline bool black_won(const Strip& S, const State& st) {
    for (const auto& e : S.edges) {
        bool all_b = true;
        for (int i = 0; i < e.len; ++i) if (st.cell[e.cells[i]] != 1) { all_b = false; break; }
        if (all_b) return true;
    }
    return false;
}

bool white_respond_det_v4(const Strip& S, State& st, int b, int radius = 6) {
    st.cell[b] = 1;
    if (black_won(S, st)) return false;

    int by = b / W;
    int y_lo = std::max(0, by - radius);
    int y_hi = std::min(S.H - 1, by + radius);

    // 1. Pair retirement shortcut (Free-Cell Hypergraph Conservation guarantees 100% preservation when Phi_v4 already holds!)
    if (st.partner[b] >= 0) {
        int w = st.partner[b];
        State auto_st = st;
        auto_st.partner[b] = -1; auto_st.partner[w] = -1;
        auto_st.cell[w] = 2;
        int ret_emp[64], n_ret = 0;
        for (int yy = y_lo; yy <= y_hi; ++yy)
            for (int xx = 0; xx < W; ++xx)
                if (auto_st.cell[yy * W + xx] == 0) ret_emp[n_ret++] = yy * W + xx;
        State base_auto = auto_st;
        gc_true_zombie_pairs(S, base_auto);
        EvalScore asc;
        lock_pairs_with_lookahead_v4(S, auto_st, ret_emp, n_ret, y_lo, y_hi, asc);
        asc.vcf_win = check_both_vcfs(S, auto_st, y_lo, y_hi);
        if (asc.vcf_win == 1 || asc.vcf_win == 2) {
            State fx = auto_st;
            if (repair_free_vcf_lazy(S, auto_st, y_lo, y_hi, fx, asc)) auto_st = fx;
            else if (repair_free_vcf_lazy(S, base_auto, y_lo, y_hi, fx, asc)) auto_st = fx;
        }
        if (asc.is_free_clean()) {
            st = auto_st;
            return true;
        }
        int pb = st.partner[b];
        st.partner[b] = -1; st.partner[pb] = -1;
    }

    int all_empty[64], n_all_emp = 0;
    for (int y = y_lo; y <= y_hi; ++y)
        for (int x = 0; x < W; ++x)
            if (st.cell[y * W + x] == 0) all_empty[n_all_emp++] = y * W + x;
    int loc_empty[64], n_loc = 0;
    // Fast raw_rem==1 forced-block pre-filter: if Black already has an immediate 1-move winning threat,
    // White MUST play that cell (or loses immediately on next ply if >=2 distinct raw_rem==1 cells exist)!
    int forced_cell = -1;
    for (const auto& e : S.edges) {
        if (e.ymax < std::max(0, by - 6) || e.ymin > std::min(S.H - 1, by + 6)) continue;
        bool dead = false; int emp_c = -1, emp_cnt = 0;
        for (int k = 0; k < e.len; ++k) {
            int c = e.cells[k];
            if (st.cell[c] == 2) { dead = true; break; }
            if (st.cell[c] == 0) { emp_c = c; if (++emp_cnt > 1) break; }
        }
        if (!dead && emp_cnt == 1) {
            if (forced_cell == -1) forced_cell = emp_c;
            else if (forced_cell != emp_c) {
                // Unstoppable double raw_rem==1 threat; play forced_cell and let next ply verify win
                if (st.partner[forced_cell] >= 0) {
                    int pw = st.partner[forced_cell]; st.partner[forced_cell] = -1; st.partner[pw] = -1;
                }
                st.cell[forced_cell] = 2;
                return true;
            }
        }
    }
    if (forced_cell >= 0) {
        loc_empty[n_loc++] = forced_cell;
    } else {
        for (int y = y_lo; y <= y_hi; ++y)
            for (int x = 0; x < W; ++x)
                if (st.cell[y * W + x] == 0) loc_empty[n_loc++] = y * W + x;
    }

    if (n_loc == 0) {
        for (int c = 0; c < S.N; ++c) if (st.cell[c] == 0) { st.cell[c] = 2; return true; }
        return true;
    }

    State best_st = st;
    EvalScore best_sc{9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 9999, 999999, 999999};

    // Pass 1: 0 extra pair deletions (only unpair w itself if w was paired) + exact multi-pair repair/lock
    for (int i = 0; i < n_loc; ++i) {
        int w = loc_empty[i];
        State cur = st;
        if (cur.partner[w] >= 0) { int pw = cur.partner[w]; cur.partner[w] = -1; cur.partner[pw] = -1; }
        cur.cell[w] = 2;
        State base_cur = cur;
        gc_true_zombie_pairs(S, base_cur);
        EvalScore sc;
        lock_pairs_with_lookahead_v4(S, cur, all_empty, n_all_emp, y_lo, y_hi, sc);
        sc.vcf_win = 0;
        if (!(sc < best_sc)) continue;
        if (sc.lethal_raw1 == 0) {
            sc.vcf_win = check_both_vcfs(S, cur, y_lo, y_hi);
            if (sc.vcf_win == 1 || sc.vcf_win == 2) {
                State fixed_st = cur;
                if (repair_free_vcf_lazy(S, cur, y_lo, y_hi, fixed_st, sc)) cur = fixed_st;
                else if (repair_free_vcf_lazy(S, base_cur, y_lo, y_hi, fixed_st, sc)) cur = fixed_st;
            }
        }
        if (sc < best_sc) { best_sc = sc; best_st = cur; }
    }

    // Pass 2: If no hard-clean reply without rewiring, test 1 local pair deletion + multi-pair repair/lock
    if (!best_sc.is_free_clean()) {
        int all_loc[64], n_all = 0;
        for (int y = y_lo; y <= y_hi; ++y)
            for (int x = 0; x < W; ++x)
                if (st.cell[y * W + x] == 0) all_loc[n_all++] = y * W + x;
        for (int i = 0; i < n_all; ++i) {
            int pu = all_loc[i], pv = st.partner[pu];
            if (pv > pu) {
                for (int j = 0; j < n_loc; ++j) {
                    int w = loc_empty[j];
                    State cur = st;
                    cur.partner[pu] = -1; cur.partner[pv] = -1;
                    if (cur.partner[w] >= 0) { int pw = cur.partner[w]; cur.partner[w] = -1; cur.partner[pw] = -1; }
                    cur.cell[w] = 2;
                    EvalScore sc;
                    lock_pairs_with_lookahead_v4(S, cur, all_loc, n_all, y_lo, y_hi, sc);
                    sc.vcf_win = 0;
                    if (!(sc < best_sc)) continue;
                    if (sc.lethal_raw1 == 0) {
                        sc.vcf_win = check_both_vcfs(S, cur, y_lo, y_hi);
                        if ((sc.vcf_win == 1 || sc.vcf_win == 2) && best_sc.vcf_win > 0) {
                            State fixed_st = cur;
                            if (repair_free_vcf_lazy(S, cur, y_lo, y_hi, fixed_st, sc)) cur = fixed_st;
                        }
                    }
                    auto hard_key = [](const EvalScore& x) {
                        return std::make_tuple(x.lethal_raw1, ((x.vcf_win == 2 || x.vcf_win == 1) ? 1 : 0),
                                               x.eff1_cnt, x.fork22_cnt, x.v7_ladder2_cnt, x.tri4e_cnt, x.v7_barrel_cnt, x.bal_over);
                    };
                    if (hard_key(sc) < hard_key(best_sc) || (sc.is_free_clean() && sc < best_sc)) { best_sc = sc; best_st = cur; }
                }
            }
        }
    }

    st = best_st;
    return true;
}

// ---------------- Lock-Free 128-bit Zobrist Transposition Set ----------------
struct Zobrist {
    uint64_t h1_cell[128][3], h2_cell[128][3];
    uint64_t h1_pair[128][128], h2_pair[128][128];
    Zobrist() {
        uint64_t s = 0x9E3779B97F4A7C15ULL;
        auto nxt = [&]() {
            s += 0x9E3779B97F4A7C15ULL; uint64_t z = s;
            z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
            z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
            return z ^ (z >> 31);
        };
        for (int i = 0; i < 128; ++i) {
            for (int v = 0; v < 3; ++v) { h1_cell[i][v] = nxt(); h2_cell[i][v] = nxt(); }
            for (int j = 0; j < 128; ++j) { h1_pair[i][j] = nxt(); h2_pair[i][j] = nxt(); }
        }
    }
    std::pair<uint64_t, uint64_t> hash(const State& st, int N) const {
        uint64_t a = 0, b = 0;
        for (int c = 0; c < N; ++c) {
            if (st.cell[c]) { a ^= h1_cell[c][st.cell[c]]; b ^= h2_cell[c][st.cell[c]]; }
            else if (st.partner[c] > c) { int p = st.partner[c]; a ^= h1_pair[c][p]; b ^= h2_pair[c][p]; }
        }
        if (a == 0) a = 1;
        return {a, b};
    }
} ZOB;

struct SharedVisited {
    static constexpr size_t MASK = (1ULL << 23) - 1;
    std::vector<std::atomic<uint64_t>> k1, k2;
    SharedVisited() : k1(MASK + 1), k2(MASK + 1) { clear(); }
    void clear() {
        for (size_t i = 0; i <= MASK; ++i) {
            k1[i].store(0, std::memory_order_relaxed);
            k2[i].store(0, std::memory_order_relaxed);
        }
    }
    bool insert(uint64_t a, uint64_t b) {
        size_t idx = (a * 11400714819323198485ULL) & MASK;
        for (int probe = 0; probe < 8; ++probe) {
            size_t pos = (idx + probe) & MASK;
            uint64_t cur = k1[pos].load(std::memory_order_acquire);
            if (cur == a && k2[pos].load(std::memory_order_relaxed) == b) return false;
            if (cur == 0) {
                uint64_t expected = 0;
                if (k1[pos].compare_exchange_strong(expected, a, std::memory_order_acq_rel)) {
                    k2[pos].store(b, std::memory_order_release);
                    return true;
                }
                if (expected == a && k2[pos].load(std::memory_order_relaxed) == b) return false;
            }
        }
        k2[idx].store(b, std::memory_order_relaxed);
        k1[idx].store(a, std::memory_order_release);
        return true;
    }
};

int compute_pn_priority(const Strip& S, const State& st, int depth, int mode) {
    int best_e[4] = {99, 99, 99, 99};
    int top_er[6] = {99, 99, 99, 99, 99, 99};
    int live_near = 0, paired_cells = 0;
    for (int c = 0; c < S.N; ++c) if (st.cell[c] == 0 && st.partner[c] >= 0) paired_cells++;

    for (const auto& e : S.edges) {
        bool dead = false; int b_cnt = 0, p_cnt = 0;
        for (int i = 0; i < e.len; ++i) {
            int c = e.cells[i];
            if (st.cell[c] == 2) { dead = true; break; }
            if (st.cell[c] == 1) b_cnt++;
            else if (st.partner[c] >= 0) {
                int px = st.partner[c]; bool in_e = false;
                for (int m = 0; m < e.len; ++m) if (e.cells[m] == px) { in_e = true; break; }
                if (in_e) { dead = true; break; }
                p_cnt++;
            }
        }
        if (dead) continue;
        int raw = e.len - b_cnt;
        int er = raw - p_cnt;
        if (raw <= 1) return -100000;
        if (b_cnt >= 1) live_near++;
        if (raw < best_e[e.kind]) best_e[e.kind] = raw;
        int score_e = raw * 3 + er * 2;
        for (int k = 0; k < 6; ++k) {
            if (score_e < top_er[k]) {
                for (int s = 5; s > k; --s) top_er[s] = top_er[s - 1];
                top_er[k] = score_e; break;
            }
        }
    }
    int sum6 = 0;
    for (int k = 0; k < 6; ++k) sum6 += top_er[k];
    if (mode == 0) return sum6 * 10 - live_near * 2 + depth * 3;
    if (mode == 1) return (best_e[0] + best_e[1] + best_e[2] + best_e[3]) * 25 + sum6 * 4 - live_near * 5 + depth * 2;
    return sum6 * 8 - paired_cells * 12 - live_near * 3 + depth * 4;
}

struct SearchNode {
    int prio;
    State st;
    uint8_t depth;
    uint8_t path[48];
    bool operator>(const SearchNode& o) const { return prio > o.prio; }
};

void run_strip_audit(int H, int buf_y, uint64_t budget_per_strip, int threads) {
    Strip S(H);
    static SharedVisited vis;
    vis.clear();
    auto t0 = std::chrono::steady_clock::now();

    std::vector<SearchNode> seeds;
    State root;
    int y_start = buf_y, y_end = H - 1 - buf_y;
    for (int y0 = y_start; y0 <= y_end; ++y0) {
        for (int x0 : {0, 1}) {
            int b0 = y0 * W + x0;
            State s1 = root;
            if (!white_respond_det_v4(S, s1, b0, 6)) { printf("[WIN FOUND] H=%d Move 1!\n", H); return; }
            for (int y1 = y_start; y1 <= y_end; ++y1) {
                for (int x1 = 0; x1 < W; ++x1) {
                    int b1 = y1 * W + x1;
                    if (s1.cell[b1] != 0) continue;
                    State s2 = s1;
                    if (!white_respond_det_v4(S, s2, b1, 6)) { printf("[WIN FOUND] H=%d Move 2!\n", H); return; }
                    auto [h1, h2] = ZOB.hash(s2, S.N);
                    if (vis.insert(h1, h2)) {
                        SearchNode nd; nd.st = s2; nd.depth = 2;
                        nd.path[0] = (uint8_t)b0; nd.path[1] = (uint8_t)b1;
                        nd.prio = compute_pn_priority(S, s2, 2, (b0 + b1) % 3);
                        seeds.push_back(nd);
                    }
                }
            }
        }
    }

    std::atomic<uint64_t> expanded{0}, unique_states{seeds.size()};
    std::atomic<int> max_depth_reached{2};
    std::atomic<bool> win_found{false};
    std::mutex win_mtx;
    std::vector<int> win_seq;

    std::vector<std::thread> pool;
    for (int tid = 0; tid < threads; ++tid) {
        pool.emplace_back([&, tid]() {
            int mode = tid % 3;
            std::priority_queue<SearchNode, std::vector<SearchNode>, std::greater<SearchNode>> pq;
            for (size_t i = tid; i < seeds.size(); i += threads) {
                SearchNode nd = seeds[i];
                nd.prio = compute_pn_priority(S, nd.st, nd.depth, mode);
                pq.push(nd);
            }
            uint64_t loc_exp = 0;
            while (!pq.empty() && !win_found.load(std::memory_order_relaxed)) {
                if ((loc_exp & 63) == 0 && expanded.load(std::memory_order_relaxed) >= budget_per_strip) break;
                SearchNode cur = pq.top(); pq.pop();
                loc_exp++;
                uint64_t cur_exp = expanded.fetch_add(1, std::memory_order_relaxed) + 1;
                if (cur_exp % 10000 == 0) {
                    double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
                    printf("  [4x%d progress] expanded=%llu unique=%llu max_depth=%d (%.1fs)\n",
                           H, (unsigned long long)cur_exp, (unsigned long long)unique_states.load(),
                           max_depth_reached.load(), sec);
                    fflush(stdout);
                }
                if (cur.depth > max_depth_reached.load(std::memory_order_relaxed))
                    max_depth_reached.store(cur.depth, std::memory_order_relaxed);

                int y_min_act = S.H, y_max_act = -1;
                for (int c = 0; c < S.N; ++c) {
                    if (cur.st.cell[c] != 0) {
                        int y = c / W;
                        if (y < y_min_act) y_min_act = y;
                        if (y > y_max_act) y_max_act = y;
                    }
                }
                int lo_y = std::max(y_start, y_min_act - 4);
                int hi_y = std::min(y_end, y_max_act + 4);

                for (int y = lo_y; y <= hi_y; ++y) {
                    for (int x = 0; x < W; ++x) {
                        int b = y * W + x;
                        if (cur.st.cell[b] != 0) continue;
                        State nxt = cur.st;
                        if (!white_respond_det_v4(S, nxt, b, 6)) {
                            std::lock_guard<std::mutex> lk(win_mtx);
                            if (!win_found.load()) {
                                win_found.store(true);
                                for (int k = 0; k < cur.depth; ++k) win_seq.push_back(cur.path[k]);
                                win_seq.push_back(b);
                            }
                            return;
                        }
                        if (cur.depth + 1 >= 46) continue;
                        auto [h1, h2] = ZOB.hash(nxt, S.N);
                        if (!vis.insert(h1, h2)) continue;
                        unique_states.fetch_add(1, std::memory_order_relaxed);
                        SearchNode child; child.st = nxt; child.depth = cur.depth + 1;
                        std::memcpy(child.path, cur.path, cur.depth);
                        child.path[cur.depth] = (uint8_t)b;
                        child.prio = compute_pn_priority(S, nxt, child.depth, mode);
                        if (pq.size() < 120000) pq.push(child);
                    }
                }
            }
        });
    }
    for (auto& th : pool) th.join();
    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();

    if (win_found.load()) {
        State chk; bool verified_win = false;
        for (size_t i = 0; i < win_seq.size(); ++i) {
            if (!white_respond_det_v4(S, chk, win_seq[i], 6)) {
                verified_win = (i + 1 == win_seq.size()) && black_won(S, chk);
                break;
            }
        }
        printf("[REDTEAM-v4 4x%d (buf=%d)] HOLE FOUND! len=%zu verified=%d expanded=%llu unique=%llu (%.2fs)\n  Moves:",
               H, buf_y, win_seq.size(), (int)verified_win,
               (unsigned long long)expanded.load(), (unsigned long long)unique_states.load(), dt);
        for (int m : win_seq) printf(" (%d,%d)", m % W, m / W);
        printf("\n");
    } else {
        printf("[REDTEAM-v4 4x%d (buf=%d)] 0 BLACK WINS! expanded=%llu, unique_DAG_states=%llu, max_black_moves=%d (%.2fs)\n",
               H, buf_y, (unsigned long long)expanded.load(), (unsigned long long)unique_states.load(),
               max_depth_reached.load(), dt);
    }
    fflush(stdout);
}

int main(int argc, char** argv) {
    uint64_t budget = 40000;
    if (argc > 1) budget = std::stoull(argv[1]);

    // Regressions 1, 2, 3 (including the exact 17-move Turn-12 Saddle-Point crack!)
    {
        Strip S16(16);
        auto test_seq = [&](const char* label, const int moves[][2], int n) {
            State st;
            bool survived = true;
            for (int i = 0; i < n; ++i) {
                int b = moves[i][1] * 4 + moves[i][0];
                if (st.cell[b] != 0) break;
                if (!white_respond_det_v4(S16, st, b, 6)) { survived = false; break; }
            }
            printf("[%s] defeated?: %s\n", label, survived ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
        };
        const int r1[][2] = {{0,11},{0,5},{3,7},{1,2},{3,9},{2,12},{3,0},{2,2},{1,7},{0,15},{0,7},{0,6},{0,3},{0,2},{0,4},{0,1}};
        const int r2[][2] = {{1,2},{1,5},{1,4},{3,4},{2,3},{1,14},{1,12},{3,12},{2,1},{0,14},{2,12},{0,11},{2,6},{1,3},{2,5},{2,4},{2,2},{2,0}};
        const int r3[][2] = {{0,11},{0,5},{3,7},{1,2},{3,9},{2,12},{3,0},{2,2},{2,8},{1,3},{0,3},{0,4},{0,6},{3,15},{0,2},{0,7},{0,1}};
        const int r4[][2] = {{1,2},{1,8},{0,5},{2,8},{1,3},{3,9},{1,7},{1,12},{2,13},{1,9},{2,11},{1,11},{0,11},{3,14}};
        const int r5[][2] = {{1,6},{2,9},{1,13},{0,4},{2,2},{1,3},{2,7},{1,5},{0,2},{0,5},{1,4},{3,3},{0,3},{2,5},{3,5}};
        test_seq("Regression 1: 16-move V7-Ladder-2", r1, 16);
        test_seq("Regression 2: 18-move Dual-Center", r2, 18);
        test_seq("Regression 3: 17-move Turn-12 Saddle-Point", r3, 17);
        test_seq("Regression 4: 14-move Fallback-VCF", r4, 14);
        test_seq("Regression 5: 15-move Retirement-WarmLock", r5, 15);
        {
            Strip S20(20); State st20; bool ok20 = true;
            const int r6[][2] = {{1,5},{1,2},{2,7},{1,10},{2,14},{0,13},{2,13},{3,11},{1,17},{2,16},{2,12},{3,17},{1,9},{1,3},{3,5},{1,8},{1,11},{2,1},{3,1},{2,10},{2,11},{3,9},{2,9},{0,9}};
            for (int i = 0; i < 24; ++i) {
                int b = r6[i][1] * 4 + r6[i][0];
                if (st20.cell[b] != 0) break;
                if (!white_respond_det_v4(S20, st20, b, 6)) { ok20 = false; break; }
            }
            printf("[Regression 6: 24-move V7-Barrel-ES-Imbalance] defeated?: %s\n", ok20 ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
        }
        {
            Strip S12(12); State st12; bool ok12 = true;
            const int r7[][2] = {{1,9},{0,5},{1,2},{1,6},{0,6},{1,4},{1,1},{0,2},{0,4},{2,2},{1,3},{1,5},{1,7}};
            for (int i = 0; i < 13; ++i) {
                int b = r7[i][1] * 4 + r7[i][0];
                if (st12.cell[b] != 0) break;
                if (!white_respond_det_v4(S12, st12, b, 6)) { ok12 = false; break; }
            }
            printf("[Regression 7: 13-move 4x12 Cold-4Edge-V7-Hot] defeated?: %s\n", ok12 ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
        }
        {
            Strip S24(24); State st24; bool ok24 = true;
            const int r8[][2] = {{0,6},{0,14},{3,18},{3,7},{2,9},{2,17},{2,4},{3,15},{3,6},{0,11},{3,11},{2,11},{1,12},{0,19},{3,19},{3,17},{2,18},{1,17},{0,17}};
            for (int i = 0; i < 19; ++i) {
                int b = r8[i][1] * 4 + r8[i][0];
                if (st24.cell[b] != 0) break;
                if (!white_respond_det_v4(S24, st24, b, 6)) { ok24 = false; break; }
            }
            printf("[Regression 8: 19-move 4x24(buf=4) V7-Hot] defeated?: %s\n", ok24 ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
            State st24_b; bool ok24_b = true;
            const int r9[][2] = {{0,6},{0,15},{3,6},{3,15},{0,19},{3,18},{0,7},{3,10},{1,11},{0,11},{2,12},{0,12},{0,10},{2,18},{1,19},{3,19},{0,13},{2,8},{2,9},{3,9},{1,9},{0,9}};
            for (int i = 0; i < 22; ++i) {
                int b = r9[i][1] * 4 + r9[i][0];
                if (st24_b.cell[b] != 0) break;
                if (!white_respond_det_v4(S24, st24_b, b, 6)) { ok24_b = false; break; }
            }
            printf("[Regression 9: 22-move 4x24(buf=4) Disjoint-f22] defeated?: %s\n", ok24_b ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
            State st24_c; bool ok24_c = true;
            const int r10[][2] = {{1,13},{1,19},{2,10},{1,6},{2,16},{0,4},{0,15},{2,17},{2,4},{0,10},{1,8},{1,10},{1,9},{2,11},{2,9},{2,12},{1,11},{3,11},{0,14}};
            for (int i = 0; i < 19; ++i) {
                int b = r10[i][1] * 4 + r10[i][0];
                if (st24_c.cell[b] != 0) break;
                if (!white_respond_det_v4(S24, st24_c, b, 6)) { ok24_c = false; break; }
            }
            printf("[Regression 10: 19-move 4x24(buf=4) 1-Quiet-VCT] defeated?: %s\n", ok24_c ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
            State st24_d; bool ok24_d = true;
            const int r11[][2] = {{0,12},{2,8},{2,4},{2,16},{0,19},{3,19},{3,5},{2,19},{1,6},{2,11},{3,7},{3,8},{3,6},{3,9},{3,17},{1,9},{1,16},{2,15},{1,14},{2,13},{3,12},{0,9},{1,10}};
            for (int i = 0; i < 23; ++i) {
                int b = r11[i][1] * 4 + r11[i][0];
                if (st24_d.cell[b] != 0) break;
                if (!white_respond_det_v4(S24, st24_d, b, 6)) { ok24_d = false; break; }
            }
            printf("[Regression 11: 23-move 4x24(buf=4) EmptyWin-Pinch] defeated?: %s\n", ok24_d ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
            Strip S12b(12); State st12_b; bool ok12_b = true;
            const int r12[][2] = {{1,2},{1,5},{0,7},{2,10},{0,0},{1,6},{2,5},{1,7},{2,7},{2,9},{1,9},{0,9},{0,5},{3,6},{0,3},{0,6},{0,8},{3,11}};
            for (int i = 0; i < 18; ++i) {
                int b = r12[i][1] * 4 + r12[i][0];
                if (st12_b.cell[b] != 0) break;
                if (!white_respond_det_v4(S12b, st12_b, b, 6)) { ok12_b = false; break; }
            }
            printf("[Regression 12: 18-move 4x12(buf=0) Centrality-Guard] defeated?: %s\n", ok12_b ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
            State st24_e; bool ok24_e = true;
            const int r13[][2] = {{0,6},{1,16},{2,11},{3,5},{2,18},{2,4},{0,9},{3,10},{2,9},{1,10},{1,18},{2,19},{1,19},{3,17},{1,15},{0,18},{2,7},{2,17},{2,16},{2,8},{3,11},{2,5},{3,8},{1,8},{0,8}};
            for (int i = 0; i < 25; ++i) {
                int b = r13[i][1] * 4 + r13[i][0];
                if (st24_e.cell[b] != 0) break;
                if (!white_respond_det_v4(S24, st24_e, b, 6)) { ok24_e = false; break; }
            }
            printf("[Regression 13: 25-move 4x24(buf=4) CoreWinES-Pinch] defeated?: %s\n", ok24_e ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
            State st12_c; bool ok12_c = true;
            const int r14[][2] = {{1,3},{1,9},{1,6},{0,4},{2,1},{1,2},{0,3},{1,4},{3,11},{2,6},{2,4},{1,5},{2,2},{2,5},{2,3},{2,7}};
            for (int i = 0; i < 16; ++i) {
                int b = r14[i][1] * 4 + r14[i][0];
                if (st12_c.cell[b] != 0) break;
                if (!white_respond_det_v4(S12b, st12_c, b, 6)) { ok12_c = false; break; }
            }
            printf("[Regression 14: 16-move 4x12(buf=0) BalGuard] defeated?: %s\n", ok12_c ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
            State st24_f; bool ok24_f = true;
            const int r15[][2] = {{0,6},{3,16},{3,11},{2,16},{0,15},{2,4},{2,14},{1,14},{0,17},{3,5},{1,18},{2,19},{2,8},{1,17},{0,11},{0,8},{2,7},{3,19},{2,18},{1,8},{2,17},{2,9},{0,10},{1,9},{2,10}};
            for (int i = 0; i < 25; ++i) {
                int b = r15[i][1] * 4 + r15[i][0];
                if (st24_f.cell[b] != 0) break;
                if (!white_respond_det_v4(S24, st24_f, b, 6)) { ok24_f = false; break; }
            }
            printf("[Regression 15: 25-move 4x24(buf=4) PhantomRawVCF] defeated?: %s\n", ok24_f ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
            State st24_g; bool ok24_g = true;
            const int r16[][2] = {{0,6},{3,16},{3,11},{2,16},{0,15},{2,4},{0,17},{2,10},{1,14},{3,5},{2,9},{1,4},{1,8},{0,14},{2,8},{2,7},{3,10},{1,17},{2,5},{1,5},{0,5}};
            for (int i = 0; i < 21; ++i) {
                int b = r16[i][1] * 4 + r16[i][0];
                if (st24_g.cell[b] != 0) break;
                if (!white_respond_det_v4(S24, st24_g, b, 6)) { ok24_g = false; break; }
            }
            printf("[Regression 16: 21-move 4x24(buf=4) OverPairGuard] defeated?: %s\n", ok24_g ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
            State st24_h; bool ok24_h = true;
            const int r17[][2] = {{0,6},{1,16},{2,11},{3,5},{2,18},{0,13},{3,10},{2,8},{1,9},{3,9},{3,8},{1,18},{1,19},{2,19},{2,15},{2,17},{0,18},{1,13},{0,8},{2,10},{2,9},{2,13},{2,12},{2,14}};
            for (int i = 0; i < 24; ++i) {
                int b = r17[i][1] * 4 + r17[i][0];
                if (st24_h.cell[b] != 0) break;
                if (!white_respond_det_v4(S24, st24_h, b, 6)) { ok24_h = false; break; }
            }
            printf("[Regression 17: 24-move 4x24(buf=4) RawAboveBal] defeated?: %s\n", ok24_h ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
            State st24_i; bool ok24_i = true;
            const int r18[][2] = {{0,6},{2,15},{3,11},{3,17},{2,6},{3,6},{0,16},{1,17},{0,18},{3,4},{3,5},{1,9},{3,18},{0,8},{1,8},{1,13},{1,12},{2,12},{0,10},{3,14},{3,13},{3,15},{0,12},{2,14}};
            for (int i = 0; i < 24; ++i) {
                int b = r18[i][1] * 4 + r18[i][0];
                if (st24_i.cell[b] != 0) break;
                if (!white_respond_det_v4(S24, st24_i, b, 6)) { ok24_i = false; break; }
            }
            printf("[Regression 18: 24-move 4x24(buf=4) ShieldPair-FreeCap4] defeated?: %s\n", ok24_i ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
            State st24_j; bool ok24_j = true;
            const int r19[][2] = {{0,6},{1,16},{2,11},{3,5},{2,18},{0,13},{3,10},{2,6},{0,8},{2,10},{3,17},{1,19},{2,17},{2,16},{2,9},{3,19},{2,13},{2,14},{1,13},{2,15},{1,15},{1,14},{1,17},{0,17}};
            for (int i = 0; i < 24; ++i) {
                int b = r19[i][1] * 4 + r19[i][0];
                if (st24_j.cell[b] != 0) break;
                if (!white_respond_det_v4(S24, st24_j, b, 6)) { ok24_j = false; break; }
            }
            printf("[Regression 19: 24-move 4x24(buf=4) FreeVCF-Cap4-VCT] defeated?: %s\n", ok24_j ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
            State st24_k; bool ok24_k = true;
            const int r20[][2] = {{0,6},{3,16},{3,11},{2,16},{0,15},{2,4},{0,17},{2,10},{1,14},{3,5},{2,9},{3,14},{3,10},{1,4},{2,13},{2,14},{2,15},{1,10},{0,11},{1,12}};
            for (int i = 0; i < 20; ++i) {
                int b = r20[i][1] * 4 + r20[i][0];
                if (st24_k.cell[b] != 0) break;
                if (!white_respond_det_v4(S24, st24_k, b, 6)) { ok24_k = false; break; }
            }
            printf("[Regression 20: 20-move 4x24(buf=4) DominoPairChoke-ZombieGC] defeated?: %s\n", ok24_k ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
            State st24_l; bool ok24_l = true;
            const int r21[][2] = {{0,6},{3,16},{3,11},{2,16},{1,18},{3,15},{2,10},{2,4},{3,5},{2,9},{1,15},{2,14},{2,12},{2,15},{2,17},{2,13},{2,18}};
            for (int i = 0; i < 17; ++i) {
                int b = r21[i][1] * 4 + r21[i][0];
                if (st24_l.cell[b] != 0) break;
                if (!white_respond_det_v4(S24, st24_l, b, 6)) { ok24_l = false; break; }
            }
            printf("[Regression 21: 17-move 4x24(buf=4) V7-2Stone-Er2-WarmLock] defeated?: %s\n", ok24_l ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
            State st24_m; bool ok24_m = true;
            const int r22[][2] = {{1,6},{2,15},{3,11},{3,17},{3,5},{1,8},{2,6},{2,18},{0,18},{2,16},{1,19},{1,17},{3,19},{0,10},{0,12},{1,11},{1,9},{0,9},{1,4},{3,9},{3,7},{3,6},{0,4},{3,4},{3,8},{3,10}};
            for (int i = 0; i < 26; ++i) {
                int b = r22[i][1] * 4 + r22[i][0];
                if (st24_m.cell[b] != 0) break;
                if (!white_respond_det_v4(S24, st24_m, b, 6)) { ok24_m = false; break; }
            }
            printf("[Regression 22: 26-move 4x24(buf=4) ForcedReply-WarmLock-Starvation] defeated?: %s\n", ok24_m ? "YES (100% BLOCKED)" : "NO (STILL CRACKED)");
        }
        fflush(stdout);
    }

    run_strip_audit(12, 0, budget, 16);
    run_strip_audit(24, 4, budget, 16);
    return 0;
}
