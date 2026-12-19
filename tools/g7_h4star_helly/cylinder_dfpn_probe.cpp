// cylinder_dfpn_probe.cpp
// Boundaryless Periodic Cylinder Z_4 x Z_L (y mod L, ZERO top/bottom boundaries, 4*L dihedral-shift canonicalization)
// One-Sided Proof-Number Red-Team + Reachable-State Invariant Envelope Collector.

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <queue>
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
    int y0;
    int span; // 1 for H4, 4 for D4+/D4-, 7 for V7
};

struct Tri4EMotif {
    int ea, eb, ed;
    int cab, cad, cbd;
};

struct CylinderStrip {
    int L;
    int N;
    std::vector<Edge> edges;
    std::vector<std::vector<int>> win_edges;
    std::vector<std::vector<int>> cell_edges;
    std::vector<Tri4EMotif> tri4e;
    std::vector<std::vector<int>> edge_tri4e_by_ea;

    inline int modL(int y) const {
        int r = y % L;
        return r < 0 ? r + L : r;
    }
    inline int cdist(int y1, int y2) const {
        int d = std::abs(y1 - y2) % L;
        return std::min(d, L - d);
    }
    inline bool edge_in_arc(const Edge& e, int k, int wlen) const {
        int off = modL(e.y0 - k);
        return off + e.span <= wlen;
    }
    inline bool row_in_arc(int ry, int k, int wlen) const {
        return modL(ry - k) < wlen;
    }

    explicit CylinderStrip(int l) : L(l), N(W * l) {
        auto cid = [&](int x, int y) { return modL(y) * W + x; };
        for (int y = 0; y < L; ++y) {
            edges.push_back({0, 4, {cid(0,y), cid(1,y), cid(2,y), cid(3,y), 0,0,0}, y, 1});
            edges.push_back({1, 4, {cid(0,y), cid(1,y+1), cid(2,y+2), cid(3,y+3), 0,0,0}, y, 4});
            edges.push_back({2, 4, {cid(3,y), cid(2,y+1), cid(1,y+2), cid(0,y+3), 0,0,0}, y, 4});
            for (int x = 0; x < W; ++x) {
                edges.push_back({3, 7, {cid(x,y), cid(x,y+1), cid(x,y+2), cid(x,y+3), cid(x,y+4), cid(x,y+5), cid(x,y+6)}, y, 7});
            }
        }
        cell_edges.resize(N);
        for (int ei = 0; ei < (int)edges.size(); ++ei)
            for (int i = 0; i < edges[ei].len; ++i) cell_edges[edges[ei].cells[i]].push_back(ei);

        win_edges.resize(L);
        for (int k = 0; k < L; ++k) {
            for (int ei = 0; ei < (int)edges.size(); ++ei)
                if (edge_in_arc(edges[ei], k, 7)) win_edges[k].push_back(ei);
        }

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

    void init_all(const CylinderStrip& S, const State& st, bool mode_free = false) {
        n_edges = 0; nodes = 0;
        std::memset(tt_keys, 0, sizeof(tt_keys));
        free_mode = mode_free;
        int8_t p_idx[128], p_side[128];
        if (mode_free) {
            std::memset(p_idx, -1, sizeof(p_idx));
            int m = 0;
            for (int c = 0; c < S.N; ++c) {
                int p = st.partner[c];
                if (p > c && m < 62) {
                    p_idx[c] = (int8_t)m; p_side[c] = 0;
                    p_idx[p] = (int8_t)m; p_side[p] = 1;
                    m++;
                }
            }
        }
        for (const auto& e : S.edges) {
            bool dead = false; u128 rem_mask = 0; uint64_t rm = 0, rv = 0; int b_cnt = 0;
            for (int i = 0; i < e.len; ++i) {
                int c = e.cells[i];
                if (st.cell[c] == 2) { dead = true; break; }
                if (st.cell[c] == 1) { b_cnt++; continue; }
                if (mode_free && st.partner[c] >= 0) {
                    int px = st.partner[c];
                    for (int m = 0; m < e.len; ++m) if (e.cells[m] == px) { dead = true; break; }
                    if (dead) break;
                    int pi = p_idx[c];
                    if (pi >= 0) { rm |= (1ULL << pi); if (p_side[c] == 1) rv |= (1ULL << pi); }
                    continue;
                }
                rem_mask |= ((u128)1 << c);
            }
            if (dead) continue;
            int pc = popc128(rem_mask);
            int cap = (e.len == 7 && b_cnt >= (mode_free ? 1 : 2)) ? 5 : 4;
            if (pc <= cap && n_edges < 256) {
                rmask[n_edges] = rm; rval[n_edges] = rv; live_masks[n_edges++] = rem_mask;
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
            int f_idx[32]; u128 f_cell[32], f_orig[32]; int nf = 0; u128 forced_union = 0;
            u128 win_edge_m = 0; bool instant = false;
            for (int i = 0; i < n_edges; ++i) {
                u128 m = live_masks[i];
                if (m & add_w) continue;
                u128 rem = m & ~nb;
                int pc = popc128(rem);
                if (pc == 0) { instant = true; win_edge_m = m; break; }
                if (pc == 1) { forced_union |= rem; if (nf < 32) { f_idx[nf] = i; f_cell[nf] = rem; f_orig[nf] = m; nf++; } }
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

struct ConflictPair { int u, v; };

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

inline int check_both_vcfs_cyl(const CylinderStrip& S, const State& st) {
    LocalVCF free_vcf; free_vcf.init_all(S, st, true);
    if (free_vcf.black_has_vcf(0, 0, 6)) return 2;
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
    LocalVCF raw_vcf; raw_vcf.init_all(S, st, false);
    if (raw_vcf.black_has_vcf(0, 0, 8)) return 3;
    return 0;
}

inline void add_cover_cands(u128 fmask, ConflictPair* out, int& n_out, int max_out) {
    int cells[8], nc = 0;
    while (fmask && nc < 8) { int c = LocalVCF::ctz128(fmask); cells[nc++] = c; fmask &= ~((u128)1 << c); }
    for (int i = 0; i < nc; ++i)
        for (int j = i + 1; j < nc; ++j)
            if (n_out < max_out) out[n_out++] = {cells[i], cells[j]};
}

inline bool valid_coedge_pair_cyl(const CylinderStrip& S, int u, int v) {
    int ux = u % W, uy = u / W, vx = v % W, vy = v / W;
    int dx = std::abs(vx - ux), dy = S.cdist(uy, vy);
    if (dx == 0) return dy <= 6;
    if (dy == 0) return dx <= 3;
    for (int ei : S.cell_edges[u]) {
        const auto& e = S.edges[ei];
        if (e.kind == 1 || e.kind == 2) {
            for (int k = 0; k < 4; ++k) if (e.cells[k] == v) return true;
        }
    }
    return false;
}

EvalScore eval_cyl(const CylinderStrip& S, const State& st, int by, bool run_vcf = false, int bal_cap = 4, ConflictPair* conflict_out = nullptr, int* n_conflict_out = nullptr) {
    EvalScore res{0,0,0,0,0,0,0,0,0,0,0,0,0,0};
    if (n_conflict_out) *n_conflict_out = 0;
    int8_t p_idx[128], p_side[128];
    int p_u[56], p_v[56], d_es[128];
    for (int i = 0; i < S.N; ++i) { p_idx[i] = -1; d_es[i] = 0; }
    int m = 0;
    for (int c = 0; c < S.N; ++c) {
        int p = st.partner[c];
        if (p > c && m < 54) {
            p_idx[c] = (int8_t)m; p_side[c] = 0;
            p_idx[p] = (int8_t)m; p_side[p] = 1;
            p_u[m] = c; p_v[m] = p; m++;
        }
    }

    for (int k = 0; k < S.L; ++k) {
        int b_in = 0, w_in = 0, p_st = 0;
        for (int dy = 0; dy < 7; ++dy) {
            int y = S.modL(k + dy);
            for (int x = 0; x < W; ++x) {
                int c = y * W + x;
                if (st.cell[c] == 1) b_in++;
                else if (st.cell[c] == 2) w_in++;
                else if (st.partner[c] >= 0) {
                    int py = st.partner[c] / W;
                    if (!S.row_in_arc(py, k, 7)) p_st++;
                }
            }
        }
        int db = b_in - w_in + p_st;
        if (db > bal_cap) res.bal_over += (db - bal_cap);
    }

    struct CritEdge { int ei, kind, y0, eff_rem, rem_raw; uint64_t rmask, rval; u128 free_mask; };
    CritEdge crits[180];
    int16_t ei_to_crit[256];
    std::memset(ei_to_crit, -1, sizeof(ei_to_crit));
    int nc = 0;
    int v7_edge_at[4][32];
    std::memset(v7_edge_at, -1, sizeof(v7_edge_at));
    int win_raw_es[32] = {0};

    for (int ei = 0; ei < (int)S.edges.size(); ++ei) {
        const auto& e = S.edges[ei];
        bool dead = false; int b_cnt = 0, p_cnt = 0;
        uint64_t rmask = 0, rval = 0, seen_p = 0; u128 fmask = 0;
        for (int i = 0; i < e.len; ++i) {
            int c = e.cells[i]; uint8_t v = st.cell[c];
            if (v == 2) { dead = true; break; }
            if (v == 1) { b_cnt++; continue; }
            int pi = p_idx[c];
            if (pi >= 0) {
                if (seen_p & (1ULL << pi)) { dead = true; break; }
                seen_p |= (1ULL << pi); p_cnt++; rmask |= (1ULL << pi);
                if (p_side[c] == 1) rval |= (1ULL << pi);
            } else fmask |= ((u128)1 << c);
        }
        if (dead) continue;
        int rem_raw = e.len - b_cnt, eff_rem = rem_raw - p_cnt;
        int w_raw = (rem_raw <= 0) ? 256 : (128 >> std::min(rem_raw, 7));
        res.sum_edge_es += w_raw;
        for (int i = 0; i < e.len; ++i) if (st.cell[e.cells[i]] == 0) d_es[e.cells[i]] += w_raw;
        if (b_cnt >= 1) {
            for (int k = 0; k < S.L; ++k) if (S.edge_in_arc(e, k, 7)) win_raw_es[k] += w_raw;
        }
        if (rem_raw <= 1) res.lethal_raw1 += (2 - rem_raw);
        else if (eff_rem <= 1) res.eff1_cnt += (2 - eff_rem);
        if (e.kind == 3 && (eff_rem <= 3 || b_cnt >= 3)) res.v7_hot_cnt += 2;
        else if (e.kind != 3 && b_cnt >= 2) res.v7_hot_cnt += 1;
        if (eff_rem <= 3 && nc < 180) {
            if (eff_rem == 2) res.c2_cnt++;
            if (e.kind == 3) v7_edge_at[e.cells[0] % W][e.y0] = nc;
            if (ei < 256) ei_to_crit[ei] = (int16_t)nc;
            crits[nc++] = {ei, e.kind, e.y0, eff_rem, rem_raw, rmask, rval, fmask};
        }
    }
    for (int r = 0; r < m; ++r) res.sum_edge_es += std::abs(d_es[p_u[r]] - d_es[p_v[r]]);
    for (int d = 0; d <= 6; ++d) {
        int k = S.modL(by - d);
        if (win_raw_es[k] > res.max_win_es) res.max_win_es = win_raw_es[k];
    }

    for (int i = 0; i < nc; ++i) {
        for (int j = i + 1; j < nc; ++j) {
            u128 f_inter = crits[i].free_mask & crits[j].free_mask;
            if (f_inter == 0) continue;
            uint64_t common = crits[i].rmask & crits[j].rmask;
            if ((crits[i].rval & common) != (crits[j].rval & common)) continue;
            if (crits[i].eff_rem == 2 && crits[j].eff_rem == 2) {
                if (LocalVCF::popc128(f_inter) == 1) {
                    res.fork22_cnt++;
                    if (conflict_out && *n_conflict_out == 0) {
                        add_cover_cands(crits[i].free_mask, conflict_out, *n_conflict_out, 12);
                        add_cover_cands(crits[j].free_mask, conflict_out, *n_conflict_out, 12);
                    }
                }
            } else if (crits[i].rem_raw <= 3 && crits[j].rem_raw <= 3) {
                res.raw22_inter++;
            }
        }
    }

    for (int x = 0; x < W; ++x) {
        for (int ya = 0; ya < S.L; ++ya) {
            int ca = v7_edge_at[x][ya];
            if (ca < 0) continue;
            for (int d1 = 1; d1 <= 5; ++d1) {
                int yb = S.modL(ya + d1);
                int cb = v7_edge_at[x][yb];
                if (cb < 0) continue;
                res.v7_double_cnt++;
                u128 shared_free = crits[ca].free_mask & crits[cb].free_mask;
                uint64_t vc = crits[ca].rmask & crits[cb].rmask;
                if (LocalVCF::popc128(shared_free) == 1 && ((crits[ca].rval ^ crits[cb].rval) & vc) == 0) {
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
                for (int d2 = d1 + 1; d2 <= 6; ++d2) {
                    int yc = S.modL(ya + d2);
                    int cc = v7_edge_at[x][yc];
                    if (cc >= 0 && crits[ca].free_mask != crits[cb].free_mask &&
                        crits[cb].free_mask != crits[cc].free_mask && crits[ca].free_mask != crits[cc].free_mask) {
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

    if (nc >= 4) {
        for (int ci = 0; ci < nc; ++ci) {
            if (crits[ci].kind == 3) continue;
            for (int tid : S.edge_tri4e_by_ea[crits[ci].ei]) {
                const auto& t = S.tri4e[tid];
                int ca = ci, cb = ei_to_crit[t.eb], cd = ei_to_crit[t.ed];
                if (cb < 0 || cd < 0) continue;
                int verts[3] = {t.cab, t.cad, t.cbd};
                for (int vi = 0; vi < 3; ++vi) {
                    int v_sh = verts[vi];
                    if (st.cell[v_sh] != 0 || st.partner[v_sh] >= 0) continue;
                    u128 vm = (u128)1 << v_sh;
                    for (int ei0 : S.cell_edges[v_sh]) {
                        if (ei0 == t.ea || ei0 == t.eb || ei0 == t.ed) continue;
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
    if (run_vcf && res.lethal_raw1 == 0) res.vcf_win = check_both_vcfs_cyl(S, st);
    return res;
}

bool repair_cyl_dfs(const CylinderStrip& S, State& cur, int by, int radius, int depth_left, State& best_out, EvalScore& best_sc) {
    ConflictPair cands[12]; int n_cands = 0;
    EvalScore sc = eval_cyl(S, cur, by, false, 4, cands, &n_cands);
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
        if (!valid_coedge_pair_cyl(S, u, v)) continue;
        if (S.cdist(u / W, by) > radius || S.cdist(v / W, by) > radius) continue;
        cur.partner[u] = (int8_t)v; cur.partner[v] = (int8_t)u;
        if (repair_cyl_dfs(S, cur, by, radius, depth_left - 1, best_out, best_sc)) any_ok = true;
        cur.partner[u] = -1; cur.partner[v] = -1;
    }
    return any_ok;
}

bool repair_free_vcf_cyl(const CylinderStrip& S, State& cur, int by, int radius, State& out_st, EvalScore& out_sc) {
    ConflictPair cands[48]; int n_cands = 0;
    for (const auto& e : S.edges) {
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
        if (!dead && er <= 3 && b_cnt >= (e.len == 7 ? 2 : 1)) add_cover_cands(fm, cands, n_cands, 48);
    }
    EvalScore best_sc{9999,9999,9999,9999,9999,9999,9999,9999,9999,9999,9999,9999,999999,999999};
    bool solved = false;
    for (int i = 0; i < n_cands; ++i) {
        int u = cands[i].u, v = cands[i].v;
        if (cur.cell[u] != 0 || cur.cell[v] != 0 || cur.partner[u] >= 0 || cur.partner[v] >= 0) continue;
        if (!valid_coedge_pair_cyl(S, u, v)) continue;
        if (S.cdist(u / W, by) > radius || S.cdist(v / W, by) > radius) continue;
        cur.partner[u] = (int8_t)v; cur.partner[v] = (int8_t)u;
        State rep = cur;
        EvalScore rsc{9999,9999,9999,9999,9999,9999,9999,9999,9999,9999,9999,9999,999999,999999};
        if (repair_cyl_dfs(S, cur, by, radius, 1, rep, rsc)) {
            rsc.vcf_win = check_both_vcfs_cyl(S, rep);
            if ((rsc.vcf_win == 0 || rsc.vcf_win == 3) && rsc < best_sc) { best_sc = rsc; out_st = rep; solved = true; }
        }
        cur.partner[u] = -1; cur.partner[v] = -1;
    }
    if (solved) out_sc = best_sc;
    return solved;
}

inline void gc_true_zombie_pairs_cyl(const CylinderStrip& S, State& st) {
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

void lock_pairs_cyl(const CylinderStrip& S, State& cur, const int* loc_empty, int n_loc, int by, int radius, EvalScore& out_sc) {
    gc_true_zombie_pairs_cyl(S, cur);
    State best_feas = cur;
    EvalScore best_sc{9999,9999,9999,9999,9999,9999,9999,9999,9999,9999,9999,9999,999999,999999};
    if (!repair_cyl_dfs(S, cur, by, radius, 2, best_feas, best_sc)) {
        out_sc = eval_cyl(S, cur, by, false);
        return;
    }
    cur = best_feas;
    for (int step = 0; step < 2; ++step) {
        int free_loc[64], nf = 0;
        for (int i = 0; i < n_loc; ++i) {
            int c = loc_empty[i];
            if (cur.cell[c] == 0 && cur.partner[c] == -1) free_loc[nf++] = c;
        }
        State next_best = cur; EvalScore next_sc = best_sc; bool improved = false;
        for (int i = 0; i < nf; ++i) {
            int u = free_loc[i];
            for (int j = i + 1; j < nf; ++j) {
                int v = free_loc[j];
                if (!valid_coedge_pair_cyl(S, u, v)) continue;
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
                    if ((b_cnt >= 1 && er <= 2) || b_cnt >= ((e.len == 4) ? 2 : 3)) { covers_warm = true; break; }
                }
                if (!covers_warm) continue;
                cur.partner[u] = (int8_t)v; cur.partner[v] = (int8_t)u;
                State cand_rep = cur; EvalScore cand_sc = next_sc;
                if (repair_cyl_dfs(S, cur, by, radius, 1, cand_rep, cand_sc)) {
                    if (cand_sc < next_sc) { next_sc = cand_sc; next_best = cand_rep; improved = true; }
                }
                cur.partner[u] = -1; cur.partner[v] = -1;
            }
        }
        if (improved) { cur = next_best; best_sc = next_sc; } else break;
    }
    out_sc = best_sc;
}

inline bool black_won_cyl(const CylinderStrip& S, const State& st) {
    for (const auto& e : S.edges) {
        bool all_b = true;
        for (int i = 0; i < e.len; ++i) if (st.cell[e.cells[i]] != 1) { all_b = false; break; }
        if (all_b) return true;
    }
    return false;
}

bool white_respond_cyl(const CylinderStrip& S, State& st, int b, int radius = 6) {
    st.cell[b] = 1;
    if (black_won_cyl(S, st)) return false;
    int by = b / W;

    if (st.partner[b] >= 0) {
        int w = st.partner[b];
        State auto_st = st;
        auto_st.partner[b] = -1; auto_st.partner[w] = -1; auto_st.cell[w] = 2;
        int ret_emp[64], n_ret = 0;
        for (int c = 0; c < S.N; ++c) if (auto_st.cell[c] == 0 && S.cdist(c / W, by) <= radius) ret_emp[n_ret++] = c;
        State base_auto = auto_st;
        gc_true_zombie_pairs_cyl(S, base_auto);
        EvalScore asc;
        lock_pairs_cyl(S, auto_st, ret_emp, n_ret, by, radius, asc);
        asc.vcf_win = check_both_vcfs_cyl(S, auto_st);
        if (asc.vcf_win == 1 || asc.vcf_win == 2) {
            State fx = auto_st;
            if (repair_free_vcf_cyl(S, auto_st, by, radius, fx, asc)) auto_st = fx;
            else if (repair_free_vcf_cyl(S, base_auto, by, radius, fx, asc)) auto_st = fx;
        }
        if (asc.is_free_clean()) { st = auto_st; return true; }
        int pb = st.partner[b]; st.partner[b] = -1; st.partner[pb] = -1;
    }

    int all_empty[64], n_all_emp = 0;
    for (int c = 0; c < S.N; ++c) if (st.cell[c] == 0 && S.cdist(c / W, by) <= radius) all_empty[n_all_emp++] = c;
    int loc_empty[64], n_loc = 0, forced_cell = -1;
    for (const auto& e : S.edges) {
        bool dead = false; int emp_c = -1, emp_cnt = 0;
        for (int k = 0; k < e.len; ++k) {
            int c = e.cells[k];
            if (st.cell[c] == 2) { dead = true; break; }
            if (st.cell[c] == 0) { emp_c = c; if (++emp_cnt > 1) break; }
        }
        if (!dead && emp_cnt == 1) {
            if (forced_cell == -1) forced_cell = emp_c;
            else if (forced_cell != emp_c) {
                if (st.partner[forced_cell] >= 0) { int pw = st.partner[forced_cell]; st.partner[forced_cell] = -1; st.partner[pw] = -1; }
                st.cell[forced_cell] = 2; return true;
            }
        }
    }
    if (forced_cell >= 0) loc_empty[n_loc++] = forced_cell;
    else for (int c = 0; c < S.N; ++c) if (st.cell[c] == 0 && S.cdist(c / W, by) <= radius) loc_empty[n_loc++] = c;

    if (n_loc == 0) {
        for (int c = 0; c < S.N; ++c) if (st.cell[c] == 0) { st.cell[c] = 2; return true; }
        return true;
    }

    State best_st = st;
    EvalScore best_sc{9999,9999,9999,9999,9999,9999,9999,9999,9999,9999,9999,9999,999999,999999};
    for (int i = 0; i < n_loc; ++i) {
        int w = loc_empty[i]; State cur = st;
        if (cur.partner[w] >= 0) { int pw = cur.partner[w]; cur.partner[w] = -1; cur.partner[pw] = -1; }
        cur.cell[w] = 2;
        State base_cur = cur;
        gc_true_zombie_pairs_cyl(S, base_cur);
        EvalScore sc; lock_pairs_cyl(S, cur, all_empty, n_all_emp, by, radius, sc); sc.vcf_win = 0;
        if (!(sc < best_sc)) continue;
        if (sc.lethal_raw1 == 0) {
            sc.vcf_win = check_both_vcfs_cyl(S, cur);
            if (sc.vcf_win == 1 || sc.vcf_win == 2) {
                State fx = cur;
                if (repair_free_vcf_cyl(S, cur, by, radius, fx, sc)) cur = fx;
                else if (repair_free_vcf_cyl(S, base_cur, by, radius, fx, sc)) cur = fx;
            }
        }
        if (sc < best_sc) { best_sc = sc; best_st = cur; }
    }
    if (!best_sc.is_free_clean()) {
        int all_loc[64], n_all = 0;
        for (int c = 0; c < S.N; ++c) if (st.cell[c] == 0 && S.cdist(c / W, by) <= radius) all_loc[n_all++] = c;
        for (int i = 0; i < n_all; ++i) {
            int pu = all_loc[i], pv = st.partner[pu];
            if (pv > pu) {
                for (int j = 0; j < n_loc; ++j) {
                    int w = loc_empty[j]; State cur = st;
                    cur.partner[pu] = -1; cur.partner[pv] = -1;
                    if (cur.partner[w] >= 0) { int pw = cur.partner[w]; cur.partner[w] = -1; cur.partner[pw] = -1; }
                    cur.cell[w] = 2;
                    EvalScore sc; lock_pairs_cyl(S, cur, all_loc, n_all, by, radius, sc); sc.vcf_win = 0;
                    if (!(sc < best_sc)) continue;
                    if (sc.lethal_raw1 == 0) {
                        sc.vcf_win = check_both_vcfs_cyl(S, cur);
                        if ((sc.vcf_win == 1 || sc.vcf_win == 2) && best_sc.vcf_win > 0) {
                            State fx = cur;
                            if (repair_free_vcf_cyl(S, cur, by, radius, fx, sc)) cur = fx;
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

struct Zobrist {
    uint64_t h1_cell[128][3], h2_cell[128][3], h1_pair[128][128], h2_pair[128][128];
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
    // Canonicalize under all L cylindrical shifts x 2 horizontal mirrors x 2 vertical mirrors (4*L symmetries!)
    std::pair<uint64_t, uint64_t> canonical_hash(const CylinderStrip& S, const State& st) const {
        uint64_t best_a = ~0ULL, best_b = ~0ULL;
        for (int sh = 0; sh < S.L; ++sh) {
            for (int mir = 0; mir < 4; ++mir) {
                auto map_c = [&](int c) {
                    int x = c % W, y = c / W;
                    if (mir & 1) x = 3 - x;
                    if (mir & 2) y = -y;
                    y = S.modL(y + sh);
                    return y * W + x;
                };
                uint64_t a = 0, b = 0;
                for (int c = 0; c < S.N; ++c) {
                    int mc = map_c(c);
                    if (st.cell[c]) { a ^= h1_cell[mc][st.cell[c]]; b ^= h2_cell[mc][st.cell[c]]; }
                    else if (st.partner[c] > c) {
                        int mp = map_c(st.partner[c]);
                        int u = std::min(mc, mp), v = std::max(mc, mp);
                        a ^= h1_pair[u][v]; b ^= h2_pair[u][v];
                    }
                }
                if (a == 0) a = 1;
                if (a < best_a || (a == best_a && b < best_b)) { best_a = a; best_b = b; }
            }
        }
        return {best_a, best_b};
    }
} ZOB;

struct SharedVisited {
    static constexpr size_t MASK = (1ULL << 21) - 1;
    std::vector<std::atomic<uint64_t>> k1, k2;
    SharedVisited() : k1(MASK + 1), k2(MASK + 1) {
        for (size_t i = 0; i <= MASK; ++i) { k1[i].store(0); k2[i].store(0); }
    }
    bool insert(uint64_t a, uint64_t b) {
        size_t idx = (a * 11400714819323198485ULL) & MASK;
        for (int probe = 0; probe < 8; ++probe) {
            size_t pos = (idx + probe) & MASK;
            uint64_t cur = k1[pos].load(std::memory_order_acquire);
            if (cur == a && k2[pos].load(std::memory_order_relaxed) == b) return false;
            if (cur == 0) {
                uint64_t exp = 0;
                if (k1[pos].compare_exchange_strong(exp, a, std::memory_order_acq_rel)) {
                    k2[pos].store(b, std::memory_order_release); return true;
                }
                if (exp == a && k2[pos].load(std::memory_order_relaxed) == b) return false;
            }
        }
        k2[idx].store(b, std::memory_order_relaxed);
        k1[idx].store(a, std::memory_order_release);
        return true;
    }
};

int compute_pn_cyl(const CylinderStrip& S, const State& st, int depth, int mode) {
    int best_e[4] = {99,99,99,99}, top_er[6] = {99,99,99,99,99,99}, live_near = 0, paired_cells = 0;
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
        int raw = e.len - b_cnt, er = raw - p_cnt;
        if (raw <= 1) return -100000;
        if (b_cnt >= 1) live_near++;
        if (raw < best_e[e.kind]) best_e[e.kind] = raw;
        int sc = raw * 3 + er * 2;
        for (int k = 0; k < 6; ++k) if (sc < top_er[k]) { for (int s = 5; s > k; --s) top_er[s] = top_er[s-1]; top_er[k] = sc; break; }
    }
    int sum6 = 0; for (int k = 0; k < 6; ++k) sum6 += top_er[k];
    if (mode == 0) return sum6 * 10 - live_near * 2 + depth * 3;
    if (mode == 1) return (best_e[0]+best_e[1]+best_e[2]+best_e[3]) * 25 + sum6 * 4 - live_near * 5 + depth * 2;
    return sum6 * 8 - paired_cells * 12 - live_near * 3 + depth * 4;
}

struct EnvelopeStats {
    std::atomic<int> max_psi31_all{0};
    std::atomic<int> max_psi31_pres0{0};
    std::atomic<int> max_psi31_minus_2pres{0};
    std::atomic<int> max_psi21_all{0};
    std::atomic<int> max_psi21_att{0};
    std::atomic<int> max_psi21_net{0};
    std::atomic<int> max_db_all{0};

    void record(const CylinderStrip& S, const State& st) {
        for (int k = 0; k < S.L; ++k) {
            int p_res = 0, b_in = 0, w_in = 0, p_st = 0;
            for (int dy = 0; dy < 7; ++dy) {
                int y = S.modL(k + dy);
                for (int x = 0; x < W; ++x) {
                    int c = y * W + x;
                    if (st.cell[c] == 1) b_in++;
                    else if (st.cell[c] == 2) w_in++;
                    else if (st.partner[c] >= 0) {
                        int p = st.partner[c];
                        if (!S.row_in_arc(p / W, k, 7)) p_st++;
                        else if (p > c) {
                            for (int ei : S.win_edges[k]) {
                                const auto& e = S.edges[ei];
                                bool hu = false, hv = false, hw = false, hb = false;
                                for (int i = 0; i < e.len; ++i) {
                                    int z = e.cells[i];
                                    if (z == c) hu = true;
                                    if (z == p) hv = true;
                                    if (st.cell[z] == 2) hw = true;
                                    if (st.cell[z] == 1) hb = true;
                                }
                                if (hu && hv && !hw && hb) { p_res++; break; }
                            }
                        }
                    }
                }
            }
            int f2 = 0, f3 = 0, f2_att = 0, f3_att = 0;
            for (int ei : S.win_edges[k]) {
                const auto& e = S.edges[ei];
                bool dead = false; int bc = 0, pc = 0;
                for (int i = 0; i < e.len; ++i) {
                    int z = e.cells[i];
                    if (st.cell[z] == 2) { dead = true; break; }
                    if (st.cell[z] == 1) bc++;
                    else if (st.partner[z] >= 0) {
                        int px = st.partner[z];
                        for (int m = 0; m < e.len; ++m) if (e.cells[m] == px) { dead = true; break; }
                        if (dead) break;
                        pc++;
                    }
                }
                if (dead) continue;
                int er = e.len - bc - pc;
                if (er == 2) { f2++; if (bc >= 1) f2_att++; }
                else if (er == 3) { f3++; if (bc >= 1) f3_att++; }
            }
            int psi = 3 * f2 + f3;
            int net = psi - 2 * p_res;
            int psi21 = 2 * f2 + f3;
            int psi21_att = 2 * f2_att + f3_att;
            int net21 = psi21 - std::min(2, p_res);
            int db = b_in - w_in + p_st;
            auto upd = [](std::atomic<int>& a, int v) {
                int cur = a.load(std::memory_order_relaxed);
                while (v > cur && !a.compare_exchange_weak(cur, v, std::memory_order_relaxed)) {}
            };
            upd(max_psi31_all, psi);
            if (p_res == 0) upd(max_psi31_pres0, psi);
            upd(max_psi31_minus_2pres, net);
            upd(max_psi21_all, psi21);
            upd(max_psi21_att, psi21_att);
            upd(max_psi21_net, net21);
            upd(max_db_all, db);
        }
    }
};

struct SearchNode {
    int prio;
    State st;
    uint8_t depth;
    uint8_t path[40];
    bool operator>(const SearchNode& o) const { return prio > o.prio; }
};

int main(int argc, char** argv) {
    int L_arg = (argc > 1) ? std::clamp(std::atoi(argv[1]), 12, 30) : 24;
    uint64_t budget = (argc > 2) ? std::stoull(argv[2]) : 2000;
    int threads = (argc > 3) ? std::max(1, std::atoi(argv[3])) : 16;
    CylinderStrip S(L_arg);
    SharedVisited vis;
    EnvelopeStats env;
    auto t0 = std::chrono::steady_clock::now();

    std::vector<SearchNode> seeds;
    State root;
    for (int x0 : {0, 1}) {
        int b0 = x0;
        State s1 = root;
        if (!white_respond_cyl(S, s1, b0, 6)) { printf("LOSS Move 1!\n"); return 0; }
        env.record(S, s1);
        for (int b1 = 0; b1 < S.N; ++b1) {
            if (s1.cell[b1] != 0) continue;
            State s2 = s1;
            if (!white_respond_cyl(S, s2, b1, 6)) { printf("LOSS Move 2!\n"); return 0; }
            auto [h1, h2] = ZOB.canonical_hash(S, s2);
            if (vis.insert(h1, h2)) {
                env.record(S, s2);
                SearchNode nd; nd.st = s2; nd.depth = 2;
                nd.path[0] = (uint8_t)b0; nd.path[1] = (uint8_t)b1;
                nd.prio = compute_pn_cyl(S, s2, 2, (b0 + b1) % 3);
                seeds.push_back(nd);
            }
        }
    }

    std::atomic<uint64_t> expanded{0}, unique_states{seeds.size()};
    std::atomic<int> max_depth{2};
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
                nd.prio = compute_pn_cyl(S, nd.st, nd.depth, mode);
                pq.push(nd);
            }
            while (!pq.empty() && !win_found.load(std::memory_order_relaxed)) {
                if (expanded.load(std::memory_order_relaxed) >= budget) break;
                SearchNode cur = pq.top(); pq.pop();
                uint64_t ce = expanded.fetch_add(1, std::memory_order_relaxed) + 1;
                if (cur.depth > max_depth.load()) max_depth.store(cur.depth);
                env.record(S, cur.st);

                for (int b = 0; b < S.N; ++b) {
                    if (cur.st.cell[b] != 0) continue;
                    State nxt = cur.st;
                    if (!white_respond_cyl(S, nxt, b, 6)) {
                        std::lock_guard<std::mutex> lk(win_mtx);
                        if (!win_found.load()) {
                            win_found.store(true);
                            for (int k = 0; k < cur.depth; ++k) win_seq.push_back(cur.path[k]);
                            win_seq.push_back(b);
                        }
                        return;
                    }
                    if (cur.depth + 1 >= 44) continue;
                    auto [h1, h2] = ZOB.canonical_hash(S, nxt);
                    if (!vis.insert(h1, h2)) continue;
                    unique_states.fetch_add(1, std::memory_order_relaxed);
                    SearchNode ch; ch.st = nxt; ch.depth = cur.depth + 1;
                    std::memcpy(ch.path, cur.path, cur.depth);
                    ch.path[cur.depth] = (uint8_t)b;
                    ch.prio = compute_pn_cyl(S, nxt, ch.depth, (mode + ce) % 3);
                    if (pq.size() < 60000) pq.push(ch);
                }
            }
        });
    }
    for (auto& th : pool) th.join();
    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();

    if (win_found.load()) {
        printf("[CYLINDER Z4xZ%d] HOLE FOUND! len=%zu expanded=%llu unique_sym_orbits=%llu (%.2fs)\n  Moves:",
               S.L, win_seq.size(), (unsigned long long)expanded.load(), (unsigned long long)unique_states.load(), dt);
        for (int m : win_seq) printf(" (%d,%d)", m % W, m / W);
        printf("\n");
    } else {
        uint64_t sym_mult = (uint64_t)(4 * S.L);
        printf("[CYLINDER Z4xZ%d] 0 BLACK WINS! expanded=%llu, unique_canonical_orbits=%llu (x%llu = %llu raw cylindrical states!), max_black_moves=%d (%.2fs)\n",
               S.L, (unsigned long long)expanded.load(), (unsigned long long)unique_states.load(),
               (unsigned long long)sym_mult, (unsigned long long)unique_states.load() * sym_mult, max_depth.load(), dt);
    }
    printf("[REACHABLE ENVELOPE] max_Psi21_all=%d | max_Psi21_att(bc>=1)=%d | max_(Psi21 - min(2,Pres))=%d | max_Psi31_all=%d | max_Delta_bal=%d\n",
           env.max_psi21_all.load(), env.max_psi21_att.load(), env.max_psi21_net.load(), env.max_psi31_all.load(), env.max_db_all.load());
    return 0;
}
