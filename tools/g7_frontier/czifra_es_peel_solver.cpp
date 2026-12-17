// Track 48: Czifra-2021 + PavingOracle + Exact ES + Hybrid Leaf + Subregion Peeling Solver
// 100% mathematically lossless hypergraph reductions:
//   1. Exact 128-bit integer Erdős-Selfridge leaves (ES < 1/2 before Black, ES < 1 before White)
//   2. Lemma 3A: Strict-shrinking HYBRID_LEAF (disjoint pairs P + exact ES < 1/2 on each component of
//      rem = {e \ V(P) : e not covered by P}), via both PavingOracle(budget=0) and ES-descent greedy pairing
//   3. Lemma 3B: SUBREGION_PEEL (arbitrary subregion U \subsetneq V where H|_U^abs is White-winning via
//      exact ES < 1/2 or local Hybrid Pairing+ES; full absorption E_pass = empty is exact iff,
//      optional selective absorption E_pass != empty is 100% sound with safe fallback)
//   4. Mutual-domination partial pairing + Eager 2-line + Theorem IV.1/IV.2/IV.3 + White vertex domination
// Single-threaded, bounded memory, up to 64 cells (uint64_t bitmask).

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

using u64 = uint64_t;
using u128 = unsigned __int128;

static constexpr u128 ES_HALF = ((u128)1) << 63;
static constexpr u128 ES_ONE  = ((u128)1) << 64;

struct EdgeList {
    std::vector<u64> e;
    bool operator==(const EdgeList& o) const { return e == o.e; }
};

struct EdgeListHash {
    size_t operator()(const EdgeList& el) const noexcept {
        u64 h = 1469598103934665603ULL ^ el.e.size();
        for (u64 x : el.e) {
            h ^= x + 0x9e3779b97f4a7c15ULL + (h << 6) + (h >> 2);
        }
        return static_cast<size_t>(h);
    }
};

static inline int popc(u64 x) { return __builtin_popcountll(x); }
static inline int ctz(u64 x) { return __builtin_ctzll(x); }

static inline u128 es_term(int c) {
    return ((u128)1) << (64 - c);
}

// Exact 128-bit integer check: all |e| >= 2 and sum 2^{-|e|} < 1/2
static inline bool es_safe_before_black(const std::vector<u64>& edges) {
    u128 total = 0;
    for (u64 e : edges) {
        int c = popc(e);
        if (c <= 1) return false;
        total += es_term(c);
        if (total >= ES_HALF) return false;
    }
    return true;
}

// Exact 128-bit integer check: all |e| >= 1 and sum 2^{-|e|} < 1
static inline bool es_safe_before_white(const std::vector<u64>& edges) {
    u128 total = 0;
    for (u64 e : edges) {
        int c = popc(e);
        if (c == 0) return false;
        total += es_term(c);
        if (total >= ES_ONE) return false;
    }
    return true;
}

// Reduce to minimal antichain; returns false if any edge has popc <= 1.
bool reduce_antichain(std::vector<u64>& edges) {
    if (edges.empty()) return true;
    std::sort(edges.begin(), edges.end(), [](u64 a, u64 b) {
        int pa = popc(a), pb = popc(b);
        if (pa != pb) return pa < pb;
        return a < b;
    });
    edges.erase(std::unique(edges.begin(), edges.end()), edges.end());
    if (popc(edges[0]) <= 1) return false;
    std::vector<u64> out;
    out.reserve(edges.size());
    for (u64 x : edges) {
        bool sup = false;
        for (u64 y : out) {
            if ((x & y) == y) {
                sup = true;
                break;
            }
        }
        if (!sup) out.push_back(x);
    }
    edges.swap(out);
    return true;
}

// Split edges into vertex-disjoint connected components
std::vector<std::vector<u64>> split_components(const std::vector<u64>& edges) {
    std::vector<std::vector<u64>> comps;
    int m = (int)edges.size();
    if (m <= 1) {
        if (m == 1) comps.push_back(edges);
        return comps;
    }
    std::vector<uint8_t> vis(m, 0);
    for (int i = 0; i < m; ++i) {
        if (vis[i]) continue;
        std::vector<u64> comp;
        u64 mask = edges[i];
        vis[i] = 1;
        comp.push_back(edges[i]);
        bool grew = true;
        while (grew) {
            grew = false;
            for (int j = 0; j < m; ++j) {
                if (!vis[j] && (edges[j] & mask)) {
                    vis[j] = 1;
                    mask |= edges[j];
                    comp.push_back(edges[j]);
                    grew = true;
                }
            }
        }
        std::sort(comp.begin(), comp.end(), [](u64 a, u64 b) {
            int pa = popc(a), pb = popc(b);
            if (pa != pb) return pa < pb;
            return a < b;
        });
        comps.push_back(std::move(comp));
    }
    return comps;
}

// Check if every connected component of edges satisfies exact ES < 1/2
static bool all_comps_es_safe(const std::vector<u64>& edges) {
    if (edges.empty()) return true;
    if (es_safe_before_black(edges)) return true;
    auto comps = split_components(edges);
    if (comps.size() <= 1) return false;
    for (const auto& c : comps) {
        if (!es_safe_before_black(c)) return false;
    }
    return true;
}

// ---------------- Greedy ES-descent Hybrid Leaf Finder (Lemma 3A) ----------------
// Finds disjoint pairs P such that rem = {e \ V(P) : e not containing any p in P}
// has all edges |e'| >= 2 and every connected component of reduce_antichain(rem) has ES < 1/2.
bool find_greedy_hybrid_leaf(const std::vector<u64>& init_edges,
                             std::vector<std::pair<int, int>>& out_pairs,
                             int max_pairs = 12) {
    std::vector<u64> cur = init_edges;
    if (!reduce_antichain(cur)) return false;
    if (all_comps_es_safe(cur)) {
        out_pairs.clear();
        return true;
    }
    out_pairs.clear();

    for (int step = 0; step < max_pairs && !cur.empty(); ++step) {
        // First handle any forced 2-lines (if two 2-lines overlap, impossible!)
        u64 s2_used = 0;
        std::vector<u64> s2_list;
        bool s2_bad = false;
        for (u64 e : cur) {
            if (popc(e) > 2) break;
            if (e & s2_used) { s2_bad = true; break; }
            s2_used |= e;
            s2_list.push_back(e);
        }
        if (s2_bad) return false;

        if (!s2_list.empty()) {
            for (u64 pm : s2_list) {
                int u = ctz(pm);
                int v = ctz(pm & (pm - 1));
                out_pairs.emplace_back(u, v);
            }
            std::vector<u64> nxt;
            nxt.reserve(cur.size());
            for (u64 e : cur) {
                bool cov = false;
                for (u64 pm : s2_list) {
                    if ((e & pm) == pm) { cov = true; break; }
                }
                if (cov) continue;
                u64 rem = e & ~s2_used;
                if (popc(rem) < 2) return false;
                nxt.push_back(rem);
            }
            if (!reduce_antichain(nxt)) return false;
            cur.swap(nxt);
            if (cur.empty() || all_comps_es_safe(cur)) return true;
            continue;
        }

        // Collect candidate vertex pairs that co-occur in at least one edge
        // Compute net ES reduction: gain = sum_{pm <= e} 2^{-|e|} - sum_{|e & pm|==1} (2^{-(|e|-1)} - 2^{-|e|})
        // Note: 2^{-(|e|-1)} - 2^{-|e|} = 2^{-|e|}!
        // So net ES change = sum_{pm <= e} 2^{-|e|} - sum_{|e & pm|==1} 2^{-|e|}!
        // (Amazingly clean identity!)
        u64 uni = 0;
        for (u64 e : cur) uni |= e;
        int verts[64], nv = 0;
        for (u64 t = uni; t; t &= t - 1) verts[nv++] = ctz(t);
        if (nv < 2) return false;

        // Track co-occurrence bitmask per vertex
        u64 co[64] = {0};
        for (u64 e : cur) {
            for (u64 t = e; t; t &= t - 1) {
                co[ctz(t)] |= e;
            }
        }

        int best_u = -1, best_v = -1;
        __int128 best_gain = 0; // require strictly positive ES reduction
        int best_cov = -1;

        for (int i = 0; i < nv; ++i) {
            int u = verts[i];
            u64 um = 1ULL << u;
            u64 nbrs = co[u] & ~((um << 1) - 1); // only v > u
            for (u64 t = nbrs; t; t &= t - 1) {
                int v = ctz(t);
                u64 pm = um | (1ULL << v);
                __int128 gain = 0;
                int cov = 0;
                bool ok = true;
                for (u64 e : cur) {
                    u64 h = e & pm;
                    if (!h) continue;
                    int c = popc(e);
                    if (h == pm) {
                        gain += (__int128)es_term(c);
                        cov++;
                    } else {
                        if (c <= 2) { ok = false; break; }
                        gain -= (__int128)es_term(c);
                    }
                }
                if (!ok) continue;
                if (gain > best_gain || (gain == best_gain && gain > 0 && cov > best_cov)) {
                    best_gain = gain;
                    best_cov = cov;
                    best_u = u;
                    best_v = v;
                }
            }
        }

        if (best_u < 0) return false;
        u64 pm = (1ULL << best_u) | (1ULL << best_v);
        out_pairs.emplace_back(best_u, best_v);

        std::vector<u64> nxt;
        nxt.reserve(cur.size());
        for (u64 e : cur) {
            if ((e & pm) == pm) continue;
            u64 rem = e & ~pm;
            if (popc(rem) < 2) return false;
            nxt.push_back(rem);
        }
        if (!reduce_antichain(nxt)) return false;
        cur.swap(nxt);
        if (cur.empty() || all_comps_es_safe(cur)) return true;
    }
    return false;
}

// ---------------- PavingOracle + Hybrid Leaf + kappa(P) ----------------
struct PavingResult {
    bool ok = false;
    bool used_es = false;
    u64 whites = 0;
    std::vector<std::pair<int, int>> pairs;
};

struct PavingOracle {
    uint64_t calls = 0;
    uint64_t bb_nodes = 0;
    uint64_t node_cap = 200000;
    bool enable_hybrid_es_b0 = true;

    bool dfs(const std::vector<u64>& edges, u64 avail, u64 allow_white, int budget,
             u64& out_whites, std::vector<std::pair<int, int>>& out_pairs,
             bool& used_es, bool& aborted) {
        if (node_cap && ++bb_nodes > node_cap) {
            aborted = true;
            return false;
        }
        if (edges.empty()) return true;

        std::vector<u64> cur = edges;
        u64 cur_avail = avail;
        u64 cur_whites = 0;
        std::vector<std::pair<int, int>> cur_pairs;

        while (!cur.empty()) {
            bool changed = false;
            u64 forced_w = 0;

            for (u64 e : cur) {
                u64 em = e & cur_avail;
                int c = popc(em);
                if (c == 0) return false;
                if (c == 1) {
                    if (!(em & allow_white)) return false;
                    forced_w |= em;
                }
            }
            if (forced_w) {
                int fw = popc(forced_w);
                if (fw > budget) return false;
                budget -= fw;
                cur_whites |= forced_w;
                cur_avail &= ~forced_w;
                std::vector<u64> nxt;
                nxt.reserve(cur.size());
                for (u64 e : cur) {
                    if (e & forced_w) continue;
                    u64 em = e & cur_avail;
                    if (!em) return false;
                    nxt.push_back(em);
                }
                cur.swap(nxt);
                changed = true;
                continue;
            }

            // Private-pair reduction
            u64 seen1 = 0, seen2 = 0;
            for (u64 e : cur) {
                u64 em = e & cur_avail;
                seen2 |= (seen1 & em);
                seen1 |= em;
            }
            u64 unique_v = seen1 & ~seen2;
            if (unique_v) {
                u64 used_p = 0;
                std::vector<u64> nxt;
                nxt.reserve(cur.size());
                for (u64 e : cur) {
                    u64 em = e & cur_avail;
                    u64 priv = em & unique_v & ~used_p;
                    if (popc(priv) >= 2) {
                        int u = ctz(priv);
                        priv &= priv - 1;
                        int v = ctz(priv);
                        u64 pm = (1ULL << u) | (1ULL << v);
                        used_p |= pm;
                        cur_pairs.emplace_back(u, v);
                        changed = true;
                    } else {
                        nxt.push_back(em);
                    }
                }
                if (changed) {
                    cur_avail &= ~used_p;
                    cur.swap(nxt);
                    continue;
                }
            }

            // Forced size-2 pairing when budget == 0
            if (budget == 0) {
                std::vector<u64> s2;
                for (u64 e : cur) {
                    u64 em = e & cur_avail;
                    if (popc(em) == 2) s2.push_back(em);
                }
                if (!s2.empty()) {
                    std::sort(s2.begin(), s2.end());
                    s2.erase(std::unique(s2.begin(), s2.end()), s2.end());
                    u64 pu = 0;
                    for (u64 em : s2) {
                        if (em & pu) return false;
                        pu |= em;
                        int u = ctz(em);
                        int v = ctz(em & (em - 1));
                        cur_pairs.emplace_back(u, v);
                    }
                    cur_avail &= ~pu;
                    std::vector<u64> nxt;
                    nxt.reserve(cur.size());
                    for (u64 e : cur) {
                        bool covered = false;
                        for (u64 em : s2) {
                            if ((e & em) == em) { covered = true; break; }
                        }
                        if (covered) continue;
                        u64 rem = e & cur_avail;
                        if (popc(rem) < 2) return false;
                        nxt.push_back(rem);
                    }
                    cur.swap(nxt);
                    changed = true;
                    continue;
                }
            }
            if (!changed) break;
        }

        if (cur.empty()) {
            out_whites |= cur_whites;
            out_pairs.insert(out_pairs.end(), cur_pairs.begin(), cur_pairs.end());
            return true;
        }

        // Antichain dedup
        std::sort(cur.begin(), cur.end(), [](u64 a, u64 b) {
            int pa = popc(a), pb = popc(b);
            if (pa != pb) return pa < pb;
            return a < b;
        });
        cur.erase(std::unique(cur.begin(), cur.end()), cur.end());
        {
            std::vector<u64> min_cur;
            min_cur.reserve(cur.size());
            for (u64 x : cur) {
                bool sup = false;
                for (u64 y : min_cur) {
                    if ((x & y) == y) { sup = true; break; }
                }
                if (!sup) min_cur.push_back(x);
            }
            cur.swap(min_cur);
        }

        // Lemma 3A: Hybrid Paving+ES Leaf cut (strictly at budget == 0!)
        if (enable_hybrid_es_b0 && budget == 0 && all_comps_es_safe(cur)) {
            used_es = true;
            out_whites |= cur_whites;
            out_pairs.insert(out_pairs.end(), cur_pairs.begin(), cur_pairs.end());
            return true;
        }

        // Connected-component split inside PavingOracle
        if (cur.size() >= 4) {
            auto comps = split_components(cur);
            if (comps.size() >= 2) {
                if (budget == 0) {
                    std::vector<std::pair<int, int>> all_p;
                    bool any_es = false;
                    for (const auto& c : comps) {
                        u64 sw = 0;
                        std::vector<std::pair<int, int>> sp;
                        bool ces = false;
                        if (!dfs(c, cur_avail, allow_white, 0, sw, sp, ces, aborted)) return false;
                        any_es = any_es || ces;
                        all_p.insert(all_p.end(), sp.begin(), sp.end());
                    }
                    if (any_es) used_es = true;
                    out_whites |= cur_whites;
                    out_pairs.insert(out_pairs.end(), cur_pairs.begin(), cur_pairs.end());
                    out_pairs.insert(out_pairs.end(), all_p.begin(), all_p.end());
                    return true;
                } else {
                    int rem_b = budget;
                    u64 sum_w = 0;
                    std::vector<std::pair<int, int>> all_p;
                    bool any_es = false;
                    for (const auto& c : comps) {
                        bool ok_c = false;
                        for (int k = 0; k <= rem_b; ++k) {
                            u64 sw = 0;
                            std::vector<std::pair<int, int>> sp;
                            bool ces = false;
                            if (dfs(c, cur_avail, allow_white, k, sw, sp, ces, aborted)) {
                                rem_b -= k;
                                sum_w |= sw;
                                any_es = any_es || ces;
                                all_p.insert(all_p.end(), sp.begin(), sp.end());
                                ok_c = true;
                                break;
                            }
                            if (aborted) return false;
                        }
                        if (!ok_c) return false;
                    }
                    if (any_es) used_es = true;
                    out_whites |= cur_whites | sum_w;
                    out_pairs.insert(out_pairs.end(), cur_pairs.begin(), cur_pairs.end());
                    out_pairs.insert(out_pairs.end(), all_p.begin(), all_p.end());
                    return true;
                }
            }
        }

        if (budget > 0) {
            int deg2[64] = {0};
            int max_d2 = 0, max_v2 = -1;
            for (u64 e : cur) {
                if (popc(e) != 2) break;
                int u = ctz(e);
                int v = ctz(e & (e - 1));
                if (++deg2[u] > max_d2) { max_d2 = deg2[u]; max_v2 = u; }
                if (++deg2[v] > max_d2) { max_d2 = deg2[v]; max_v2 = v; }
            }
            if (max_d2 >= 2) {
                u64 vm = 1ULL << max_v2;
                for (size_t i = 0; i < cur.size(); ++i) {
                    if (popc(cur[i]) == 2 && (cur[i] & vm)) {
                        std::swap(cur[0], cur[i]);
                        break;
                    }
                }
            }
        }

        u64 e0 = cur[0];
        int verts[64], nv = 0;
        for (u64 t = e0; t; t &= t - 1) verts[nv++] = ctz(t);

        int vdeg[64] = {0};
        for (u64 e : cur) {
            for (u64 t = e; t; t &= t - 1) vdeg[ctz(t)]++;
        }

        struct PairCand { int u, v, score; };
        std::vector<PairCand> pcands;
        pcands.reserve(nv * (nv - 1) / 2);
        for (int i = 0; i < nv; ++i) {
            for (int j = i + 1; j < nv; ++j) {
                int u = verts[i], v = verts[j];
                u64 pm = (1ULL << u) | (1ULL << v);
                int cover_cnt = 0, damage_cnt = 0;
                for (u64 e : cur) {
                    if ((e & pm) == pm) cover_cnt++;
                    else if (e & pm) damage_cnt++;
                }
                pcands.push_back({u, v, cover_cnt * 4 - damage_cnt});
            }
        }
        std::sort(pcands.begin(), pcands.end(), [](const PairCand& a, const PairCand& b) {
            return a.score > b.score;
        });

        for (const auto& pc : pcands) {
            u64 pm = (1ULL << pc.u) | (1ULL << pc.v);
            u64 nxt_avail = cur_avail & ~pm;
            std::vector<u64> nxt;
            nxt.reserve(cur.size());
            bool bad = false;
            for (u64 e : cur) {
                if ((e & pm) == pm) continue;
                u64 rem = e & nxt_avail;
                if (!rem) { bad = true; break; }
                nxt.push_back(rem);
            }
            if (bad) continue;
            u64 sub_w = 0;
            std::vector<std::pair<int, int>> sub_p;
            bool sub_es = false;
            if (dfs(nxt, nxt_avail, allow_white, budget, sub_w, sub_p, sub_es, aborted)) {
                if (sub_es) used_es = true;
                out_whites |= cur_whites | sub_w;
                out_pairs.insert(out_pairs.end(), cur_pairs.begin(), cur_pairs.end());
                out_pairs.emplace_back(pc.u, pc.v);
                out_pairs.insert(out_pairs.end(), sub_p.begin(), sub_p.end());
                return true;
            }
            if (aborted) return false;
        }

        if (budget > 0) {
            std::sort(verts, verts + nv, [&](int a, int b) { return vdeg[a] > vdeg[b]; });
            for (int i = 0; i < nv; ++i) {
                int v = verts[i];
                u64 vm = 1ULL << v;
                if (!(vm & allow_white)) continue;
                u64 nxt_avail = cur_avail & ~vm;
                std::vector<u64> nxt;
                nxt.reserve(cur.size());
                for (u64 e : cur) {
                    if (e & vm) continue;
                    nxt.push_back(e & nxt_avail);
                }
                u64 sub_w = 0;
                std::vector<std::pair<int, int>> sub_p;
                bool sub_es = false;
                if (dfs(nxt, nxt_avail, allow_white, budget - 1, sub_w, sub_p, sub_es, aborted)) {
                    if (sub_es) used_es = true;
                    out_whites |= cur_whites | vm | sub_w;
                    out_pairs.insert(out_pairs.end(), cur_pairs.begin(), cur_pairs.end());
                    out_pairs.insert(out_pairs.end(), sub_p.begin(), sub_p.end());
                    return true;
                }
                if (aborted) return false;
            }
        }
        return false;
    }

    PavingResult solve_limit(const std::vector<u64>& edges, int limit,
                             u64 avail_mask = ~0ULL, u64 allow_white = ~0ULL,
                             bool* aborted_out = nullptr) {
        calls++;
        bb_nodes = 0;
        PavingResult res;
        bool aborted = false;
        std::vector<u64> init;
        init.reserve(edges.size());
        for (u64 e : edges) {
            u64 em = e & avail_mask;
            if (!em) {
                if (aborted_out) *aborted_out = false;
                return res;
            }
            init.push_back(em);
        }
        res.ok = dfs(init, avail_mask, allow_white & avail_mask, limit,
                     res.whites, res.pairs, res.used_es, aborted);
        if (aborted_out) *aborted_out = aborted;
        return res;
    }

    int compute_kappa(const std::vector<u64>& edges, int min_k, int max_k,
                      PavingResult& best_res, u64 avail_mask = ~0ULL) {
        for (int k = min_k; k <= max_k; ++k) {
            bool aborted = false;
            PavingResult r = solve_limit(edges, k, avail_mask, avail_mask, &aborted);
            if (r.ok) {
                best_res = std::move(r);
                return k;
            }
            if (aborted) return -1;
        }
        return max_k + 1;
    }
};

// ---------------- Lemma 3B: Subregion Peeling Finder ----------------
struct SubregionPeelCand {
    bool found = false;
    u64 u_mask = 0;
    std::vector<u64> pass_edges;     // empty => full absorption (100% exact iff!)
    bool local_is_hybrid = false;    // false => "es", true => "hybrid"
    std::vector<std::pair<int, int>> local_pairs;
    std::vector<u64> rem_edges;      // reduced H' on V \ U
    int score = 0;
};

// Find a high-value subregion U \subsetneq V whose absorbed restriction H|_U^abs is White-winning.
// When allow_selective == false: strictly finds full-absorption (pass_edges empty), which is 100% iff.
// When allow_selective == true: also allows passing 1..2 long dangling edges (|e \ U| >= 4) if total ES strictly drops.
SubregionPeelCand find_subregion_peel(const std::vector<u64>& edges,
                                      bool allow_local_hybrid,
                                      bool allow_selective,
                                      int max_u_size = 14) {
    SubregionPeelCand best;
    int m = (int)edges.size();
    if (m < 3) return best;

    u64 all_v = 0;
    int deg[64] = {0};
    u128 v_es[64];
    for (int i = 0; i < 64; ++i) v_es[i] = 0;

    for (u64 e : edges) {
        all_v |= e;
        int c = popc(e);
        u128 t = es_term(c);
        for (u64 x = e; x; x &= x - 1) {
            int v = ctz(x);
            deg[v]++;
            v_es[v] += t;
        }
    }
    int nv = popc(all_v);
    if (nv < 4) return best;
    int u_lim = std::min(max_u_size, nv - 1);

    // Fast O(m) gate: check if any low-ES vertex exists at all!
    u128 min_ves = ~((u128)0);
    for (u64 t = all_v; t; t &= t - 1) {
        int v = ctz(t);
        if (v_es[v] < min_ves) min_ves = v_es[v];
    }
    u128 gate = (allow_local_hybrid || allow_selective) ? (ES_HALF + (ES_HALF >> 1)) : ES_HALF;
    if (min_ves >= gate) return best;

    // Build seed list: low v_es vertices
    int vlist[64];
    int nvl = 0;
    for (u64 t = all_v; t; t &= t - 1) {
        int v = ctz(t);
        if (v_es[v] < gate) vlist[nvl++] = v;
    }
    std::sort(vlist, vlist + nvl, [&](int a, int b) {
        if (v_es[a] != v_es[b]) return v_es[a] < v_es[b];
        return deg[a] < deg[b];
    });

    int max_seeds = std::min(nvl, 6);
    std::vector<u64> seed_masks;
    seed_masks.reserve(max_seeds + 2);
    for (int i = 0; i < max_seeds; ++i) {
        seed_masks.push_back(1ULL << vlist[i]);
    }

    // Also add up to 2 low-ES long edges (|e| >= 4) containing a low-ES vertex
    int edge_seeds = 0;
    for (int i = m - 1; i >= 0 && edge_seeds < 2; --i) {
        u64 e = edges[i];
        int c = popc(e);
        if (c < 4 || c > u_lim) continue;
        bool has_low = false;
        for (int k = 0; k < std::min(nvl, 4); ++k) {
            if (e & (1ULL << vlist[k])) { has_low = true; break; }
        }
        if (has_low) {
            seed_masks.push_back(e);
            edge_seeds++;
        }
    }

    std::vector<u64> dangling;
    std::vector<u64> non_dangling_orig;
    std::vector<u64> restricted_abs;
    dangling.reserve(m);
    non_dangling_orig.reserve(m);
    restricted_abs.reserve(m);

    for (u64 seed : seed_masks) {
        u64 U = seed;
        for (int iter = 0; iter < 14; ++iter) {
            int usz = popc(U);
            if (usz > u_lim || U == all_v) break;

            dangling.clear();
            non_dangling_orig.clear();
            restricted_abs.clear();
            u128 lb_all_es = 0;
            u128 cur_non_dang_es = 0;
            u128 orig_non_dang_es = 0;
            int hit_cnt = 0;

            for (u64 e : edges) {
                u64 inter = e & U;
                if (!inter) continue;
                hit_cnt++;
                int c_orig = popc(e);
                int c_in = popc(inter);
                lb_all_es += es_term(c_orig);
                if (c_in == 1) {
                    dangling.push_back(e);
                } else {
                    non_dangling_orig.push_back(e);
                    restricted_abs.push_back(inter);
                    cur_non_dang_es += es_term(c_in);
                    orig_non_dang_es += es_term(c_orig);
                }
            }

            if (hit_cnt == 0 || hit_cnt == m) break;

            // Case 1: Full absorption (dangling empty)
            if (dangling.empty()) {
                // 1a: Exact ES < 1/2 on H|_U
                bool es_ok = (cur_non_dang_es < ES_HALF);
                if (!es_ok) {
                    // Check after antichain + component split (could be even smaller!)
                    std::vector<u64> r_copy = restricted_abs;
                    if (reduce_antichain(r_copy) && all_comps_es_safe(r_copy)) {
                        es_ok = true;
                    }
                }
                if (es_ok) {
                    std::vector<u64> rem;
                    rem.reserve(m - hit_cnt);
                    for (u64 e : edges) {
                        if (!(e & U)) rem.push_back(e);
                    }
                    int sc = hit_cnt * 10 + usz * 3 + 1000; // strongly prefer full absorption
                    if (!best.found || sc > best.score) {
                        best.found = true;
                        best.u_mask = U;
                        best.pass_edges.clear();
                        best.local_is_hybrid = false;
                        best.local_pairs.clear();
                        best.rem_edges = std::move(rem);
                        best.score = sc;
                    }
                    break;
                }

                // 1b: Local Hybrid (Pairing + ES) on H|_U
                if (allow_local_hybrid && hit_cnt >= 2 && hit_cnt <= 12 && cur_non_dang_es < ES_ONE + ES_HALF) {
                    std::vector<std::pair<int, int>> lpairs;
                    if (find_greedy_hybrid_leaf(restricted_abs, lpairs, 6)) {
                        std::vector<u64> rem;
                        rem.reserve(m - hit_cnt);
                        for (u64 e : edges) {
                            if (!(e & U)) rem.push_back(e);
                        }
                        int sc = hit_cnt * 10 + usz * 3 + 900;
                        if (!best.found || sc > best.score) {
                            best.found = true;
                            best.u_mask = U;
                            best.pass_edges.clear();
                            best.local_is_hybrid = !lpairs.empty();
                            best.local_pairs = std::move(lpairs);
                            best.rem_edges = std::move(rem);
                            best.score = sc;
                        }
                        break;
                    }
                }
            }

            // Case 2: Selective absorption (1..2 long dangling edges passed to H')
            if (allow_selective && !best.found &&
                !dangling.empty() && dangling.size() <= 2 &&
                non_dangling_orig.size() >= 2 && usz >= 3) {
                bool pass_ok = true;
                u128 pass_penalty = 0;
                for (u64 e : dangling) {
                    int c_orig = popc(e);
                    int c_out = c_orig - 1;
                    if (c_out < 4) { pass_ok = false; break; }
                    // ES increase from shrinking c_orig -> c_orig - 1 is exactly es_term(c_orig)
                    pass_penalty += es_term(c_orig);
                }
                if (pass_ok && orig_non_dang_es > pass_penalty) {
                    bool abs_es_ok = (cur_non_dang_es < ES_HALF);
                    if (!abs_es_ok) {
                        std::vector<u64> r_copy = restricted_abs;
                        if (reduce_antichain(r_copy) && all_comps_es_safe(r_copy)) abs_es_ok = true;
                    }
                    if (abs_es_ok) {
                        std::vector<u64> rem;
                        rem.reserve(m);
                        for (u64 e : edges) {
                            if (!(e & U)) rem.push_back(e);
                        }
                        for (u64 e : dangling) rem.push_back(e & ~U);
                        if (reduce_antichain(rem)) {
                            int sc = (int)non_dangling_orig.size() * 8 + usz * 2;
                            if (!best.found || sc > best.score) {
                                best.found = true;
                                best.u_mask = U;
                                best.pass_edges = dangling;
                                best.local_is_hybrid = false;
                                best.local_pairs.clear();
                                best.rem_edges = std::move(rem);
                                best.score = sc;
                            }
                        }
                    }
                }
            }

            // Early prune for full-absorption expansion: lb_all_es is monotonically increasing with U!
            if (!allow_local_hybrid && !allow_selective && lb_all_es >= ES_HALF) break;
            if (lb_all_es >= ES_ONE + ES_HALF) break;
            if (usz >= u_lim) break;

            // Choose best vertex w outside U to add
            int best_w = -1;
            if (!dangling.empty()) {
                // Check if any dangling edge has only 1 outside vertex (size-2 edge => forced!)
                u64 cand_mask = 0;
                int forced_w = -1;
                for (u64 e : dangling) {
                    u64 out_m = e & ~U;
                    if (popc(out_m) == 1) {
                        forced_w = ctz(out_m);
                        break;
                    }
                    cand_mask |= out_m;
                }
                if (forced_w >= 0) {
                    best_w = forced_w;
                } else {
                    int best_fix = -1;
                    u128 best_ves = ~((u128)0);
                    for (u64 t = cand_mask; t; t &= t - 1) {
                        int w = ctz(t);
                        u64 wm = 1ULL << w;
                        int fix = 0;
                        for (u64 e : dangling) {
                            if (e & wm) fix++;
                        }
                        // Prefer fixing more dangling edges, then lower v_es[w]
                        if (fix > best_fix || (fix == best_fix && v_es[w] < best_ves)) {
                            best_fix = fix;
                            best_ves = v_es[w];
                            best_w = w;
                        }
                    }
                }
            } else {
                // dangling is empty, but cur_non_dang_es >= HALF while lb_all_es < HALF:
                // expand along vertices in partially-contained edges to lengthen |e & U|
                u64 cand_mask = 0;
                for (u64 e : non_dangling_orig) {
                    u64 out_m = e & ~U;
                    if (out_m) cand_mask |= out_m;
                }
                if (!cand_mask) break;
                __int128 best_delta = -((__int128)1 << 100);
                for (u64 t = cand_mask; t; t &= t - 1) {
                    int w = ctz(t);
                    u64 wm = 1ULL << w;
                    __int128 delta = 0;
                    for (u64 e : edges) {
                        if (!(e & wm)) continue;
                        u64 inter = e & U;
                        if (inter) {
                            // Lengthening |e & U| from c_in to c_in+1 saves 2^{-(c_in+1)}
                            int c_in = popc(inter);
                            delta += (__int128)es_term(c_in + 1);
                        } else {
                            // Introducing a new dangling edge! Penalize by its orig ES * 4
                            delta -= (__int128)es_term(popc(e)) * 4;
                        }
                    }
                    if (delta > best_delta) {
                        best_delta = delta;
                        best_w = w;
                    }
                }
            }

            if (best_w < 0) break;
            U |= (1ULL << best_w);
        }
    }

    return best;
}

// ---------------- 2-Connectivity (Cut Vertex & Bridge Edge) ----------------
struct CutVertexSplit {
    bool found = false;
    int cut_v = -1;
    std::vector<u64> e1;
    std::vector<u64> e2;
};

struct BridgeEdgeSplit {
    bool found = false;
    u64 bridge_e = 0;
    u64 iso_mask = 0;
    std::vector<u64> e1;
    std::vector<u64> e2;
    u64 v1_mask = 0;
    u64 v2_mask = 0;
};

CutVertexSplit find_cut_vertex(const std::vector<u64>& edges) {
    CutVertexSplit best;
    int m = (int)edges.size();
    if (m < 2) return best;

    u64 uni = 0;
    for (u64 e : edges) uni |= e;
    int vlist[64], v2id[64];
    int nv = 0;
    for (int i = 0; i < 64; ++i) v2id[i] = -1;
    for (u64 t = uni; t; t &= t - 1) {
        int v = ctz(t);
        v2id[v] = nv;
        vlist[nv++] = v;
    }

    int N = nv + m;
    std::vector<std::vector<int>> adj(N);
    for (int ei = 0; ei < m; ++ei) {
        u64 e = edges[ei];
        int enode = nv + ei;
        for (u64 t = e; t; t &= t - 1) {
            int vid = v2id[ctz(t)];
            adj[vid].push_back(enode);
            adj[enode].push_back(vid);
        }
    }

    std::vector<int> disc(N, -1), low(N, -1), parent(N, -1), sub_edges(N, 0);
    int timer = 0;
    int best_max_side = m;
    int best_cut_vid = -1;

    auto dfs = [&](auto&& self, int u) -> void {
        disc[u] = low[u] = timer++;
        sub_edges[u] = (u >= nv) ? 1 : 0;
        int children = 0;
        int detached_edges = 0;
        bool is_ap = false;
        for (int w : adj[u]) {
            if (disc[w] == -1) {
                parent[w] = u;
                children++;
                self(self, w);
                sub_edges[u] += sub_edges[w];
                if (low[w] < low[u]) low[u] = low[w];
                if (u < nv) {
                    if (parent[u] == -1 && children > 1) is_ap = true;
                    if (parent[u] != -1 && low[w] >= disc[u]) {
                        is_ap = true;
                        detached_edges += sub_edges[w];
                    }
                }
            } else if (w != parent[u]) {
                if (disc[w] < low[u]) low[u] = disc[w];
            }
        }
        if (u < nv && is_ap) {
            int s1 = (parent[u] == -1) ? sub_edges[adj[u][0]] : detached_edges;
            int s2 = m - s1;
            if (s1 > 0 && s2 > 0) {
                int mx = std::max(s1, s2);
                if (mx < best_max_side) {
                    best_max_side = mx;
                    best_cut_vid = u;
                }
            }
        }
    };

    dfs(dfs, 0);
    if (best_cut_vid < 0) return best;

    std::vector<uint8_t> vis(N, 0);
    vis[best_cut_vid] = 1;
    std::vector<std::vector<u64>> e_comps;
    for (int ei = 0; ei < m; ++ei) {
        int enode = nv + ei;
        if (vis[enode]) continue;
        std::vector<u64> comp;
        std::vector<int> q = {enode};
        vis[enode] = 1;
        for (size_t qi = 0; qi < q.size(); ++qi) {
            int u = q[qi];
            if (u >= nv) comp.push_back(edges[u - nv]);
            for (int w : adj[u]) {
                if (!vis[w]) {
                    vis[w] = 1;
                    q.push_back(w);
                }
            }
        }
        e_comps.push_back(std::move(comp));
    }
    if (e_comps.size() < 2) return best;

    std::sort(e_comps.begin(), e_comps.end(), [](const auto& a, const auto& b) {
        return a.size() > b.size();
    });
    std::vector<u64> s1, s2;
    for (auto& c : e_comps) {
        if (s1.size() <= s2.size()) {
            s1.insert(s1.end(), c.begin(), c.end());
        } else {
            s2.insert(s2.end(), c.begin(), c.end());
        }
    }
    if (s1.empty() || s2.empty()) return best;
    if (s1.size() > s2.size()) s1.swap(s2);

    auto sort_canon = [](std::vector<u64>& v) {
        std::sort(v.begin(), v.end(), [](u64 a, u64 b) {
            int pa = popc(a), pb = popc(b);
            if (pa != pb) return pa < pb;
            return a < b;
        });
    };
    sort_canon(s1);
    sort_canon(s2);

    best.found = true;
    best.cut_v = vlist[best_cut_vid];
    best.e1 = std::move(s1);
    best.e2 = std::move(s2);
    return best;
}

BridgeEdgeSplit find_bridge_edge(const std::vector<u64>& edges) {
    BridgeEdgeSplit best;
    int m = (int)edges.size();
    if (m < 3) return best;

    u64 uni = 0;
    for (u64 e : edges) uni |= e;
    int vlist[64], v2id[64];
    int nv = 0;
    for (int i = 0; i < 64; ++i) v2id[i] = -1;
    for (u64 t = uni; t; t &= t - 1) {
        int v = ctz(t);
        v2id[v] = nv;
        vlist[nv++] = v;
    }

    int N = nv + m;
    std::vector<std::vector<int>> adj(N);
    for (int ei = 0; ei < m; ++ei) {
        u64 e = edges[ei];
        int enode = nv + ei;
        for (u64 t = e; t; t &= t - 1) {
            int vid = v2id[ctz(t)];
            adj[vid].push_back(enode);
            adj[enode].push_back(vid);
        }
    }

    std::vector<int> disc(N, -1), low(N, -1), parent(N, -1), sub_edges(N, 0);
    int timer = 0;
    int best_max_side = m;
    int best_bridge_ei = -1;

    auto dfs = [&](auto&& self, int u) -> void {
        disc[u] = low[u] = timer++;
        sub_edges[u] = (u >= nv) ? 1 : 0;
        int detached_edges = 0;
        int nontrivial_child_comps = 0;
        bool is_ap = false;
        for (int w : adj[u]) {
            if (disc[w] == -1) {
                parent[w] = u;
                self(self, w);
                sub_edges[u] += sub_edges[w];
                if (low[w] < low[u]) low[u] = low[w];
                if (u >= nv) {
                    if (parent[u] == -1) {
                        if (sub_edges[w] > 0) nontrivial_child_comps++;
                        if (nontrivial_child_comps > 1) is_ap = true;
                    } else if (low[w] >= disc[u] && sub_edges[w] > 0) {
                        is_ap = true;
                        detached_edges += sub_edges[w];
                    }
                }
            } else if (w != parent[u]) {
                if (disc[w] < low[u]) low[u] = disc[w];
            }
        }
        if (u >= nv && is_ap) {
            int rem = m - 1;
            int s1 = (parent[u] == -1) ? sub_edges[adj[u][0]] : detached_edges;
            int s2 = rem - s1;
            if (s1 > 0 && s2 > 0) {
                int mx = std::max(s1, s2);
                if (mx < best_max_side) {
                    best_max_side = mx;
                    best_bridge_ei = u - nv;
                }
            }
        }
    };

    dfs(dfs, 0);
    if (best_bridge_ei < 0) return best;

    int bnode = nv + best_bridge_ei;
    std::vector<uint8_t> vis(N, 0);
    vis[bnode] = 1;
    std::vector<std::pair<std::vector<u64>, u64>> e_comps;
    for (int ei = 0; ei < m; ++ei) {
        if (ei == best_bridge_ei) continue;
        int enode = nv + ei;
        if (vis[enode]) continue;
        std::vector<u64> comp;
        u64 vmask = 0;
        std::vector<int> q = {enode};
        vis[enode] = 1;
        for (size_t qi = 0; qi < q.size(); ++qi) {
            int u = q[qi];
            if (u >= nv) comp.push_back(edges[u - nv]);
            else vmask |= (1ULL << vlist[u]);
            for (int w : adj[u]) {
                if (!vis[w]) {
                    vis[w] = 1;
                    q.push_back(w);
                }
            }
        }
        e_comps.emplace_back(std::move(comp), vmask);
    }
    if (e_comps.size() < 2) return best;

    std::sort(e_comps.begin(), e_comps.end(), [](const auto& a, const auto& b) {
        return a.first.size() > b.first.size();
    });
    std::vector<u64> s1, s2;
    u64 vm1 = 0, vm2 = 0;
    for (auto& [c, vm] : e_comps) {
        if (s1.size() <= s2.size()) {
            s1.insert(s1.end(), c.begin(), c.end());
            vm1 |= vm;
        } else {
            s2.insert(s2.end(), c.begin(), c.end());
            vm2 |= vm;
        }
    }
    if (s1.empty() || s2.empty()) return best;
    if (s1.size() > s2.size()) {
        s1.swap(s2);
        std::swap(vm1, vm2);
    }

    auto sort_canon = [](std::vector<u64>& v) {
        std::sort(v.begin(), v.end(), [](u64 a, u64 b) {
            int pa = popc(a), pb = popc(b);
            if (pa != pb) return pa < pb;
            return a < b;
        });
    };
    sort_canon(s1);
    sort_canon(s2);

    u64 be = edges[best_bridge_ei];
    best.found = true;
    best.bridge_e = be;
    best.iso_mask = be & ~(vm1 | vm2);
    best.e1 = std::move(s1);
    best.e2 = std::move(s2);
    best.v1_mask = vm1;
    best.v2_mask = vm2;
    return best;
}

// ---------------- Main Defense Solver ----------------
enum class NodeKind {
    PAVING_LEAF,
    ES_LEAF,
    ES_WHITE_LEAF,
    HYBRID_LEAF,       // Lemma 3A: disjoint pairs P + exact ES < 1/2 on each component of shrunk remainder
    SUBREGION_PEEL,    // Lemma 3B: peel subregion U with local ES or local Hybrid + optional pass_edges
    SPLIT_COMPS,
    PARTIAL_PAIR,
    EAGER_2LINE,
    CUT_VERTEX,
    BRIDGE_EDGE,
    INTERNAL
};

struct PolicyNode {
    NodeKind kind = NodeKind::INTERNAL;
    std::vector<std::pair<int, int>> pairs;          // PAVING_LEAF / HYBRID_LEAF / PARTIAL_PAIR / SUBREGION_PEEL(local_pairs)
    std::vector<int> comp_ids;                       // SPLIT_COMPS
    int child1 = -1;                                 // PARTIAL_PAIR / EAGER_2LINE / SUBREGION_PEEL / CUT_VERTEX(norm) / BRIDGE_EDGE(with_e)
    int child2 = -1;                                 // CUT_VERTEX(strong) / BRIDGE_EDGE(no_e)
    int aux_u = -1;                                  // EAGER_2LINE(s_white) / CUT_VERTEX(cut_v) / SUBREGION_PEEL(local_is_hybrid)
    int aux_v = -1;                                  // EAGER_2LINE(s_black)
    u64 aux_mask1 = 0;                               // BRIDGE_EDGE(bridge_e) / SUBREGION_PEEL(u_mask)
    u64 aux_mask2 = 0;                               // BRIDGE_EDGE(v_with_e)
    std::vector<u64> aux_edges1;                     // CUT_VERTEX(normal_edges) / SUBREGION_PEEL(pass_edges)
    std::vector<std::pair<int, int>> replies;        // INTERNAL
    std::vector<std::pair<int, int>> next_node_ids;  // INTERNAL
};

struct DefenseSolver {
    int n_cells = 0;
    bool use_paving = true;
    bool use_hybrid_leaf = true;
    bool use_greedy_hybrid = true;
    bool use_subregion_peel = true;
    bool use_peel_hybrid = true;
    bool use_selective_peel = false; // optional selective absorption (E_pass != empty)
    bool use_hsp = true;
    bool use_kappa_guide = true;
    bool use_es_leaf = true;
    bool use_es_after_b = true;
    bool use_comp_split = true;
    bool use_partial_pair = true;
    bool use_eager_2line = true;
    bool use_white_dom = true;
    bool use_cut_vertex = true;
    bool use_bridge_edge = true;
    int decomp_min_edges = 6;
    int peel_max_u = 14;
    int max_kappa_query = 4;
    size_t max_memo = 500000;
    uint64_t max_nodes = 5000000;

    uint64_t search_nodes = 0;
    uint64_t memo_hits = 0;
    uint64_t paving_cuts = 0;
    uint64_t hybrid_cuts = 0;
    uint64_t greedy_hybrid_cuts = 0;
    uint64_t subregion_peels = 0;
    uint64_t subregion_hybrid_peels = 0;
    uint64_t selective_peels = 0;
    uint64_t es_cuts = 0;
    uint64_t es_after_b_cuts = 0;
    uint64_t comp_splits = 0;
    uint64_t partial_pair_elims = 0;
    uint64_t eager_2line_elims = 0;
    uint64_t double_2line_prunes = 0;
    uint64_t white_dom_prunes = 0;
    uint64_t cut_vertex_splits = 0;
    uint64_t bridge_edge_splits = 0;
    uint64_t hsp_piled_moves = 0;
    uint64_t kappa_prunes = 0;
    bool hit_limit = false;

    PavingOracle oracle;
    std::unordered_map<EdgeList, int, EdgeListHash> memo;
    std::unordered_map<EdgeList, int, EdgeListHash> fail_depth;
    std::vector<PolicyNode> policy_nodes;
    int shared_es_white_leaf_id = -1;

    int get_es_white_leaf() {
        if (shared_es_white_leaf_id < 0) {
            shared_es_white_leaf_id = (int)policy_nodes.size();
            PolicyNode pn;
            pn.kind = NodeKind::ES_WHITE_LEAF;
            policy_nodes.push_back(std::move(pn));
        }
        return shared_es_white_leaf_id;
    }

    static bool has_crossing_2lines(const std::vector<u64>& edges) {
        u64 seen = 0;
        for (u64 e : edges) {
            int c = popc(e);
            if (c > 2) break;
            if (c == 2) {
                if (seen & e) return true;
                seen |= e;
            }
        }
        return false;
    }

    static bool extract_mutual_dom_pairs(const std::vector<u64>& edges,
                                         std::vector<std::pair<int, int>>& out_pairs,
                                         std::vector<u64>& out_rem) {
        std::vector<u64> cur = edges;
        out_pairs.clear();
        while (!cur.empty()) {
            int m = (int)cur.size();
            u64 uni = 0;
            for (u64 e : cur) uni |= e;
            int verts[64], nv = 0;
            for (u64 t = uni; t; t &= t - 1) verts[nv++] = ctz(t);
            if (nv < 2) break;

            bool found_any = false;
            u64 used_v = 0;
            u64 killed_e_mask = 0;
            std::vector<uint8_t> killed_e;

            if (m <= 64) {
                u64 inc[64] = {0};
                for (int i = 0; i < m; ++i) {
                    for (u64 t = cur[i]; t; t &= t - 1) {
                        inc[ctz(t)] |= (1ULL << i);
                    }
                }
                for (int i = 0; i < nv; ++i) {
                    int u = verts[i];
                    if (used_v & (1ULL << u)) continue;
                    u64 iu = inc[u];
                    if (!iu) continue;
                    for (int j = i + 1; j < nv; ++j) {
                        int v = verts[j];
                        if (used_v & (1ULL << v)) continue;
                        if (inc[v] == iu) {
                            used_v |= (1ULL << u) | (1ULL << v);
                            killed_e_mask |= iu;
                            out_pairs.emplace_back(u, v);
                            found_any = true;
                            break;
                        }
                    }
                }
                if (!found_any) break;
                std::vector<u64> nxt;
                nxt.reserve(m);
                for (int i = 0; i < m; ++i) {
                    if (!(killed_e_mask & (1ULL << i))) nxt.push_back(cur[i]);
                }
                cur.swap(nxt);
            } else {
                std::vector<u64> h(64, 0);
                std::vector<int> deg(64, 0);
                for (int i = 0; i < m; ++i) {
                    u64 mix = (u64)(i + 1) * 0x9e3779b97f4a7c15ULL;
                    for (u64 t = cur[i]; t; t &= t - 1) {
                        int v = ctz(t);
                        h[v] ^= mix;
                        deg[v]++;
                    }
                }
                killed_e.assign(m, 0);
                for (int i = 0; i < nv; ++i) {
                    int u = verts[i];
                    if (used_v & (1ULL << u)) continue;
                    for (int j = i + 1; j < nv; ++j) {
                        int v = verts[j];
                        if (used_v & (1ULL << v)) continue;
                        if (deg[u] == deg[v] && h[u] == h[v]) {
                            u64 pm = (1ULL << u) | (1ULL << v);
                            bool eq = true;
                            for (int ei = 0; ei < m; ++ei) {
                                u64 hit = cur[ei] & pm;
                                if (hit && hit != pm) { eq = false; break; }
                            }
                            if (eq) {
                                used_v |= pm;
                                for (int ei = 0; ei < m; ++ei) {
                                    if (cur[ei] & pm) killed_e[ei] = 1;
                                }
                                out_pairs.emplace_back(u, v);
                                found_any = true;
                                break;
                            }
                        }
                    }
                }
                if (!found_any) break;
                std::vector<u64> nxt;
                nxt.reserve(m);
                for (int i = 0; i < m; ++i) {
                    if (!killed_e[i]) nxt.push_back(cur[i]);
                }
                cur.swap(nxt);
            }
        }
        if (out_pairs.empty()) return false;
        out_rem = std::move(cur);
        return true;
    }

    int record_fail(const EdgeList& key, int depth_budget) {
        memo[key] = -1;
        fail_depth[key] = std::max(fail_depth[key], depth_budget);
        return -1;
    }

    int solve(const std::vector<u64>& edges, int depth_budget = 64) {
        if (edges.empty()) {
            int id = (int)policy_nodes.size();
            PolicyNode pn;
            pn.kind = NodeKind::PAVING_LEAF;
            policy_nodes.push_back(std::move(pn));
            return id;
        }
        EdgeList key{edges};
        auto it = memo.find(key);
        if (it != memo.end()) {
            if (it->second >= 0) {
                memo_hits++;
                return it->second;
            }
            auto fit = fail_depth.find(key);
            if (fit != fail_depth.end() && fit->second >= depth_budget) {
                memo_hits++;
                return -1;
            }
        }
        if (search_nodes >= max_nodes || memo.size() >= max_memo) {
            hit_limit = true;
            return -2;
        }
        search_nodes++;

        // 0. Instant Theorem IV.1 crossing 2-lines => Black wins immediately
        if (has_crossing_2lines(edges)) {
            double_2line_prunes++;
            return record_fail(key, depth_budget);
        }

        // 1. O(|E|) Exact ES < 1/2 leaf cut
        if (use_es_leaf && es_safe_before_black(edges)) {
            es_cuts++;
            int id = (int)policy_nodes.size();
            PolicyNode pn;
            pn.kind = NodeKind::ES_LEAF;
            policy_nodes.push_back(std::move(pn));
            memo.emplace(std::move(key), id);
            return id;
        }

        // 2. Mutual-domination partial pairing elimination (100% exact iff)
        if (use_partial_pair) {
            std::vector<std::pair<int, int>> ppairs;
            std::vector<u64> prem;
            if (extract_mutual_dom_pairs(edges, ppairs, prem)) {
                partial_pair_elims++;
                int cid = solve(prem, depth_budget);
                if (cid == -2) return -2;
                if (cid < 0) return record_fail(key, depth_budget);
                int id = (int)policy_nodes.size();
                PolicyNode pn;
                pn.kind = NodeKind::PARTIAL_PAIR;
                pn.pairs = std::move(ppairs);
                pn.child1 = cid;
                policy_nodes.push_back(std::move(pn));
                memo.emplace(std::move(key), id);
                return id;
            }
        }

        // 3. Eager 2-line domination (Czifra §IV.B)
        if (use_eager_2line && popc(edges[0]) == 2) {
            u64 seen1 = 0, seen2 = 0;
            for (u64 e : edges) {
                seen2 |= (seen1 & e);
                seen1 |= e;
            }
            u64 deg1 = seen1 & ~seen2;
            if (deg1) {
                for (u64 e : edges) {
                    if (popc(e) > 2) break;
                    u64 d1 = e & deg1;
                    if (d1) {
                        int s_w = ctz(d1);
                        int s_b = ctz(e & ~(1ULL << s_w));
                        u64 bmask = 1ULL << s_b;
                        std::vector<u64> nxt;
                        nxt.reserve(edges.size());
                        for (u64 ee : edges) {
                            if (ee == e) continue;
                            nxt.push_back(ee & ~bmask);
                        }
                        eager_2line_elims++;
                        if (!reduce_antichain(nxt)) {
                            return record_fail(key, depth_budget);
                        }
                        int next_d = (depth_budget < 64) ? (depth_budget - 1) : 64;
                        if (next_d < 0) return record_fail(key, depth_budget);
                        int cid = solve(nxt, next_d);
                        if (cid == -2) return -2;
                        if (cid < 0) return record_fail(key, depth_budget);
                        int id = (int)policy_nodes.size();
                        PolicyNode pn;
                        pn.kind = NodeKind::EAGER_2LINE;
                        pn.aux_u = s_w;
                        pn.aux_v = s_b;
                        pn.child1 = cid;
                        policy_nodes.push_back(std::move(pn));
                        memo.emplace(std::move(key), id);
                        return id;
                    }
                }
            }
        }

        // 4. Connected-component decomposition
        if (use_comp_split && edges.size() >= 2) {
            auto comps = split_components(edges);
            if (comps.size() >= 2) {
                comp_splits++;
                std::sort(comps.begin(), comps.end(), [](const auto& a, const auto& b) {
                    if (a.size() != b.size()) return a.size() < b.size();
                    return a[0] < b[0];
                });
                std::vector<int> cids;
                cids.reserve(comps.size());
                for (const auto& c : comps) {
                    int cid = solve(c, depth_budget);
                    if (cid == -2) return -2;
                    if (cid < 0) return record_fail(key, depth_budget);
                    cids.push_back(cid);
                }
                int id = (int)policy_nodes.size();
                PolicyNode pn;
                pn.kind = NodeKind::SPLIT_COMPS;
                pn.comp_ids = std::move(cids);
                policy_nodes.push_back(std::move(pn));
                memo.emplace(std::move(key), id);
                return id;
            }
        }

        // 5. Lemma 3A: Instant Paving (kappa=0) or Hybrid (Pairs + ES<1/2) leaf cut
        if (use_paving) {
            bool aborted = false;
            oracle.enable_hybrid_es_b0 = use_hybrid_leaf;
            PavingResult pr = oracle.solve_limit(edges, 0, ~0ULL, ~0ULL, &aborted);
            if (pr.ok) {
                if (pr.used_es) hybrid_cuts++;
                else paving_cuts++;
                int id = (int)policy_nodes.size();
                PolicyNode pn;
                pn.kind = pr.used_es ? NodeKind::HYBRID_LEAF : NodeKind::PAVING_LEAF;
                pn.pairs = std::move(pr.pairs);
                policy_nodes.push_back(std::move(pn));
                memo.emplace(std::move(key), id);
                return id;
            }
        }

        // 5b. Fast ES-descent greedy Hybrid Leaf (catches high-ES-drop pair+ES leaves missed by oracle_cap)
        if (use_hybrid_leaf && use_greedy_hybrid && edges.size() <= 80) {
            std::vector<std::pair<int, int>> gpairs;
            if (find_greedy_hybrid_leaf(edges, gpairs, 12)) {
                greedy_hybrid_cuts++;
                hybrid_cuts++;
                int id = (int)policy_nodes.size();
                PolicyNode pn;
                pn.kind = gpairs.empty() ? NodeKind::ES_LEAF : NodeKind::HYBRID_LEAF;
                pn.pairs = std::move(gpairs);
                policy_nodes.push_back(std::move(pn));
                memo.emplace(std::move(key), id);
                return id;
            }
        }

        // 6. Lemma 3B: Full-absorption Subregion Peeling (100% exact iff!)
        if (use_subregion_peel && edges.size() >= 3) {
            auto peel = find_subregion_peel(edges, use_peel_hybrid, false, peel_max_u);
            if (peel.found) {
                subregion_peels++;
                if (peel.local_is_hybrid) subregion_hybrid_peels++;
                int cid = solve(peel.rem_edges, depth_budget);
                if (cid == -2) return -2;
                if (cid < 0) return record_fail(key, depth_budget); // exact iff for full absorption!
                int id = (int)policy_nodes.size();
                PolicyNode pn;
                pn.kind = NodeKind::SUBREGION_PEEL;
                pn.aux_mask1 = peel.u_mask;
                pn.aux_u = peel.local_is_hybrid ? 1 : 0;
                pn.pairs = std::move(peel.local_pairs);
                pn.aux_edges1.clear();
                pn.child1 = cid;
                policy_nodes.push_back(std::move(pn));
                memo.emplace(std::move(key), id);
                return id;
            }
        }

        // 7. Theorem IV.2 (Cut Vertex) & Theorem IV.3 (Bridge Edge) exact 2-connectivity decomposition
        if ((int)edges.size() >= decomp_min_edges) {
            if (use_cut_vertex) {
                auto cv = find_cut_vertex(edges);
                if (cv.found) {
                    cut_vertex_splits++;
                    u64 vm = 1ULL << cv.cut_v;
                    int c1_norm = solve(cv.e1, depth_budget);
                    if (c1_norm == -2) return -2;
                    if (c1_norm < 0) return record_fail(key, depth_budget);

                    std::vector<u64> e1_str;
                    e1_str.reserve(cv.e1.size());
                    for (u64 e : cv.e1) e1_str.push_back(e & ~vm);
                    int c1_str = -1;
                    if (reduce_antichain(e1_str)) {
                        c1_str = solve(e1_str, depth_budget);
                        if (c1_str == -2) return -2;
                    }
                    if (c1_str >= 0) {
                        int c2_norm = solve(cv.e2, depth_budget);
                        if (c2_norm == -2) return -2;
                        if (c2_norm < 0) return record_fail(key, depth_budget);
                        int id = (int)policy_nodes.size();
                        PolicyNode pn;
                        pn.kind = NodeKind::CUT_VERTEX;
                        pn.aux_u = cv.cut_v;
                        pn.aux_edges1 = std::move(cv.e2);
                        pn.child1 = c2_norm;
                        pn.child2 = c1_str;
                        policy_nodes.push_back(std::move(pn));
                        memo.emplace(std::move(key), id);
                        return id;
                    } else {
                        std::vector<u64> e2_str;
                        e2_str.reserve(cv.e2.size());
                        for (u64 e : cv.e2) e2_str.push_back(e & ~vm);
                        int c2_str = -1;
                        if (reduce_antichain(e2_str)) {
                            c2_str = solve(e2_str, depth_budget);
                            if (c2_str == -2) return -2;
                        }
                        if (c2_str < 0) return record_fail(key, depth_budget);
                        int id = (int)policy_nodes.size();
                        PolicyNode pn;
                        pn.kind = NodeKind::CUT_VERTEX;
                        pn.aux_u = cv.cut_v;
                        pn.aux_edges1 = std::move(cv.e1);
                        pn.child1 = c1_norm;
                        pn.child2 = c2_str;
                        policy_nodes.push_back(std::move(pn));
                        memo.emplace(std::move(key), id);
                        return id;
                    }
                }
            }

            if (use_bridge_edge) {
                auto be = find_bridge_edge(edges);
                if (be.found) {
                    bridge_edge_splits++;
                    int c1_no = solve(be.e1, depth_budget);
                    if (c1_no == -2) return -2;
                    if (c1_no < 0) return record_fail(key, depth_budget);

                    u64 v1_full = be.v1_mask | be.iso_mask;
                    u64 b1 = be.bridge_e & v1_full;
                    int c1_with = -1;
                    if (popc(b1) >= 2) {
                        std::vector<u64> e1_with = be.e1;
                        e1_with.push_back(b1);
                        if (reduce_antichain(e1_with)) {
                            c1_with = solve(e1_with, depth_budget);
                            if (c1_with == -2) return -2;
                        }
                    }
                    if (c1_with >= 0) {
                        int c2_no = solve(be.e2, depth_budget);
                        if (c2_no == -2) return -2;
                        if (c2_no < 0) return record_fail(key, depth_budget);
                        int id = (int)policy_nodes.size();
                        PolicyNode pn;
                        pn.kind = NodeKind::BRIDGE_EDGE;
                        pn.aux_mask1 = be.bridge_e;
                        pn.aux_mask2 = v1_full;
                        pn.child1 = c1_with;
                        pn.child2 = c2_no;
                        policy_nodes.push_back(std::move(pn));
                        memo.emplace(std::move(key), id);
                        return id;
                    } else {
                        u64 v2_full = be.v2_mask | be.iso_mask;
                        u64 b2 = be.bridge_e & v2_full;
                        int c2_with = -1;
                        if (popc(b2) >= 2) {
                            std::vector<u64> e2_with = be.e2;
                            e2_with.push_back(b2);
                            if (reduce_antichain(e2_with)) {
                                c2_with = solve(e2_with, depth_budget);
                                if (c2_with == -2) return -2;
                            }
                        }
                        if (c2_with < 0) return record_fail(key, depth_budget);
                        int id = (int)policy_nodes.size();
                        PolicyNode pn;
                        pn.kind = NodeKind::BRIDGE_EDGE;
                        pn.aux_mask1 = be.bridge_e;
                        pn.aux_mask2 = v2_full;
                        pn.child1 = c2_with;
                        pn.child2 = c1_no;
                        policy_nodes.push_back(std::move(pn));
                        memo.emplace(std::move(key), id);
                        return id;
                    }
                }
            }
        }

        // 7b. Optional selective-absorption Subregion Peeling (100% sound; fallback on fail!)
        if (use_subregion_peel && use_selective_peel && edges.size() >= 6) {
            auto peel = find_subregion_peel(edges, false, true, peel_max_u);
            if (peel.found && !peel.pass_edges.empty()) {
                int cid = solve(peel.rem_edges, depth_budget);
                if (cid == -2) return -2;
                if (cid >= 0) {
                    selective_peels++;
                    subregion_peels++;
                    int id = (int)policy_nodes.size();
                    PolicyNode pn;
                    pn.kind = NodeKind::SUBREGION_PEEL;
                    pn.aux_mask1 = peel.u_mask;
                    pn.aux_u = peel.local_is_hybrid ? 1 : 0;
                    pn.pairs = std::move(peel.local_pairs);
                    pn.aux_edges1 = std::move(peel.pass_edges);
                    pn.child1 = cid;
                    policy_nodes.push_back(std::move(pn));
                    memo.emplace(std::move(key), id);
                    return id;
                }
                // If cid == -1, do NOT record_fail(key); fall through to normal branching!
            }
        }

        // 8. Branch on Black moves
        u64 uni = 0;
        u64 wgt[64] = {0};
        for (u64 e : edges) {
            uni |= e;
            int c = popc(e);
            u64 w = (c < 20) ? (1ULL << (20 - c)) : 1ULL;
            for (u64 t = e; t; t &= t - 1) wgt[ctz(t)] += w;
        }

        std::vector<int> bmoves;
        bmoves.reserve(popc(uni));
        for (u64 t = uni; t; t &= t - 1) bmoves.push_back(ctz(t));
        std::sort(bmoves.begin(), bmoves.end(), [&](int a, int b) { return wgt[a] > wgt[b]; });

        std::vector<std::pair<int, int>> replies;
        std::vector<std::pair<int, int>> next_ids;
        replies.reserve(bmoves.size());
        next_ids.reserve(bmoves.size());
        u64 covered_black = 0;

        for (int bi : bmoves) {
            u64 bx = 1ULL << bi;
            if (covered_black & bx) continue;

            u64 forced = 0;
            std::vector<u64> after_b;
            after_b.reserve(edges.size());
            u64 active_after = 0;
            u64 wwgt[64] = {0};
            bool dead = false;

            for (u64 e : edges) {
                u64 ne = e & ~bx;
                int c = popc(ne);
                if (c == 0) { dead = true; break; }
                if (c == 1) {
                    if (forced && forced != ne) { dead = true; break; }
                    forced = ne;
                }
                after_b.push_back(ne);
                active_after |= ne;
                u64 w = (c < 20) ? (1ULL << (20 - c)) : 1ULL;
                for (u64 t = ne; t; t &= t - 1) wwgt[ctz(t)] += w;
            }
            if (dead) return record_fail(key, depth_budget);

            // Instant Exact ES < 1.0 before White moves!
            if (use_es_after_b && es_safe_before_white(after_b)) {
                es_after_b_cuts++;
                covered_black |= bx;
                replies.emplace_back(bi, -1);
                next_ids.emplace_back(bi, get_es_white_leaf());
                continue;
            }

            // HSP Piling check: keep pure Paving here so HSP piling fires at 100% power!
            // Only fall back to hybrid_leaf if pure paving HSP fails (handled at child solve() or 1-ply).
            if (use_paving && use_hsp && !forced) {
                bool aborted = false;
                oracle.enable_hybrid_es_b0 = false;
                PavingResult pr1 = oracle.solve_limit(edges, 1, ~bx, ~bx, &aborted);
                if (pr1.ok) {
                    int wi = -1;
                    if (pr1.whites) {
                        wi = ctz(pr1.whites);
                    } else {
                        u64 cand = active_after & ~bx;
                        wi = cand ? ctz(cand) : (bi == 0 ? 1 : 0);
                    }
                    int leaf_id = (int)policy_nodes.size();
                    PolicyNode lpn;
                    lpn.kind = NodeKind::PAVING_LEAF;
                    lpn.pairs = pr1.pairs;
                    policy_nodes.push_back(std::move(lpn));

                    u64 used_mask = (1ULL << wi);
                    for (auto [u, v] : pr1.pairs) used_mask |= (1ULL << u) | (1ULL << v);

                    int piled = 0;
                    for (int bj : bmoves) {
                        u64 bjm = 1ULL << bj;
                        if (covered_black & bjm) continue;
                        if (!(used_mask & bjm)) {
                            covered_black |= bjm;
                            replies.emplace_back(bj, wi);
                            next_ids.emplace_back(bj, leaf_id);
                            piled++;
                        }
                    }
                    if (piled > 1) hsp_piled_moves += (piled - 1);
                    if (covered_black & bx) continue;
                }
            }

            // White move list with optional kappa guidance + White-side vertex domination
            std::vector<int> wmoves;
            if (forced) {
                wmoves.push_back(ctz(forced));
            } else {
                u64 kappa_hint = 0;
                bool tight_budget = false;
                if (use_paving && use_kappa_guide) {
                    int qlim = std::min(max_kappa_query, depth_budget);
                    PavingResult kpr;
                    oracle.enable_hybrid_es_b0 = false; // keep kappa_hint pure!
                    int kb = oracle.compute_kappa(after_b, 1, qlim, kpr, active_after);
                    if (kb > depth_budget && depth_budget < 64) {
                        kappa_prunes++;
                        return record_fail(key, depth_budget);
                    }
                    if (kb >= 1 && kb <= qlim) {
                        kappa_hint = kpr.whites;
                        if (kb == 1 && kpr.whites) {
                            int wi = ctz(kpr.whites);
                            int leaf_id = (int)policy_nodes.size();
                            PolicyNode lpn;
                            lpn.kind = NodeKind::PAVING_LEAF;
                            lpn.pairs = std::move(kpr.pairs);
                            policy_nodes.push_back(std::move(lpn));
                            covered_black |= bx;
                            replies.emplace_back(bi, wi);
                            next_ids.emplace_back(bi, leaf_id);
                            continue;
                        }
                        if (kb == depth_budget && depth_budget < 64) {
                            tight_budget = true;
                            u64 all_opt_w = kpr.whites;
                            u64 allow_w = active_after & ~all_opt_w;
                            while (allow_w) {
                                bool ab2 = false;
                                PavingResult r2 = oracle.solve_limit(after_b, kb, active_after, allow_w, &ab2);
                                if (ab2) { tight_budget = false; break; }
                                if (!r2.ok) break;
                                u64 nw = r2.whites & allow_w;
                                if (!nw) break;
                                all_opt_w |= nw;
                                allow_w &= ~nw;
                            }
                            kappa_hint = all_opt_w;
                        }
                    }
                }

                // White-side vertex domination filter
                u64 dom_skip = 0;
                if (use_white_dom && after_b.size() <= 64) {
                    u64 inc[64] = {0};
                    for (size_t ei = 0; ei < after_b.size(); ++ei) {
                        for (u64 t = after_b[ei]; t; t &= t - 1) {
                            inc[ctz(t)] |= (1ULL << ei);
                        }
                    }
                    int av[64], nav = 0;
                    for (u64 t = active_after; t; t &= t - 1) av[nav++] = ctz(t);
                    for (int i = 0; i < nav; ++i) {
                        int v = av[i];
                        u64 iv = inc[v];
                        for (int j = 0; j < nav; ++j) {
                            if (i == j) continue;
                            int u = av[j];
                            u64 iu = inc[u];
                            if ((iv & iu) == iv) {
                                if (iu != iv || u < v) {
                                    dom_skip |= (1ULL << v);
                                    white_dom_prunes++;
                                    break;
                                }
                            }
                        }
                    }
                }

                std::vector<int> hint_v, rest_v;
                for (u64 t = active_after & ~dom_skip; t; t &= t - 1) {
                    int v = ctz(t);
                    if (kappa_hint & (1ULL << v)) hint_v.push_back(v);
                    else if (!tight_budget) rest_v.push_back(v);
                }
                auto cmp = [&](int a, int b) { return wwgt[a] > wwgt[b]; };
                std::sort(hint_v.begin(), hint_v.end(), cmp);
                std::sort(rest_v.begin(), rest_v.end(), cmp);
                wmoves.reserve(hint_v.size() + rest_v.size());
                wmoves.insert(wmoves.end(), hint_v.begin(), hint_v.end());
                wmoves.insert(wmoves.end(), rest_v.begin(), rest_v.end());
            }

            int chosen_w = -1;
            int chosen_child = -1;
            int next_d = (depth_budget < 64) ? (depth_budget - 1) : 64;
            for (int wi : wmoves) {
                u64 wy = 1ULL << wi;
                std::vector<u64> nxt;
                nxt.reserve(after_b.size());
                for (u64 e : after_b) {
                    if (!(e & wy)) nxt.push_back(e);
                }
                if (!reduce_antichain(nxt)) continue;
                int cid = solve(nxt, next_d);
                if (cid == -2) return -2;
                if (cid >= 0) {
                    chosen_w = wi;
                    chosen_child = cid;
                    break;
                }
            }
            if (chosen_w < 0) return record_fail(key, depth_budget);
            covered_black |= bx;
            replies.emplace_back(bi, chosen_w);
            next_ids.emplace_back(bi, chosen_child);
        }

        int id = (int)policy_nodes.size();
        PolicyNode pn;
        pn.kind = NodeKind::INTERNAL;
        pn.replies = std::move(replies);
        pn.next_node_ids = std::move(next_ids);
        policy_nodes.push_back(std::move(pn));
        memo.emplace(std::move(key), id);
        return id;
    }

    void export_json(const std::string& path, int root_id, const std::vector<u64>& init_edges) const {
        std::vector<int> remap(policy_nodes.size(), -1);
        std::vector<int> order;
        std::vector<int> stack = {root_id};
        remap[root_id] = 0;
        order.push_back(root_id);
        auto push_cid = [&](int cid) {
            if (cid >= 0 && remap[cid] < 0) {
                remap[cid] = (int)order.size();
                order.push_back(cid);
                stack.push_back(cid);
            }
        };
        while (!stack.empty()) {
            int u = stack.back();
            stack.pop_back();
            const auto& pn = policy_nodes[u];
            if (pn.kind == NodeKind::INTERNAL) {
                for (auto [b, cid] : pn.next_node_ids) push_cid(cid);
            } else if (pn.kind == NodeKind::SPLIT_COMPS) {
                for (int cid : pn.comp_ids) push_cid(cid);
            } else if (pn.kind == NodeKind::PARTIAL_PAIR ||
                       pn.kind == NodeKind::EAGER_2LINE ||
                       pn.kind == NodeKind::SUBREGION_PEEL) {
                push_cid(pn.child1);
            } else if (pn.kind == NodeKind::CUT_VERTEX || pn.kind == NodeKind::BRIDGE_EDGE) {
                push_cid(pn.child1);
                push_cid(pn.child2);
            }
        }
        std::ofstream out(path);
        out << "{\n";
        out << "  \"n_cells\": " << n_cells << ",\n";
        out << "  \"duties\": [";
        for (size_t i = 0; i < init_edges.size(); ++i) {
            if (i) out << ", ";
            out << init_edges[i];
        }
        out << "],\n";
        out << "  \"root\": 0,\n";
        out << "  \"nodes\": [\n";
        for (size_t idx = 0; idx < order.size(); ++idx) {
            const auto& pn = policy_nodes[order[idx]];
            out << "    {";
            if (pn.kind == NodeKind::PAVING_LEAF) {
                out << "\"kind\": \"paving\", \"pairs\": [";
                for (size_t j = 0; j < pn.pairs.size(); ++j) {
                    if (j) out << ", ";
                    out << "[" << pn.pairs[j].first << ", " << pn.pairs[j].second << "]";
                }
                out << "]";
            } else if (pn.kind == NodeKind::HYBRID_LEAF) {
                out << "\"kind\": \"hybrid_leaf\", \"pairs\": [";
                for (size_t j = 0; j < pn.pairs.size(); ++j) {
                    if (j) out << ", ";
                    out << "[" << pn.pairs[j].first << ", " << pn.pairs[j].second << "]";
                }
                out << "]";
            } else if (pn.kind == NodeKind::ES_LEAF) {
                out << "\"kind\": \"es_leaf\"";
            } else if (pn.kind == NodeKind::ES_WHITE_LEAF) {
                out << "\"kind\": \"es_white_leaf\"";
            } else if (pn.kind == NodeKind::SUBREGION_PEEL) {
                out << "\"kind\": \"subregion_peel\", \"u_mask\": " << pn.aux_mask1
                    << ", \"pass_edges\": [";
                for (size_t j = 0; j < pn.aux_edges1.size(); ++j) {
                    if (j) out << ", ";
                    out << pn.aux_edges1[j];
                }
                out << "], \"local_kind\": \"" << (pn.aux_u ? "hybrid" : "es")
                    << "\", \"local_pairs\": [";
                for (size_t j = 0; j < pn.pairs.size(); ++j) {
                    if (j) out << ", ";
                    out << "[" << pn.pairs[j].first << ", " << pn.pairs[j].second << "]";
                }
                out << "], \"child\": " << remap[pn.child1];
            } else if (pn.kind == NodeKind::SPLIT_COMPS) {
                out << "\"kind\": \"split\", \"children\": [";
                for (size_t j = 0; j < pn.comp_ids.size(); ++j) {
                    if (j) out << ", ";
                    out << remap[pn.comp_ids[j]];
                }
                out << "]";
            } else if (pn.kind == NodeKind::PARTIAL_PAIR) {
                out << "\"kind\": \"partial_pair\", \"pairs\": [";
                for (size_t j = 0; j < pn.pairs.size(); ++j) {
                    if (j) out << ", ";
                    out << "[" << pn.pairs[j].first << ", " << pn.pairs[j].second << "]";
                }
                out << "], \"child\": " << remap[pn.child1];
            } else if (pn.kind == NodeKind::EAGER_2LINE) {
                out << "\"kind\": \"eager_2line\", \"s_white\": " << pn.aux_u
                    << ", \"s_black\": " << pn.aux_v
                    << ", \"child\": " << remap[pn.child1];
            } else if (pn.kind == NodeKind::CUT_VERTEX) {
                out << "\"kind\": \"cut_vertex\", \"v\": " << pn.aux_u
                    << ", \"normal_edges\": [";
                for (size_t j = 0; j < pn.aux_edges1.size(); ++j) {
                    if (j) out << ", ";
                    out << pn.aux_edges1[j];
                }
                out << "], \"child_normal\": " << remap[pn.child1]
                    << ", \"child_strong\": " << remap[pn.child2];
            } else if (pn.kind == NodeKind::BRIDGE_EDGE) {
                out << "\"kind\": \"bridge_edge\", \"edge\": " << pn.aux_mask1
                    << ", \"v_with_edge\": " << pn.aux_mask2
                    << ", \"child_with_edge\": " << remap[pn.child1]
                    << ", \"child_without_edge\": " << remap[pn.child2];
            } else {
                out << "\"kind\": \"internal\", \"replies\": {";
                for (size_t j = 0; j < pn.replies.size(); ++j) {
                    if (j) out << ", ";
                    int b = pn.replies[j].first;
                    int w = pn.replies[j].second;
                    int cid = remap[pn.next_node_ids[j].second];
                    out << "\"" << b << "\": [" << w << ", " << cid << "]";
                }
                out << "}";
            }
            out << "}" << (idx + 1 < order.size() ? "," : "") << "\n";
        }
        out << "  ]\n";
        out << "}\n";
    }
};

int main(int argc, char** argv) {
    std::string mode = "es_peel";
    std::string duties_str;
    std::string duties_file;
    std::string export_path;
    int n_cells = 16;
    int depth_budget = 64;
    uint64_t max_nodes = 2000000;
    size_t max_memo = 500000;
    int max_kappa_q = 4;
    uint64_t oracle_cap = 200;
    int decomp_min_edges = 6;
    int peel_max_u = 14;

    int f_es = -1, f_es_ab = -1, f_hyb = -1, f_ghyb = -1;
    int f_peel = -1, f_peel_hyb = -1, f_sel_peel = -1;
    int f_pp = -1, f_e2 = -1, f_wd = -1, f_cv = -1, f_be = -1;
    int f_paving = -1, f_hsp = -1, f_kg = -1, f_comp = -1;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--mode" && i + 1 < argc) mode = argv[++i];
        else if (a == "--n" && i + 1 < argc) n_cells = std::stoi(argv[++i]);
        else if (a == "--duties" && i + 1 < argc) duties_str = argv[++i];
        else if (a == "--duties-file" && i + 1 < argc) duties_file = argv[++i];
        else if (a == "--depth" && i + 1 < argc) depth_budget = std::stoi(argv[++i]);
        else if (a == "--max-nodes" && i + 1 < argc) max_nodes = std::stoull(argv[++i]);
        else if (a == "--max-memo" && i + 1 < argc) max_memo = std::stoull(argv[++i]);
        else if (a == "--max-kappa" && i + 1 < argc) max_kappa_q = std::stoi(argv[++i]);
        else if (a == "--oracle-cap" && i + 1 < argc) oracle_cap = std::stoull(argv[++i]);
        else if (a == "--decomp-min" && i + 1 < argc) decomp_min_edges = std::stoi(argv[++i]);
        else if (a == "--peel-max-u" && i + 1 < argc) peel_max_u = std::stoi(argv[++i]);
        else if (a == "--export" && i + 1 < argc) export_path = argv[++i];
        else if (a == "--es") f_es = 1;
        else if (a == "--no-es") f_es = 0;
        else if (a == "--es-ab") f_es_ab = 1;
        else if (a == "--no-es-ab") f_es_ab = 0;
        else if (a == "--hybrid") f_hyb = 1;
        else if (a == "--no-hybrid") f_hyb = 0;
        else if (a == "--greedy-hybrid") f_ghyb = 1;
        else if (a == "--no-greedy-hybrid") f_ghyb = 0;
        else if (a == "--peel") f_peel = 1;
        else if (a == "--no-peel") f_peel = 0;
        else if (a == "--peel-hybrid") f_peel_hyb = 1;
        else if (a == "--no-peel-hybrid") f_peel_hyb = 0;
        else if (a == "--selective-peel") f_sel_peel = 1;
        else if (a == "--no-selective-peel") f_sel_peel = 0;
        else if (a == "--pp") f_pp = 1;
        else if (a == "--no-pp") f_pp = 0;
        else if (a == "--e2") f_e2 = 1;
        else if (a == "--no-e2") f_e2 = 0;
        else if (a == "--wd") f_wd = 1;
        else if (a == "--no-wd") f_wd = 0;
        else if (a == "--cv") f_cv = 1;
        else if (a == "--no-cv") f_cv = 0;
        else if (a == "--be") f_be = 1;
        else if (a == "--no-be") f_be = 0;
        else if (a == "--no-paving") f_paving = 0;
        else if (a == "--no-hsp") f_hsp = 0;
        else if (a == "--no-kg") f_kg = 0;
        else if (a == "--kg") f_kg = 1;
        else if (a == "--no-comp") f_comp = 0;
    }

    std::vector<u64> duties;
    if (!duties_file.empty()) {
        std::ifstream fin(duties_file);
        u64 x;
        while (fin >> x) duties.push_back(x);
    } else if (!duties_str.empty()) {
        std::stringstream ss(duties_str);
        std::string tok;
        while (std::getline(ss, tok, ',')) {
            if (!tok.empty()) duties.push_back(std::stoull(tok));
        }
    }

    if (!reduce_antichain(duties)) {
        std::cout << "RESULT=BLACK (initial size<=1 duty)\n";
        return 0;
    }

    DefenseSolver solver;
    solver.n_cells = n_cells;
    solver.max_nodes = max_nodes;
    solver.max_memo = max_memo;
    solver.max_kappa_query = max_kappa_q;
    solver.oracle.node_cap = oracle_cap;
    solver.decomp_min_edges = decomp_min_edges;
    solver.peel_max_u = peel_max_u;

    if (mode == "czifra") {
        // Equivalent to original czifra_kappa_solver
        solver.use_hybrid_leaf = false;
        solver.use_greedy_hybrid = false;
        solver.use_subregion_peel = false;
        solver.use_peel_hybrid = false;
        solver.use_selective_peel = false;
    } else {
        // Default: full es_peel (Czifra + Hybrid Leaf + Full-Absorption Subregion Peeling)
        solver.use_hybrid_leaf = true;
        solver.use_greedy_hybrid = true;
        solver.use_subregion_peel = true;
        solver.use_peel_hybrid = true;
        solver.use_selective_peel = false;
    }

    if (f_es >= 0) solver.use_es_leaf = f_es;
    if (f_es_ab >= 0) solver.use_es_after_b = f_es_ab;
    if (f_hyb >= 0) solver.use_hybrid_leaf = f_hyb;
    if (f_ghyb >= 0) solver.use_greedy_hybrid = f_ghyb;
    if (f_peel >= 0) solver.use_subregion_peel = f_peel;
    if (f_peel_hyb >= 0) solver.use_peel_hybrid = f_peel_hyb;
    if (f_sel_peel >= 0) solver.use_selective_peel = f_sel_peel;
    if (f_pp >= 0) solver.use_partial_pair = f_pp;
    if (f_e2 >= 0) solver.use_eager_2line = f_e2;
    if (f_wd >= 0) solver.use_white_dom = f_wd;
    if (f_cv >= 0) solver.use_cut_vertex = f_cv;
    if (f_be >= 0) solver.use_bridge_edge = f_be;
    if (f_paving >= 0) solver.use_paving = f_paving;
    if (f_hsp >= 0) solver.use_hsp = f_hsp;
    if (f_kg >= 0) solver.use_kappa_guide = f_kg;
    if (f_comp >= 0) solver.use_comp_split = f_comp;

    auto t0 = std::chrono::steady_clock::now();
    int root_id = solver.solve(duties, depth_budget);
    auto t1 = std::chrono::steady_clock::now();
    double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();

    std::string status = (root_id >= 0) ? "WHITE" : (root_id == -2 ? "LIMIT" : "BLACK");
    std::cout << "MODE=" << mode
              << " RESULT=" << status
              << " nodes=" << solver.search_nodes
              << " memo=" << solver.memo.size()
              << " hits=" << solver.memo_hits
              << " pav=" << solver.paving_cuts
              << " hyb=" << solver.hybrid_cuts
              << " ghyb=" << solver.greedy_hybrid_cuts
              << " peel=" << solver.subregion_peels
              << " peel_hyb=" << solver.subregion_hybrid_peels
              << " sel_peel=" << solver.selective_peels
              << " es=" << solver.es_cuts
              << " es_ab=" << solver.es_after_b_cuts
              << " pp=" << solver.partial_pair_elims
              << " e2=" << solver.eager_2line_elims
              << " d2=" << solver.double_2line_prunes
              << " wd=" << solver.white_dom_prunes
              << " comp=" << solver.comp_splits
              << " cv=" << solver.cut_vertex_splits
              << " be=" << solver.bridge_edge_splits
              << " hsp=" << solver.hsp_piled_moves
              << " oracle=" << solver.oracle.calls
              << " ms=" << ms << "\n";

    if (root_id >= 0 && !export_path.empty()) {
        solver.export_json(export_path, root_id, duties);
        std::cout << "EXPORTED=" << export_path << "\n";
    }
    return 0;
}
