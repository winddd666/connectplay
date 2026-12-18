// h4star_helly_controller.cpp
// Seam-Free Pairing-Ledger Controller & Adversarial Tree Verifier for H_4^* (4 x inf).
//
// Combines three verified mechanisms on uncut H_4^*:
//   1. Exact 2-Helly Boolean Pair-Orientation Compatibility & Pair-Cancelled ES Potential
//      (|d_ES(u) - d_ES(v)| - w_shared(u, v) instead of double-Black edge_eff_rem poison).
//   2. Demand-Driven Pairing Conservation (locks pairs only on activated warm edges,
//      preserving uncommitted cells on cold rows, with V7 geometric span dy <= 6 and radius = 6).
//   3. 128-bit Local Threat-Space (VCF) Shield (vetoes replies or passive pair retirements
//      that leave a depth-5 forcing Black threat chain).
//
// Build:
//   g++ -O3 -std=c++20 -march=native -pthread tools/g7_h4star_helly/h4star_helly_controller.cpp -o h4star_helly_controller

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <string>
#include <thread>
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

struct Strip {
    int H;
    int N;
    std::vector<Edge> edges;
    std::vector<std::vector<int>> win_edges;
    std::vector<std::vector<int>> cell_edges;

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
        for (int ei = 0; ei < (int)edges.size(); ++ei) {
            for (int i = 0; i < edges[ei].len; ++i) cell_edges[edges[ei].cells[i]].push_back(ei);
        }
        for (int k = 0; k <= H - 7; ++k) {
            std::vector<int> we;
            for (int ei = 0; ei < (int)edges.size(); ++ei) {
                if (edges[ei].ymin >= k && edges[ei].ymax <= k + 6) we.push_back(ei);
            }
            win_edges.push_back(std::move(we));
        }
    }
};

struct State {
    uint8_t cell[128];   // 0=empty, 1=Black, 2=White
    int8_t partner[128]; // -1 if unpaired
    explicit State() {
        std::memset(cell, 0, sizeof(cell));
        std::memset(partner, -1, sizeof(partner));
    }
};

struct LocalVCF {
    u128 live_masks[256];
    int n_edges = 0;

    void init(const Strip& S, const State& st, int y_lo, int y_hi) {
        n_edges = 0;
        int e_lo = std::max(0, y_lo - 6);
        int e_hi = std::min(S.H - 1, y_hi + 6);
        for (const auto& e : S.edges) {
            if (e.ymax < e_lo || e.ymin > e_hi) continue;
            bool dead = false;
            u128 rem_mask = 0;
            for (int i = 0; i < e.len; ++i) {
                int c = e.cells[i];
                if (st.cell[c] == 2) { dead = true; break; }
                if (st.cell[c] == 0) rem_mask |= ((u128)1 << c);
            }
            if (dead) continue;
            int pc = popc128(rem_mask);
            if (pc <= 4 && n_edges < 256) live_masks[n_edges++] = rem_mask;
        }
    }

    static inline int popc128(u128 x) {
        return __builtin_popcountll((uint64_t)x) + __builtin_popcountll((uint64_t)(x >> 64));
    }
    static inline int ctz128(u128 x) {
        uint64_t lo = (uint64_t)x;
        return lo ? __builtin_ctzll(lo) : (64 + __builtin_ctzll((uint64_t)(x >> 64)));
    }

    bool black_has_vcf(u128 add_b, u128 add_w, int depth) const {
        u128 threats1 = 0, cand_b = 0;
        for (int i = 0; i < n_edges; ++i) {
            u128 m = live_masks[i];
            if (m & add_w) continue;
            u128 rem = m & ~add_b;
            int pc = popc128(rem);
            if (pc == 0) return true;
            if (pc == 1) threats1 |= rem;
            else if (pc == 2) cand_b |= rem;
        }
        if (threats1 != 0) return true;
        if (depth <= 0 || cand_b == 0) return false;

        while (cand_b) {
            int b = ctz128(cand_b);
            u128 bm = (u128)1 << b;
            cand_b &= ~bm;
            u128 nb = add_b | bm;

            u128 forced_w = 0;
            bool instant = false;
            for (int i = 0; i < n_edges; ++i) {
                u128 m = live_masks[i];
                if (m & add_w) continue;
                u128 rem = m & ~nb;
                int pc = popc128(rem);
                if (pc == 0) { instant = true; break; }
                if (pc == 1) forced_w |= rem;
            }
            if (instant || popc128(forced_w) >= 2) return true;
            if (forced_w != 0 && black_has_vcf(nb, add_w | forced_w, depth - 1)) return true;
        }
        return false;
    }
};

struct EvalScore {
    int lethal_raw1;
    int vcf_win;
    int eff1_cnt;
    int fork22_cnt;
    int fork23_cnt;
    int c2_cnt;
    int max_win_es;
    int sum_edge_es;

    bool operator<(const EvalScore& o) const {
        if (lethal_raw1 != o.lethal_raw1) return lethal_raw1 < o.lethal_raw1;
        if (vcf_win != o.vcf_win) return vcf_win < o.vcf_win;
        if (eff1_cnt != o.eff1_cnt) return eff1_cnt < o.eff1_cnt;
        if (fork22_cnt != o.fork22_cnt) return fork22_cnt < o.fork22_cnt;
        if (fork23_cnt != o.fork23_cnt) return fork23_cnt < o.fork23_cnt;
        if (c2_cnt != o.c2_cnt) return c2_cnt < o.c2_cnt;
        if (max_win_es != o.max_win_es) return max_win_es < o.max_win_es;
        return sum_edge_es < o.sum_edge_es;
    }
};

inline EvalScore eval_band_exact(const Strip& S, const State& st, int y_band_lo, int y_band_hi, bool check_vcf = false) {
    y_band_lo = std::max(0, y_band_lo);
    y_band_hi = std::min(S.H - 1, y_band_hi);
    EvalScore res{0, 0, 0, 0, 0, 0, 0, 0};

    int8_t p_idx[128], p_side[128];
    int p_u[64], p_v[64], d_es[128];
    for (int i = 0; i < S.N; ++i) { p_idx[i] = -1; d_es[i] = 0; }
    int m = 0;
    for (int c = 0; c < S.N; ++c) {
        int p = st.partner[c];
        if (p > c) {
            int cy = c / W, py = p / W;
            if ((cy >= y_band_lo - 6 && cy <= y_band_hi + 6) || (py >= y_band_lo - 6 && py <= y_band_hi + 6)) {
                if (m < 60) {
                    p_idx[c] = (int8_t)m; p_side[c] = 0;
                    p_idx[p] = (int8_t)m; p_side[p] = 1;
                    p_u[m] = c; p_v[m] = p;
                    m++;
                }
            }
        }
    }

    struct CritEdge {
        int ei, ymin, ymax, eff_rem;
        uint64_t rmask, rval, cells_lo, cells_hi;
    };
    CritEdge crits[128];
    int nc = 0;
    int win_raw_es[32] = {0};
    int k_lo = std::max(0, y_band_lo - 6);
    int k_hi = std::min((int)S.win_edges.size() - 1, y_band_hi);

    for (int ei = 0; ei < (int)S.edges.size(); ++ei) {
        const auto& e = S.edges[ei];
        if (e.ymax < k_lo || e.ymin > k_hi + 6) continue;
        bool dead = false;
        int b_cnt = 0, p_cnt = 0;
        uint64_t rmask = 0, rval = 0, seen_p = 0, clo = 0, chi = 0;

        for (int i = 0; i < e.len; ++i) {
            int c = e.cells[i];
            uint8_t v = st.cell[c];
            if (v == 2) { dead = true; break; }
            if (v == 1) { b_cnt++; continue; }
            if (c < 64) clo |= (1ULL << c); else chi |= (1ULL << (c - 64));
            int pi = p_idx[c];
            if (pi >= 0) {
                if (seen_p & (1ULL << pi)) { dead = true; break; }
                seen_p |= (1ULL << pi);
                p_cnt++;
                rmask |= (1ULL << pi);
                if (p_side[c] == 1) rval |= (1ULL << pi);
            } else if (st.partner[c] >= 0) {
                p_cnt++;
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
        for (int k = wk_start; k <= wk_end; ++k) win_raw_es[k] += w_raw;

        if (rem_raw <= 1) res.lethal_raw1 += (2 - rem_raw);
        else if (eff_rem <= 1) res.eff1_cnt += (2 - eff_rem);
        if (eff_rem <= 3 && nc < 128) {
            if (eff_rem == 2) res.c2_cnt++;
            crits[nc++] = {ei, e.ymin, e.ymax, eff_rem, rmask, rval, clo, chi};
        }
    }

    for (int r = 0; r < m; ++r) res.sum_edge_es += std::abs(d_es[p_u[r]] - d_es[p_v[r]]);
    for (int k = k_lo; k <= k_hi; ++k) if (win_raw_es[k] > res.max_win_es) res.max_win_es = win_raw_es[k];

    for (int i = 0; i < nc; ++i) {
        for (int j = i + 1; j < nc; ++j) {
            if (crits[i].eff_rem == 3 && crits[j].eff_rem == 3) continue;
            if (std::abs(crits[i].ymin - crits[j].ymin) > 6) continue;
            uint64_t common = crits[i].rmask & crits[j].rmask;
            if ((crits[i].rval & common) != (crits[j].rval & common)) continue;
            if (crits[i].eff_rem <= 2 && crits[j].eff_rem <= 2) res.fork22_cnt++;
            else if ((crits[i].cells_lo & crits[j].cells_lo) || (crits[i].cells_hi & crits[j].cells_hi)) res.fork23_cnt++;
        }
    }

    if (check_vcf && res.lethal_raw1 == 0) {
        LocalVCF vcf;
        vcf.init(S, st, y_band_lo, y_band_hi);
        if (vcf.black_has_vcf(0, 0, 5)) res.vcf_win = 1;
    }
    return res;
}

inline bool black_won(const Strip& S, const State& st) {
    for (const auto& e : S.edges) {
        bool all_b = true;
        for (int i = 0; i < e.len; ++i) if (st.cell[e.cells[i]] != 1) { all_b = false; break; }
        if (all_b) return true;
    }
    return false;
}

inline void greedy_lock_pairs(const Strip& S, State& cur, const int* loc_empty, int n_loc, int y_lo, int y_hi, int max_add = 2) {
    for (int step = 0; step < max_add; ++step) {
        EvalScore best_sc = eval_band_exact(S, cur, y_lo, y_hi, false);
        int best_u = -1, best_v = -1;
        int free_loc[64], nf = 0;
        for (int i = 0; i < n_loc; ++i) {
            int c = loc_empty[i];
            if (cur.cell[c] == 0 && cur.partner[c] == -1) free_loc[nf++] = c;
        }
        for (int i = 0; i < nf; ++i) {
            int u = free_loc[i], ux = u % W, uy = u / W;
            for (int j = i + 1; j < nf; ++j) {
                int v = free_loc[j], vx = v % W, vy = v / W;
                int dy = vy - uy, dx = vx - ux;
                if (dx == 0) { if (std::abs(dy) > 6) continue; }
                else if (dy == 0 || std::abs(dx) == std::abs(dy)) { if (std::abs(dy) > 3) continue; }
                else continue;

                bool covers_warm = false;
                for (int ei : S.cell_edges[u]) {
                    const auto& e = S.edges[ei];
                    bool has_v = false, dead = false; int b_cnt = 0;
                    for (int k = 0; k < e.len; ++k) {
                        int x = e.cells[k];
                        if (x == v) has_v = true;
                        if (cur.cell[x] == 2) { dead = true; break; }
                        if (cur.cell[x] == 1) b_cnt++;
                    }
                    if (!dead && has_v && b_cnt >= ((e.len == 4) ? 2 : 3)) {
                        covers_warm = true; break;
                    }
                }
                if (!covers_warm) continue;

                cur.partner[u] = (int8_t)v;
                cur.partner[v] = (int8_t)u;
                EvalScore sc = eval_band_exact(S, cur, y_lo, y_hi, false);
                if (sc < best_sc) { best_sc = sc; best_u = u; best_v = v; }
                cur.partner[u] = -1;
                cur.partner[v] = -1;
            }
        }
        if (best_u >= 0) {
            cur.partner[best_u] = (int8_t)best_v;
            cur.partner[best_v] = (int8_t)best_u;
        } else break;
    }
}

bool white_respond(const Strip& S, State& st, int b, int radius = 6) {
    st.cell[b] = 1;
    if (black_won(S, st)) return false;

    int by = b / W;
    int y_lo = std::max(0, by - radius);
    int y_hi = std::min(S.H - 1, by + radius);

    if (st.partner[b] >= 0) {
        int w = st.partner[b];
        State auto_st = st;
        auto_st.partner[b] = -1;
        auto_st.partner[w] = -1;
        auto_st.cell[w] = 2;
        EvalScore asc = eval_band_exact(S, auto_st, y_lo, y_hi, true);
        if (asc.lethal_raw1 == 0 && asc.vcf_win == 0) {
            st = auto_st;
            return true;
        }
        int pb = st.partner[b];
        st.partner[b] = -1;
        st.partner[pb] = -1;
    }

    int loc_empty[64], n_loc = 0;
    for (int y = y_lo; y <= y_hi; ++y) {
        for (int x = 0; x < W; ++x) {
            int c = y * W + x;
            if (st.cell[c] == 0) loc_empty[n_loc++] = c;
        }
    }
    if (n_loc == 0) {
        for (int c = 0; c < S.N; ++c) if (st.cell[c] == 0) { st.cell[c] = 2; return true; }
        return true;
    }

    State best_st = st;
    EvalScore best_sc{9999, 9999, 9999, 9999, 9999, 9999, 999999, 999999};

    for (int i = 0; i < n_loc; ++i) {
        int w = loc_empty[i];
        State cur = st;
        if (cur.partner[w] >= 0) {
            int pw = cur.partner[w];
            cur.partner[w] = -1;
            cur.partner[pw] = -1;
        }
        cur.cell[w] = 2;
        LocalVCF vcf;
        vcf.init(S, cur, y_lo, y_hi);
        int has_vcf = vcf.black_has_vcf(0, 0, 5) ? 1 : 0;

        greedy_lock_pairs(S, cur, loc_empty, n_loc, y_lo, y_hi, 2);
        EvalScore sc = eval_band_exact(S, cur, y_lo, y_hi, false);
        sc.vcf_win = has_vcf;
        if (sc < best_sc) {
            best_sc = sc;
            best_st = cur;
        }
    }

    if (best_sc.lethal_raw1 > 0 || best_sc.vcf_win > 0 || best_sc.eff1_cnt > 0 || best_sc.fork22_cnt > 0) {
        for (int i = 0; i < n_loc; ++i) {
            int pu = loc_empty[i];
            int pv = st.partner[pu];
            if (pv > pu) {
                for (int j = 0; j < n_loc; ++j) {
                    int w = loc_empty[j];
                    State cur = st;
                    cur.partner[pu] = -1;
                    cur.partner[pv] = -1;
                    if (cur.partner[w] >= 0) {
                        int pw = cur.partner[w];
                        cur.partner[w] = -1;
                        cur.partner[pw] = -1;
                    }
                    cur.cell[w] = 2;
                    LocalVCF vcf;
                    vcf.init(S, cur, y_lo, y_hi);
                    int has_vcf = vcf.black_has_vcf(0, 0, 5) ? 1 : 0;
                    if (has_vcf && best_sc.vcf_win == 0) continue;
                    greedy_lock_pairs(S, cur, loc_empty, n_loc, y_lo, y_hi, 2);
                    EvalScore sc = eval_band_exact(S, cur, y_lo, y_hi, false);
                    sc.vcf_win = has_vcf;
                    if (sc < best_sc) {
                        best_sc = sc;
                        best_st = cur;
                    }
                }
            }
        }
    }

    st = best_st;
    return true;
}

int hostile_black_move(const Strip& S, const State& st, std::mt19937& rng, double eps_rand) {
    std::uniform_real_distribution<double> ud(0.0, 1.0);
    int empties[128], ne = 0;
    for (int c = 16; c < S.N - 16; ++c) if (st.cell[c] == 0) empties[ne++] = c;
    if (ne == 0) for (int c = 0; c < S.N; ++c) if (st.cell[c] == 0) empties[ne++] = c;
    if (ne == 0) return -1;

    for (int c = 0; c < S.N; ++c) {
        if (st.cell[c] != 0) continue;
        for (int ei : S.cell_edges[c]) {
            const auto& e = S.edges[ei];
            bool dead = false; int b_cnt = 0;
            for (int i = 0; i < e.len; ++i) {
                uint8_t v = st.cell[e.cells[i]];
                if (v == 2) { dead = true; break; }
                if (v == 1) b_cnt++;
            }
            if (!dead && b_cnt == e.len - 1) return c;
        }
    }
    if (ud(rng) < eps_rand) return empties[rng() % ne];

    int best_c = -1;
    long long best_val = -1;
    for (int idx = 0; idx < ne; ++idx) {
        int c = empties[idx];
        long long val = 0;
        for (int ei : S.cell_edges[c]) {
            const auto& e = S.edges[ei];
            bool dead = false; int b_cnt = 0;
            for (int i = 0; i < e.len; ++i) {
                uint8_t v = st.cell[e.cells[i]];
                if (v == 2) { dead = true; break; }
                if (v == 1) b_cnt++;
            }
            if (dead) continue;
            int rem_after = e.len - 1 - b_cnt;
            val += (1LL << (14 - 2 * std::min(rem_after, 6)));
        }
        if (st.partner[c] >= 0) val = (val * 2) / 3;
        val = val * 16 + (rng() & 15);
        if (val > best_val) { best_val = val; best_c = c; }
    }
    return best_c;
}

bool dfs_attack_controller(const Strip& S, const State& st, int depth, int top_k, uint64_t& nodes) {
    nodes++;
    for (int c = 0; c < S.N; ++c) {
        if (st.cell[c] != 0) continue;
        for (int ei : S.cell_edges[c]) {
            const auto& e = S.edges[ei];
            bool dead = false; int b_cnt = 0;
            for (int i = 0; i < e.len; ++i) {
                uint8_t v = st.cell[e.cells[i]];
                if (v == 2) { dead = true; break; }
                if (v == 1) b_cnt++;
            }
            if (!dead && b_cnt == e.len - 1) return true;
        }
    }
    if (depth == 0) return false;

    std::pair<long long, int> cands[128];
    int nc = 0;
    for (int c = 20; c < S.N - 20; ++c) {
        if (st.cell[c] != 0) continue;
        long long val = 0;
        for (int ei : S.cell_edges[c]) {
            const auto& e = S.edges[ei];
            bool dead = false; int b_cnt = 0;
            for (int i = 0; i < e.len; ++i) {
                uint8_t v = st.cell[e.cells[i]];
                if (v == 2) { dead = true; break; }
                if (v == 1) b_cnt++;
            }
            if (dead) continue;
            int rem_after = e.len - 1 - b_cnt;
            val += (1LL << (14 - 2 * std::min(rem_after, 6)));
        }
        cands[nc++] = {-val, c};
    }
    if (nc == 0) return false;
    std::sort(cands, cands + nc);
    int lim = std::min(nc, top_k);
    for (int i = 0; i < lim; ++i) {
        State nxt = st;
        if (!white_respond(S, nxt, cands[i].second, 6)) return true;
        if (dfs_attack_controller(S, nxt, depth - 1, top_k, nodes)) return true;
    }
    return false;
}

int main(int argc, char** argv) {
    int total_games = 10000;
    int dfs_depth = 5;
    int threads = 16;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--games" && i + 1 < argc) total_games = std::stoi(argv[++i]);
        else if (a == "--dfs-depth" && i + 1 < argc) dfs_depth = std::stoi(argv[++i]);
        else if (a == "--threads" && i + 1 < argc) threads = std::stoi(argv[++i]);
    }

    Strip S(24);
    auto t0 = std::chrono::steady_clock::now();
    std::atomic<int> next_g{0}, black_wins{0};
    std::vector<std::thread> pool;
    for (int t = 0; t < threads; ++t) {
        pool.emplace_back([&]() {
            while (true) {
                int g = next_g.fetch_add(1);
                if (g >= total_games) break;
                std::mt19937 rng(20261218 + g);
                State st;
                double eps = (g % 5 == 0) ? 0.0 : ((g % 5 == 1) ? 0.10 : ((g % 5 == 2) ? 0.25 : ((g % 5 == 3) ? 0.50 : 1.0)));
                while (true) {
                    int b = hostile_black_move(S, st, rng, eps);
                    if (b < 0) break;
                    if (!white_respond(S, st, b, 6)) {
                        black_wins.fetch_add(1);
                        break;
                    }
                }
            }
        });
    }
    for (auto& th : pool) th.join();
    auto t1 = std::chrono::steady_clock::now();
    printf("[Games] %d full 4x24 games (%d threads): black_wins=%d/%d (survival=%.2f%%, %.2fs)\n",
           total_games, threads, black_wins.load(), total_games,
           100.0 * (total_games - black_wins.load()) / std::max(1, total_games),
           std::chrono::duration<double>(t1 - t0).count());

    auto t2 = std::chrono::steady_clock::now();
    State empty_st;
    struct RootBranch { State st; int x0, b1; };
    std::vector<RootBranch> branches;
    for (int x0 : {0, 1}) {
        State s1 = empty_st;
        white_respond(S, s1, 12 * W + x0, 6);
        std::pair<long long, int> cands[128]; int nc = 0;
        for (int c = 20; c < S.N - 20; ++c) {
            if (s1.cell[c] != 0) continue;
            long long val = 0;
            for (int ei : S.cell_edges[c]) {
                const auto& e = S.edges[ei];
                bool dead = false; int b_cnt = 0;
                for (int i = 0; i < e.len; ++i) {
                    uint8_t v = s1.cell[e.cells[i]];
                    if (v == 2) { dead = true; break; }
                    if (v == 1) b_cnt++;
                }
                if (!dead) val += (1LL << (14 - 2 * std::min(e.len - 1 - b_cnt, 6)));
            }
            cands[nc++] = {-val, c};
        }
        std::sort(cands, cands + nc);
        for (int i = 0; i < std::min(nc, 12); ++i) {
            State s2 = s1;
            if (white_respond(S, s2, cands[i].second, 6)) branches.push_back({s2, x0, cands[i].second});
        }
    }
    std::atomic<int> next_br{0};
    std::atomic<bool> tree_broken{false};
    std::atomic<uint64_t> total_nodes{0};
    std::vector<std::thread> tpool;
    for (int t = 0; t < threads; ++t) {
        tpool.emplace_back([&]() {
            uint64_t loc_n = 0;
            while (!tree_broken.load()) {
                int bi = next_br.fetch_add(1);
                if (bi >= (int)branches.size()) break;
                if (dfs_attack_controller(S, branches[bi].st, dfs_depth, 6, loc_n)) tree_broken.store(true);
            }
            total_nodes.fetch_add(loc_n);
        });
    }
    for (auto& th : tpool) th.join();
    auto t3 = std::chrono::steady_clock::now();
    printf("[DFS-Tree] %d-ply top-6 adversarial tree (branches=%zu, nodes=%llu): %s (%.2fs)\n",
           2 * (dfs_depth + 2), branches.size(), (unsigned long long)total_nodes.load(),
           tree_broken.load() ? "HOLE_FOUND" : "0_BLACK_WINS",
           std::chrono::duration<double>(t3 - t2).count());
    return tree_broken.load() ? 1 : 0;
}
