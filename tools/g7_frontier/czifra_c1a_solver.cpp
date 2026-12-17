// Track 40: Czifra-2021 + PavingOracle + HSP + 2-Connectivity Fusion Solver for Contract 1A (Triggered-Pass)
// 100% mathematically lossless reductions under active Triggered-Pass pairs T:
//   1. Instant Black-win: crossing 2-lines in E, or size-1 trigger {v} in T intersecting a 2-line in E.
//   2. O(|E|+|T|) ES_LEAF: when no size-1 trigger exists, ES(reduce_antichain(E U T)) < 0.5.
//   3. O(|E|+|T|) ES_WHITE_LEAF: after Black move b (not triggering PASS), ES(reduce_antichain_allow1(E' U T')) < 1.0.
//   4. PARTIAL_PAIR: fixed-point mutual domination over (E U T) — any pair {u,v} with inc_{E U T}(u) == inc_{E U T}(v).
//   5. EAGER_2LINE: 2-line {s_w, s_b} in E with deg_E(s_w) == 1 and {s_w, s_b} disjoint from V(T).
//   6. SPLIT_COMPS: connected components over E U T (drop components with empty E).
//   7. PAVING_LEAF & HSP Piling: when no size-1 trigger exists, PavingOracle on reduce_antichain(E U T).
//   8. Theorem IV.2 (CUT_VERTEX): cut vertex v of Levi(E U T) with v not in V(T).
//   9. Theorem IV.3 (BRIDGE_EDGE): bridge edge e* in E (not in T) of Levi(E U T).
//  10. WHITE_DOM: White-side vertex domination on joint incidence of (after_e U after_t).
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

static inline int popc(u64 x) { return __builtin_popcountll(x); }
static inline int ctz(u64 x) { return __builtin_ctzll(x); }

struct StateKey {
    std::vector<u64> e;
    std::vector<u64> t;
    bool operator==(const StateKey& o) const { return e == o.e && t == o.t; }
};

struct StateKeyHash {
    size_t operator()(const StateKey& sk) const noexcept {
        u64 h = 1469598103934665603ULL ^ sk.e.size() ^ (sk.t.size() << 16);
        for (u64 x : sk.e) h ^= x + 0x9e3779b97f4a7c15ULL + (h << 6) + (h >> 2);
        h ^= 0x517cc1b727220a95ULL;
        for (u64 x : sk.t) h ^= x + 0x9e3779b97f4a7c15ULL + (h << 6) + (h >> 2);
        return static_cast<size_t>(h);
    }
};

// Reduce edges to minimal antichain; returns false if any edge has popc <= 1.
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
            if ((x & y) == y) { sup = true; break; }
        }
        if (!sup) out.push_back(x);
    }
    edges.swap(out);
    return true;
}

// Reduce to minimal antichain allowing size-1 sets; returns false if any set is 0.
bool reduce_antichain_allow1(std::vector<u64>& edges) {
    if (edges.empty()) return true;
    std::sort(edges.begin(), edges.end(), [](u64 a, u64 b) {
        int pa = popc(a), pb = popc(b);
        if (pa != pb) return pa < pb;
        return a < b;
    });
    edges.erase(std::unique(edges.begin(), edges.end()), edges.end());
    if (edges[0] == 0) return false;
    std::vector<u64> out;
    out.reserve(edges.size());
    for (u64 x : edges) {
        bool sup = false;
        for (u64 y : out) {
            if ((x & y) == y) { sup = true; break; }
        }
        if (!sup) out.push_back(x);
    }
    edges.swap(out);
    return true;
}

void normalize_triggers(std::vector<u64>& trigs) {
    std::sort(trigs.begin(), trigs.end());
    trigs.erase(std::unique(trigs.begin(), trigs.end()), trigs.end());
}

struct Comp {
    std::vector<u64> e;
    std::vector<u64> t;
};

// Split (edges, trigs) into vertex-disjoint connected components over E U T.
std::vector<Comp> split_components_et(const std::vector<u64>& edges, const std::vector<u64>& trigs) {
    int me = (int)edges.size(), mt = (int)trigs.size();
    int total = me + mt;
    std::vector<Comp> comps;
    if (total <= 1) {
        if (me > 0) comps.push_back({edges, trigs});
        return comps;
    }
    std::vector<uint8_t> vis(total, 0);
    auto get_mask = [&](int idx) -> u64 {
        return (idx < me) ? edges[idx] : trigs[idx - me];
    };
    for (int i = 0; i < total; ++i) {
        if (vis[i]) continue;
        Comp cp;
        u64 mask = get_mask(i);
        vis[i] = 1;
        if (i < me) cp.e.push_back(edges[i]);
        else cp.t.push_back(trigs[i - me]);
        bool grew = true;
        while (grew) {
            grew = false;
            for (int j = 0; j < total; ++j) {
                if (!vis[j] && (get_mask(j) & mask)) {
                    vis[j] = 1;
                    mask |= get_mask(j);
                    if (j < me) cp.e.push_back(edges[j]);
                    else cp.t.push_back(trigs[j - me]);
                    grew = true;
                }
            }
        }
        if (!cp.e.empty()) {
            std::sort(cp.e.begin(), cp.e.end(), [](u64 a, u64 b) {
                int pa = popc(a), pb = popc(b);
                if (pa != pb) return pa < pb;
                return a < b;
            });
            normalize_triggers(cp.t);
            comps.push_back(std::move(cp));
        }
    }
    return comps;
}

std::vector<std::vector<u64>> split_components_e(const std::vector<u64>& edges) {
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

// ---------------- PavingOracle + kappa(P) ----------------
struct PavingResult {
    bool ok = false;
    u64 whites = 0;
    std::vector<std::pair<int, int>> pairs;
};

struct PavingOracle {
    uint64_t calls = 0;
    uint64_t bb_nodes = 0;
    uint64_t node_cap = 200;

    bool dfs(const std::vector<u64>& edges, u64 avail, u64 allow_white, int budget,
             u64& out_whites, std::vector<std::pair<int, int>>& out_pairs, bool& aborted) {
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

        if (cur.size() >= 4) {
            auto comps = split_components_e(cur);
            if (comps.size() >= 2) {
                if (budget == 0) {
                    std::vector<std::pair<int, int>> all_p;
                    for (const auto& c : comps) {
                        u64 sw = 0;
                        std::vector<std::pair<int, int>> sp;
                        if (!dfs(c, cur_avail, allow_white, 0, sw, sp, aborted)) return false;
                        all_p.insert(all_p.end(), sp.begin(), sp.end());
                    }
                    out_whites |= cur_whites;
                    out_pairs.insert(out_pairs.end(), cur_pairs.begin(), cur_pairs.end());
                    out_pairs.insert(out_pairs.end(), all_p.begin(), all_p.end());
                    return true;
                } else {
                    int rem_b = budget;
                    u64 sum_w = 0;
                    std::vector<std::pair<int, int>> all_p;
                    for (const auto& c : comps) {
                        bool ok_c = false;
                        for (int k = 0; k <= rem_b; ++k) {
                            u64 sw = 0;
                            std::vector<std::pair<int, int>> sp;
                            if (dfs(c, cur_avail, allow_white, k, sw, sp, aborted)) {
                                rem_b -= k;
                                sum_w |= sw;
                                all_p.insert(all_p.end(), sp.begin(), sp.end());
                                ok_c = true;
                                break;
                            }
                            if (aborted) return false;
                        }
                        if (!ok_c) return false;
                    }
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
            if (dfs(nxt, nxt_avail, allow_white, budget, sub_w, sub_p, aborted)) {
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
                if (dfs(nxt, nxt_avail, allow_white, budget - 1, sub_w, sub_p, aborted)) {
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
        res.ok = dfs(init, avail_mask, allow_white & avail_mask, limit, res.whites, res.pairs, aborted);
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

// ---------------- 2-Connectivity (Cut Vertex & Bridge Edge) on (E U T) ----------------
struct CutVertexSplitET {
    bool found = false;
    int cut_v = -1;
    std::vector<u64> e1, t1; // smaller side
    std::vector<u64> e2, t2; // larger side
};

struct BridgeEdgeSplitET {
    bool found = false;
    u64 bridge_e = 0;        // guaranteed in E (not T)
    u64 iso_mask = 0;
    std::vector<u64> e1, t1; // smaller side
    std::vector<u64> e2, t2; // larger side
    u64 v1_mask = 0;
    u64 v2_mask = 0;
};

// Find most balanced cut vertex v of Levi(E U T) such that v is NOT in V(T) and both sides have nonempty E.
CutVertexSplitET find_cut_vertex_et(const std::vector<u64>& edges, const std::vector<u64>& trigs) {
    CutVertexSplitET best;
    int me = (int)edges.size();
    int mt = (int)trigs.size();
    int m = me + mt;
    if (me < 2) return best;

    u64 uni = 0, tmask = 0;
    for (u64 e : edges) uni |= e;
    for (u64 tr : trigs) { uni |= tr; tmask |= tr; }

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
    auto get_item = [&](int idx) -> u64 { return (idx < me) ? edges[idx] : trigs[idx - me]; };
    for (int ei = 0; ei < m; ++ei) {
        u64 item = get_item(ei);
        int enode = nv + ei;
        for (u64 t = item; t; t &= t - 1) {
            int vid = v2id[ctz(t)];
            adj[vid].push_back(enode);
            adj[enode].push_back(vid);
        }
    }

    std::vector<int> disc(N, -1), low(N, -1), parent(N, -1), sub_e(N, 0);
    int timer = 0;
    int best_max_side = me;
    int best_cut_vid = -1;

    auto dfs = [&](auto&& self, int u) -> void {
        disc[u] = low[u] = timer++;
        sub_e[u] = (u >= nv && (u - nv) < me) ? 1 : 0;
        int children = 0;
        int detached_e = 0;
        bool is_ap = false;
        for (int w : adj[u]) {
            if (disc[w] == -1) {
                parent[w] = u;
                children++;
                self(self, w);
                sub_e[u] += sub_e[w];
                if (low[w] < low[u]) low[u] = low[w];
                if (u < nv) {
                    if (parent[u] == -1 && children > 1) is_ap = true;
                    if (parent[u] != -1 && low[w] >= disc[u]) {
                        is_ap = true;
                        detached_e += sub_e[w];
                    }
                }
            } else if (w != parent[u]) {
                if (disc[w] < low[u]) low[u] = disc[w];
            }
        }
        if (u < nv && is_ap && !(tmask & (1ULL << vlist[u]))) {
            int s1 = (parent[u] == -1) ? sub_e[adj[u][0]] : detached_e;
            int s2 = me - s1;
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
    std::vector<Comp> e_comps;
    for (int ei = 0; ei < m; ++ei) {
        int enode = nv + ei;
        if (vis[enode]) continue;
        Comp cp;
        std::vector<int> q = {enode};
        vis[enode] = 1;
        for (size_t qi = 0; qi < q.size(); ++qi) {
            int u = q[qi];
            if (u >= nv) {
                int idx = u - nv;
                if (idx < me) cp.e.push_back(edges[idx]);
                else cp.t.push_back(trigs[idx - me]);
            }
            for (int w : adj[u]) {
                if (!vis[w]) {
                    vis[w] = 1;
                    q.push_back(w);
                }
            }
        }
        if (!cp.e.empty() || !cp.t.empty()) e_comps.push_back(std::move(cp));
    }
    if (e_comps.size() < 2) return best;

    std::sort(e_comps.begin(), e_comps.end(), [](const Comp& a, const Comp& b) {
        return a.e.size() > b.e.size();
    });
    Comp s1, s2;
    for (auto& c : e_comps) {
        if (s1.e.size() <= s2.e.size()) {
            s1.e.insert(s1.e.end(), c.e.begin(), c.e.end());
            s1.t.insert(s1.t.end(), c.t.begin(), c.t.end());
        } else {
            s2.e.insert(s2.e.end(), c.e.begin(), c.e.end());
            s2.t.insert(s2.t.end(), c.t.begin(), c.t.end());
        }
    }
    if (s1.e.empty() || s2.e.empty()) return best;
    if (s1.e.size() > s2.e.size()) std::swap(s1, s2);

    auto sort_canon = [](std::vector<u64>& v) {
        std::sort(v.begin(), v.end(), [](u64 a, u64 b) {
            int pa = popc(a), pb = popc(b);
            if (pa != pb) return pa < pb;
            return a < b;
        });
    };
    sort_canon(s1.e); normalize_triggers(s1.t);
    sort_canon(s2.e); normalize_triggers(s2.t);

    best.found = true;
    best.cut_v = vlist[best_cut_vid];
    best.e1 = std::move(s1.e); best.t1 = std::move(s1.t);
    best.e2 = std::move(s2.e); best.t2 = std::move(s2.t);
    return best;
}

// Find most balanced nontrivial bridge edge e* in E (not in T) on Levi(E U T)
BridgeEdgeSplitET find_bridge_edge_et(const std::vector<u64>& edges, const std::vector<u64>& trigs) {
    BridgeEdgeSplitET best;
    int me = (int)edges.size();
    int mt = (int)trigs.size();
    int m = me + mt;
    if (me < 3) return best;

    u64 uni = 0;
    for (u64 e : edges) uni |= e;
    for (u64 tr : trigs) uni |= tr;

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
    auto get_item = [&](int idx) -> u64 { return (idx < me) ? edges[idx] : trigs[idx - me]; };
    for (int ei = 0; ei < m; ++ei) {
        u64 item = get_item(ei);
        int enode = nv + ei;
        for (u64 t = item; t; t &= t - 1) {
            int vid = v2id[ctz(t)];
            adj[vid].push_back(enode);
            adj[enode].push_back(vid);
        }
    }

    std::vector<int> disc(N, -1), low(N, -1), parent(N, -1), sub_e(N, 0);
    int timer = 0;
    int best_max_side = me;
    int best_bridge_ei = -1;

    auto dfs = [&](auto&& self, int u) -> void {
        disc[u] = low[u] = timer++;
        sub_e[u] = (u >= nv && (u - nv) < me) ? 1 : 0;
        int detached_e = 0;
        int nontrivial_child_comps = 0;
        bool is_ap = false;
        for (int w : adj[u]) {
            if (disc[w] == -1) {
                parent[w] = u;
                self(self, w);
                sub_e[u] += sub_e[w];
                if (low[w] < low[u]) low[u] = low[w];
                if (u >= nv && (u - nv) < me) {
                    if (parent[u] == -1) {
                        if (sub_e[w] > 0) nontrivial_child_comps++;
                        if (nontrivial_child_comps > 1) is_ap = true;
                    } else if (low[w] >= disc[u] && sub_e[w] > 0) {
                        is_ap = true;
                        detached_e += sub_e[w];
                    }
                }
            } else if (w != parent[u]) {
                if (disc[w] < low[u]) low[u] = disc[w];
            }
        }
        if (u >= nv && (u - nv) < me && is_ap) {
            int rem = me - 1;
            int s1 = (parent[u] == -1) ? sub_e[adj[u][0]] : detached_e;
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
    std::vector<std::pair<Comp, u64>> e_comps;
    for (int ei = 0; ei < m; ++ei) {
        if (ei == best_bridge_ei) continue;
        int enode = nv + ei;
        if (vis[enode]) continue;
        Comp cp;
        u64 vmask = 0;
        std::vector<int> q = {enode};
        vis[enode] = 1;
        for (size_t qi = 0; qi < q.size(); ++qi) {
            int u = q[qi];
            if (u >= nv) {
                int idx = u - nv;
                if (idx < me) cp.e.push_back(edges[idx]);
                else cp.t.push_back(trigs[idx - me]);
            } else {
                vmask |= (1ULL << vlist[u]);
            }
            for (int w : adj[u]) {
                if (!vis[w]) {
                    vis[w] = 1;
                    q.push_back(w);
                }
            }
        }
        e_comps.emplace_back(std::move(cp), vmask);
    }
    if (e_comps.size() < 2) return best;

    std::sort(e_comps.begin(), e_comps.end(), [](const auto& a, const auto& b) {
        return a.first.e.size() > b.first.e.size();
    });
    Comp s1, s2;
    u64 vm1 = 0, vm2 = 0;
    for (auto& [c, vm] : e_comps) {
        if (s1.e.size() <= s2.e.size()) {
            s1.e.insert(s1.e.end(), c.e.begin(), c.e.end());
            s1.t.insert(s1.t.end(), c.t.begin(), c.t.end());
            vm1 |= vm;
        } else {
            s2.e.insert(s2.e.end(), c.e.begin(), c.e.end());
            s2.t.insert(s2.t.end(), c.t.begin(), c.t.end());
            vm2 |= vm;
        }
    }
    if (s1.e.empty() || s2.e.empty()) return best;
    if (s1.e.size() > s2.e.size()) {
        std::swap(s1, s2);
        std::swap(vm1, vm2);
    }

    auto sort_canon = [](std::vector<u64>& v) {
        std::sort(v.begin(), v.end(), [](u64 a, u64 b) {
            int pa = popc(a), pb = popc(b);
            if (pa != pb) return pa < pb;
            return a < b;
        });
    };
    sort_canon(s1.e); normalize_triggers(s1.t);
    sort_canon(s2.e); normalize_triggers(s2.t);

    u64 be = edges[best_bridge_ei];
    best.found = true;
    best.bridge_e = be;
    best.iso_mask = be & ~(vm1 | vm2);
    best.e1 = std::move(s1.e); best.t1 = std::move(s1.t);
    best.e2 = std::move(s2.e); best.t2 = std::move(s2.t);
    best.v1_mask = vm1;
    best.v2_mask = vm2;
    return best;
}

// ---------------- Main Fusion Defense Solver ----------------
enum class NodeKind {
    PAVING_LEAF,
    ES_LEAF,
    ES_WHITE_LEAF,
    SPLIT_COMPS,
    PARTIAL_PAIR,
    EAGER_2LINE,
    CUT_VERTEX,
    BRIDGE_EDGE,
    INTERNAL
};

struct PolicyNode {
    NodeKind kind = NodeKind::INTERNAL;
    std::vector<std::pair<int, int>> pairs;
    std::vector<int> comp_ids;
    int child1 = -1;
    int child2 = -1;
    int aux_u = -1;
    int aux_v = -1;
    u64 aux_mask1 = 0;
    u64 aux_mask2 = 0;
    std::vector<u64> aux_edges1;
    std::vector<u64> aux_trigs1;
    // replies: (b, w) where w == -1 means TRIGGERED PASS, w == -2 means ES_WHITE_LEAF
    std::vector<std::pair<int, int>> replies;
    std::vector<std::pair<int, int>> next_node_ids;
};

struct CzifraC1ASolver {
    int n_cells = 32;
    bool use_paving = true;
    bool use_hsp = true;
    bool use_kappa_guide = false;
    bool use_es_leaf = true;
    bool use_es_after_b = true;
    bool use_comp_split = true;
    bool use_partial_pair = true;
    bool use_eager_2line = true;
    bool use_white_dom = true;
    bool use_cut_vertex = true;
    bool use_bridge_edge = true;
    int decomp_min_edges = 6;
    int max_kappa_query = 4;
    size_t max_memo = 500000;
    size_t max_policy_nodes = 2500000;
    uint64_t max_nodes = 2000000;
    double time_limit_sec = 30.0;

    uint64_t search_nodes = 0;
    uint64_t memo_hits = 0;
    uint64_t paving_cuts = 0;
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
    bool hit_limit = false;
    bool timed_out = false;
    std::chrono::steady_clock::time_point t_start;

    PavingOracle oracle;
    std::unordered_map<StateKey, int, StateKeyHash> memo;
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

    static bool es_safe_before_black(const std::vector<u64>& edges) {
        u64 total = 0;
        for (u64 e : edges) {
            int c = popc(e);
            if (c <= 1) return false;
            if (c < 40) {
                total += (1ULL << (40 - c));
                if (total >= (1ULL << 39)) return false;
            }
        }
        return true;
    }

    static bool es_safe_before_white(const std::vector<u64>& edges) {
        u64 total = 0;
        for (u64 e : edges) {
            int c = popc(e);
            if (c == 0) return false;
            if (c < 40) {
                total += (1ULL << (40 - c));
                if (total >= (1ULL << 40)) return false;
            }
        }
        return true;
    }

    // Theorem IV.1: two 2-lines in E sharing a vertex, OR a 1-trigger in T intersecting a 2-line in E.
    static bool has_instant_black_win(const std::vector<u64>& edges, const std::vector<u64>& trigs) {
        u64 trig1_mask = 0;
        for (u64 tr : trigs) {
            if (popc(tr) == 1) trig1_mask |= tr;
        }
        u64 seen2 = 0;
        for (u64 e : edges) {
            int c = popc(e);
            if (c > 2) break;
            if (c == 2) {
                if ((seen2 & e) || (trig1_mask & e)) return true;
                seen2 |= e;
            }
        }
        return false;
    }

    // Fixed-point mutual domination over joint hypergraph (E U T).
    // Any pair {u, v} with inc_{E U T}(u) == inc_{E U T}(v) is 100% lossless!
    static bool extract_mutual_dom_pairs_et(const std::vector<u64>& edges,
                                            const std::vector<u64>& trigs,
                                            std::vector<std::pair<int, int>>& out_pairs,
                                            std::vector<u64>& out_rem_e,
                                            std::vector<u64>& out_rem_t) {
        std::vector<u64> cur_e = edges;
        std::vector<u64> cur_t = trigs;
        out_pairs.clear();
        while (!cur_e.empty()) {
            int me = (int)cur_e.size();
            int mt = (int)cur_t.size();
            int m = me + mt;
            u64 uni = 0;
            for (u64 e : cur_e) uni |= e;
            for (u64 tr : cur_t) uni |= tr;
            int verts[64], nv = 0;
            for (u64 t = uni; t; t &= t - 1) verts[nv++] = ctz(t);
            if (nv < 2) break;

            bool found_any = false;
            u64 used_v = 0;

            if (m <= 64) {
                u64 inc[64] = {0};
                for (int i = 0; i < me; ++i) {
                    for (u64 t = cur_e[i]; t; t &= t - 1) inc[ctz(t)] |= (1ULL << i);
                }
                for (int i = 0; i < mt; ++i) {
                    for (u64 t = cur_t[i]; t; t &= t - 1) inc[ctz(t)] |= (1ULL << (me + i));
                }
                u64 killed_mask = 0;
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
                            killed_mask |= iu;
                            out_pairs.emplace_back(u, v);
                            found_any = true;
                            break;
                        }
                    }
                }
                if (!found_any) break;
                std::vector<u64> nxt_e, nxt_t;
                nxt_e.reserve(me);
                nxt_t.reserve(mt);
                for (int i = 0; i < me; ++i) {
                    if (!(killed_mask & (1ULL << i))) nxt_e.push_back(cur_e[i]);
                }
                for (int i = 0; i < mt; ++i) {
                    if (!(killed_mask & (1ULL << (me + i)))) nxt_t.push_back(cur_t[i]);
                }
                cur_e.swap(nxt_e);
                cur_t.swap(nxt_t);
            } else {
                std::vector<u64> h(64, 0);
                std::vector<int> deg(64, 0);
                auto add_item = [&](int idx, u64 mask) {
                    u64 mix = (u64)(idx + 1) * 0x9e3779b97f4a7c15ULL;
                    for (u64 t = mask; t; t &= t - 1) {
                        int v = ctz(t);
                        h[v] ^= mix;
                        deg[v]++;
                    }
                };
                for (int i = 0; i < me; ++i) add_item(i, cur_e[i]);
                for (int i = 0; i < mt; ++i) add_item(me + i, cur_t[i]);

                std::vector<uint8_t> killed_e(me, 0), killed_t(mt, 0);
                for (int i = 0; i < nv; ++i) {
                    int u = verts[i];
                    if (used_v & (1ULL << u)) continue;
                    for (int j = i + 1; j < nv; ++j) {
                        int v = verts[j];
                        if (used_v & (1ULL << v)) continue;
                        if (deg[u] == deg[v] && h[u] == h[v]) {
                            u64 pm = (1ULL << u) | (1ULL << v);
                            bool eq = true;
                            for (int ei = 0; ei < me; ++ei) {
                                u64 hit = cur_e[ei] & pm;
                                if (hit && hit != pm) { eq = false; break; }
                            }
                            if (eq) {
                                for (int ti = 0; ti < mt; ++ti) {
                                    u64 hit = cur_t[ti] & pm;
                                    if (hit && hit != pm) { eq = false; break; }
                                }
                            }
                            if (eq) {
                                used_v |= pm;
                                for (int ei = 0; ei < me; ++ei) if (cur_e[ei] & pm) killed_e[ei] = 1;
                                for (int ti = 0; ti < mt; ++ti) if (cur_t[ti] & pm) killed_t[ti] = 1;
                                out_pairs.emplace_back(u, v);
                                found_any = true;
                                break;
                            }
                        }
                    }
                }
                if (!found_any) break;
                std::vector<u64> nxt_e, nxt_t;
                nxt_e.reserve(me);
                nxt_t.reserve(mt);
                for (int i = 0; i < me; ++i) if (!killed_e[i]) nxt_e.push_back(cur_e[i]);
                for (int i = 0; i < mt; ++i) if (!killed_t[i]) nxt_t.push_back(cur_t[i]);
                cur_e.swap(nxt_e);
                cur_t.swap(nxt_t);
            }
        }
        if (out_pairs.empty()) return false;
        out_rem_e = std::move(cur_e);
        out_rem_t = std::move(cur_t);
        return true;
    }

    int solve(const std::vector<u64>& edges, const std::vector<u64>& trigs, int forced_root_move = -1) {
        if (edges.empty()) {
            int id = (int)policy_nodes.size();
            PolicyNode pn;
            pn.kind = NodeKind::PAVING_LEAF;
            policy_nodes.push_back(std::move(pn));
            return id;
        }
        if (++search_nodes > max_nodes || policy_nodes.size() >= max_policy_nodes) {
            hit_limit = true;
            return -2;
        }
        if ((search_nodes & 4095) == 0) {
            double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t_start).count();
            if (dt >= time_limit_sec) {
                timed_out = true;
                hit_limit = true;
                return -2;
            }
        }

        StateKey key{edges, trigs};
        auto put_memo = [&](int val) {
            if (forced_root_move < 0 && memo.size() < max_memo) {
                memo.emplace(key, val);
            }
        };
        if (forced_root_move < 0) {
            auto it = memo.find(key);
            if (it != memo.end()) {
                memo_hits++;
                return it->second;
            }
        }

        // Only apply whole-state reductions when not restricting root move
        if (forced_root_move < 0) {
            // 0. Instant Black-win (crossing 2-lines or 1-trigger on 2-line)
            if (has_instant_black_win(edges, trigs)) {
                double_2line_prunes++;
                put_memo(-1);
                return -1;
            }

            bool has_trig1 = false;
            u64 tmask = 0;
            for (u64 tr : trigs) {
                tmask |= tr;
                if (popc(tr) == 1) has_trig1 = true;
            }

            // 1. O(|E|+|T|) ES_LEAF when no 1-trigger exists
            if (use_es_leaf && !has_trig1) {
                std::vector<u64> aug = edges;
                for (u64 tr : trigs) aug.push_back(tr);
                if (reduce_antichain(aug) && es_safe_before_black(aug)) {
                    es_cuts++;
                    int id = (int)policy_nodes.size();
                    PolicyNode pn;
                    pn.kind = NodeKind::ES_LEAF;
                    policy_nodes.push_back(std::move(pn));
                    put_memo(id);
                    return id;
                }
            }

            // 2. Mutual-domination partial pairing elimination over E U T
            if (use_partial_pair) {
                std::vector<std::pair<int, int>> ppairs;
                std::vector<u64> rem_e, rem_t;
                if (extract_mutual_dom_pairs_et(edges, trigs, ppairs, rem_e, rem_t)) {
                    partial_pair_elims++;
                    int cid = solve(rem_e, rem_t);
                    if (cid == -2) return -2;
                    if (cid < 0) {
                        put_memo(-1);
                        return -1;
                    }
                    int id = (int)policy_nodes.size();
                    PolicyNode pn;
                    pn.kind = NodeKind::PARTIAL_PAIR;
                    pn.pairs = std::move(ppairs);
                    pn.child1 = cid;
                    policy_nodes.push_back(std::move(pn));
                    put_memo(id);
                    return id;
                }
            }

            // 3. Eager 2-line domination (only if 2-line is completely disjoint from V(T) and deg_E(s_w) == 1)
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
                        if (e & tmask) continue; // Soundness: must not touch any active trigger!
                        u64 d1 = e & deg1;
                        if (d1) {
                            int s_w = ctz(d1);
                            int s_b = ctz(e & ~(1ULL << s_w));
                            u64 bmask = 1ULL << s_b;
                            std::vector<u64> nxt_e;
                            nxt_e.reserve(edges.size());
                            for (u64 ee : edges) {
                                if (ee == e) continue;
                                nxt_e.push_back(ee & ~bmask);
                            }
                            eager_2line_elims++;
                            if (!reduce_antichain(nxt_e)) {
                                put_memo(-1);
                                return -1;
                            }
                            int cid = solve(nxt_e, trigs);
                            if (cid == -2) return -2;
                            if (cid < 0) {
                                put_memo(-1);
                                return -1;
                            }
                            int id = (int)policy_nodes.size();
                            PolicyNode pn;
                            pn.kind = NodeKind::EAGER_2LINE;
                            pn.aux_u = s_w;
                            pn.aux_v = s_b;
                            pn.child1 = cid;
                            policy_nodes.push_back(std::move(pn));
                            put_memo(id);
                            return id;
                        }
                    }
                }
            }

            // 4. Connected-component split over E U T
            if (use_comp_split && edges.size() + trigs.size() >= 2) {
                auto comps = split_components_et(edges, trigs);
                if (comps.size() >= 2) {
                    comp_splits++;
                    std::sort(comps.begin(), comps.end(), [](const Comp& a, const Comp& b) {
                        if (a.e.size() != b.e.size()) return a.e.size() < b.e.size();
                        if (a.t.size() != b.t.size()) return a.t.size() < b.t.size();
                        return a.e[0] < b.e[0];
                    });
                    std::vector<int> cids;
                    cids.reserve(comps.size());
                    for (const auto& c : comps) {
                        int cid = solve(c.e, c.t);
                        if (cid == -2) return -2;
                        if (cid < 0) {
                            put_memo(-1);
                            return -1;
                        }
                        cids.push_back(cid);
                    }
                    int id = (int)policy_nodes.size();
                    PolicyNode pn;
                    pn.kind = NodeKind::SPLIT_COMPS;
                    pn.comp_ids = std::move(cids);
                    policy_nodes.push_back(std::move(pn));
                    put_memo(id);
                    return id;
                }
            }

            // 5. Instant kappa(E U T) == 0 Paving leaf cut (when no 1-trigger exists)
            if (use_paving && !has_trig1) {
                std::vector<u64> aug = edges;
                for (u64 tr : trigs) aug.push_back(tr);
                if (reduce_antichain(aug)) {
                    bool aborted = false;
                    PavingResult pr = oracle.solve_limit(aug, 0, ~0ULL, ~0ULL, &aborted);
                    if (pr.ok) {
                        paving_cuts++;
                        int id = (int)policy_nodes.size();
                        PolicyNode pn;
                        pn.kind = NodeKind::PAVING_LEAF;
                        pn.pairs = std::move(pr.pairs);
                        policy_nodes.push_back(std::move(pn));
                        put_memo(id);
                        return id;
                    }
                }
            }

            // 6. Theorem IV.2 (Cut Vertex, v not in V(T)) & Theorem IV.3 (Bridge Edge, e* in E)
            if ((int)edges.size() >= decomp_min_edges) {
                if (use_cut_vertex) {
                    auto cv = find_cut_vertex_et(edges, trigs);
                    if (cv.found) {
                        cut_vertex_splits++;
                        u64 vm = 1ULL << cv.cut_v;
                        int c1_norm = solve(cv.e1, cv.t1);
                        if (c1_norm == -2) return -2;
                        if (c1_norm < 0) {
                            put_memo(-1);
                            return -1;
                        }
                        std::vector<u64> e1_str;
                        e1_str.reserve(cv.e1.size());
                        for (u64 e : cv.e1) e1_str.push_back(e & ~vm);
                        int c1_str = -1;
                        if (reduce_antichain(e1_str)) {
                            c1_str = solve(e1_str, cv.t1);
                            if (c1_str == -2) return -2;
                        }
                        if (c1_str >= 0) {
                            int c2_norm = solve(cv.e2, cv.t2);
                            if (c2_norm == -2) return -2;
                            if (c2_norm < 0) {
                                put_memo(-1);
                                return -1;
                            }
                            int id = (int)policy_nodes.size();
                            PolicyNode pn;
                            pn.kind = NodeKind::CUT_VERTEX;
                            pn.aux_u = cv.cut_v;
                            pn.aux_edges1 = std::move(cv.e2);
                            pn.aux_trigs1 = std::move(cv.t2);
                            pn.child1 = c2_norm;
                            pn.child2 = c1_str;
                            policy_nodes.push_back(std::move(pn));
                            put_memo(id);
                            return id;
                        } else {
                            std::vector<u64> e2_str;
                            e2_str.reserve(cv.e2.size());
                            for (u64 e : cv.e2) e2_str.push_back(e & ~vm);
                            int c2_str = -1;
                            if (reduce_antichain(e2_str)) {
                                c2_str = solve(e2_str, cv.t2);
                                if (c2_str == -2) return -2;
                            }
                            if (c2_str < 0) {
                                put_memo(-1);
                                return -1;
                            }
                            int id = (int)policy_nodes.size();
                            PolicyNode pn;
                            pn.kind = NodeKind::CUT_VERTEX;
                            pn.aux_u = cv.cut_v;
                            pn.aux_edges1 = std::move(cv.e1);
                            pn.aux_trigs1 = std::move(cv.t1);
                            pn.child1 = c1_norm;
                            pn.child2 = c2_str;
                            policy_nodes.push_back(std::move(pn));
                            put_memo(id);
                            return id;
                        }
                    }
                }

                if (use_bridge_edge) {
                    auto be = find_bridge_edge_et(edges, trigs);
                    if (be.found) {
                        bridge_edge_splits++;
                        int c1_no = solve(be.e1, be.t1);
                        if (c1_no == -2) return -2;
                        if (c1_no < 0) {
                            put_memo(-1);
                            return -1;
                        }

                        u64 v1_full = be.v1_mask | be.iso_mask;
                        u64 b1 = be.bridge_e & v1_full;
                        int c1_with = -1;
                        if (popc(b1) >= 2) {
                            std::vector<u64> e1_with = be.e1;
                            e1_with.push_back(b1);
                            if (reduce_antichain(e1_with)) {
                                c1_with = solve(e1_with, be.t1);
                                if (c1_with == -2) return -2;
                            }
                        }
                        if (c1_with >= 0) {
                            int c2_no = solve(be.e2, be.t2);
                            if (c2_no == -2) return -2;
                            if (c2_no < 0) {
                                put_memo(-1);
                                return -1;
                            }
                            int id = (int)policy_nodes.size();
                            PolicyNode pn;
                            pn.kind = NodeKind::BRIDGE_EDGE;
                            pn.aux_mask1 = be.bridge_e;
                            pn.aux_mask2 = v1_full;
                            pn.child1 = c1_with;
                            pn.child2 = c2_no;
                            policy_nodes.push_back(std::move(pn));
                            put_memo(id);
                            return id;
                        } else {
                            u64 v2_full = be.v2_mask | be.iso_mask;
                            u64 b2 = be.bridge_e & v2_full;
                            int c2_with = -1;
                            if (popc(b2) >= 2) {
                                std::vector<u64> e2_with = be.e2;
                                e2_with.push_back(b2);
                                if (reduce_antichain(e2_with)) {
                                    c2_with = solve(e2_with, be.t2);
                                    if (c2_with == -2) return -2;
                                }
                            }
                            if (c2_with < 0) {
                                put_memo(-1);
                                return -1;
                            }
                            int id = (int)policy_nodes.size();
                            PolicyNode pn;
                            pn.kind = NodeKind::BRIDGE_EDGE;
                            pn.aux_mask1 = be.bridge_e;
                            pn.aux_mask2 = v2_full;
                            pn.child1 = c2_with;
                            pn.child2 = c1_no;
                            policy_nodes.push_back(std::move(pn));
                            put_memo(id);
                            return id;
                        }
                    }
                }
            }
        }

        // 7. Branch on Black moves
        bool has_trig1 = false;
        for (u64 tr : trigs) if (popc(tr) == 1) has_trig1 = true;

        std::vector<int> bmoves;
        if (forced_root_move >= 0) {
            bmoves.push_back(forced_root_move);
        } else {
            u64 uni = 0;
            u64 wgt[64] = {0};
            for (u64 e : edges) {
                uni |= e;
                int c = popc(e);
                u64 w = (c < 20) ? (1ULL << (20 - c)) : 1ULL;
                for (u64 x = e; x; x &= x - 1) wgt[ctz(x)] += w;
            }
            for (u64 tr : trigs) {
                uni |= tr;
                int c = popc(tr);
                u64 w = (c == 1) ? (1ULL << 19) : (1ULL << 17);
                for (u64 x = tr; x; x &= x - 1) wgt[ctz(x)] += w;
            }
            bmoves.reserve(popc(uni));
            for (u64 x = uni; x; x &= x - 1) bmoves.push_back(ctz(x));
            std::sort(bmoves.begin(), bmoves.end(), [&](int a, int b) { return wgt[a] > wgt[b]; });
        }

        // Prepare aug_root for HSP Piling (valid only when !has_trig1 and forced_root_move < 0)
        std::vector<u64> aug_root;
        bool aug_root_ready = false;

        std::vector<std::pair<int, int>> replies;
        std::vector<std::pair<int, int>> next_ids;
        replies.reserve(bmoves.size());
        next_ids.reserve(bmoves.size());
        u64 covered_black = 0;

        for (int bi : bmoves) {
            u64 bx = 1ULL << bi;
            if (covered_black & bx) continue;

            // Update edges
            u64 forced = 0;
            std::vector<u64> after_e;
            after_e.reserve(edges.size());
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
                after_e.push_back(ne);
                active_after |= ne;
                u64 w = (c < 20) ? (1ULL << (20 - c)) : 1ULL;
                for (u64 x = ne; x; x &= x - 1) wwgt[ctz(x)] += w;
            }
            if (dead) {
                if (forced_root_move < 0) put_memo(-1);
                return -1;
            }

            // Update triggers
            bool triggered = false;
            std::vector<u64> after_t;
            after_t.reserve(trigs.size());
            for (u64 tr : trigs) {
                if (tr & bx) {
                    u64 rem = tr & ~bx;
                    if (rem == 0) {
                        triggered = true;
                    } else {
                        after_t.push_back(rem);
                        active_after |= rem;
                        wwgt[ctz(rem)] += (1ULL << 18);
                    }
                } else {
                    after_t.push_back(tr);
                    active_after |= tr;
                    int c = popc(tr);
                    u64 w = (c == 1) ? (1ULL << 18) : (1ULL << 16);
                    for (u64 x = tr; x; x &= x - 1) wwgt[ctz(x)] += w;
                }
            }

            if (triggered) {
                // White MUST PASS!
                if (forced || !reduce_antichain(after_e)) {
                    if (forced_root_move < 0) put_memo(-1);
                    return -1;
                }
                normalize_triggers(after_t);
                int cid = solve(after_e, after_t);
                if (cid == -2) return -2;
                if (cid < 0) {
                    if (forced_root_move < 0) put_memo(-1);
                    return -1;
                }
                covered_black |= bx;
                replies.emplace_back(bi, -1); // -1 = TRIGGERED PASS
                next_ids.emplace_back(bi, cid);
                continue;
            }

            // Instant ES < 1.0 before White moves (on after_e U after_t)!
            if (use_es_after_b) {
                std::vector<u64> aug_after = after_e;
                for (u64 tr : after_t) aug_after.push_back(tr);
                if (reduce_antichain_allow1(aug_after) && es_safe_before_white(aug_after)) {
                    es_after_b_cuts++;
                    covered_black |= bx;
                    replies.emplace_back(bi, -2); // -2 = ES_WHITE_LEAF
                    next_ids.emplace_back(bi, get_es_white_leaf());
                    continue;
                }
            }

            // HSP Piling check (valid when !has_trig1 and !forced and forced_root_move < 0)
            if (use_paving && use_hsp && !has_trig1 && !forced && forced_root_move < 0) {
                if (!aug_root_ready) {
                    aug_root = edges;
                    for (u64 tr : trigs) aug_root.push_back(tr);
                    aug_root_ready = reduce_antichain(aug_root);
                }
                if (aug_root_ready) {
                    bool aborted = false;
                    PavingResult pr1 = oracle.solve_limit(aug_root, 1, ~bx, ~bx, &aborted);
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
            }

            // Normal White turn: move ordering + White-side vertex domination on (after_e U after_t)
            std::vector<int> wmoves;
            if (forced) {
                wmoves.push_back(ctz(forced));
            } else {
                u64 kappa_hint = 0;
                if (use_paving && use_kappa_guide && !has_trig1) {
                    std::vector<u64> aug_after = after_e;
                    for (u64 tr : after_t) aug_after.push_back(tr);
                    if (reduce_antichain_allow1(aug_after)) {
                        PavingResult kpr;
                        int kb = oracle.compute_kappa(aug_after, 1, max_kappa_query, kpr, active_after);
                        if (kb >= 1 && kb <= max_kappa_query) {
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
                        }
                    }
                }

                // White-side vertex domination over joint (after_e U after_t)
                u64 dom_skip = 0;
                size_t tot_items = after_e.size() + after_t.size();
                if (use_white_dom && tot_items <= 64) {
                    u64 inc[64] = {0};
                    for (size_t ei = 0; ei < after_e.size(); ++ei) {
                        for (u64 t = after_e[ei]; t; t &= t - 1) inc[ctz(t)] |= (1ULL << ei);
                    }
                    size_t off = after_e.size();
                    for (size_t ti = 0; ti < after_t.size(); ++ti) {
                        for (u64 t = after_t[ti]; t; t &= t - 1) inc[ctz(t)] |= (1ULL << (off + ti));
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
                    else rest_v.push_back(v);
                }
                auto cmp = [&](int a, int b) { return wwgt[a] > wwgt[b]; };
                std::sort(hint_v.begin(), hint_v.end(), cmp);
                std::sort(rest_v.begin(), rest_v.end(), cmp);
                wmoves.reserve(hint_v.size() + rest_v.size());
                wmoves.insert(wmoves.end(), hint_v.begin(), hint_v.end());
                wmoves.insert(wmoves.end(), rest_v.begin(), rest_v.end());
            }

            int chosen_w = -1;
            int chosen_cid = -1;
            for (int wi : wmoves) {
                u64 wy = 1ULL << wi;
                std::vector<u64> nxt_e;
                nxt_e.reserve(after_e.size());
                for (u64 e : after_e) {
                    if (!(e & wy)) nxt_e.push_back(e);
                }
                if (!reduce_antichain(nxt_e)) continue;
                std::vector<u64> nxt_t;
                nxt_t.reserve(after_t.size());
                for (u64 tr : after_t) {
                    if (!(tr & wy)) nxt_t.push_back(tr);
                }
                normalize_triggers(nxt_t);
                int cid = solve(nxt_e, nxt_t);
                if (cid == -2) return -2;
                if (cid >= 0) {
                    chosen_w = wi;
                    chosen_cid = cid;
                    break;
                }
            }
            if (chosen_w < 0) {
                if (forced_root_move < 0) put_memo(-1);
                return -1;
            }
            covered_black |= bx;
            replies.emplace_back(bi, chosen_w);
            next_ids.emplace_back(bi, chosen_cid);
        }

        int id = (int)policy_nodes.size();
        PolicyNode pn;
        pn.kind = NodeKind::INTERNAL;
        pn.replies = std::move(replies);
        pn.next_node_ids = std::move(next_ids);
        policy_nodes.push_back(std::move(pn));
        if (forced_root_move < 0) put_memo(id);
        return id;
    }

    void export_json(const std::string& path, int root_id,
                     const std::vector<u64>& init_e, const std::vector<u64>& init_t,
                     int root_move = -1) const {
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
            int u = stack.back(); stack.pop_back();
            const auto& pn = policy_nodes[u];
            if (pn.kind == NodeKind::INTERNAL) {
                for (auto [b, cid] : pn.next_node_ids) push_cid(cid);
            } else if (pn.kind == NodeKind::SPLIT_COMPS) {
                for (int cid : pn.comp_ids) push_cid(cid);
            } else if (pn.kind == NodeKind::PARTIAL_PAIR || pn.kind == NodeKind::EAGER_2LINE) {
                push_cid(pn.child1);
            } else if (pn.kind == NodeKind::CUT_VERTEX || pn.kind == NodeKind::BRIDGE_EDGE) {
                push_cid(pn.child1);
                push_cid(pn.child2);
            }
        }
        std::ofstream out(path);
        out << "{\n  \"n_cells\": " << n_cells << ",\n";
        if (root_move >= 0) out << "  \"root_move\": " << root_move << ",\n";
        out << "  \"duties\": [";
        for (size_t i = 0; i < init_e.size(); ++i) out << (i ? ", " : "") << init_e[i];
        out << "],\n  \"triggers\": [";
        for (size_t i = 0; i < init_t.size(); ++i) out << (i ? ", " : "") << init_t[i];
        out << "],\n  \"root\": 0,\n  \"nodes\": [\n";
        for (size_t idx = 0; idx < order.size(); ++idx) {
            const auto& pn = policy_nodes[order[idx]];
            out << "    {";
            if (pn.kind == NodeKind::PAVING_LEAF) {
                out << "\"kind\": \"paving\", \"pairs\": [";
                for (size_t j = 0; j < pn.pairs.size(); ++j)
                    out << (j ? ", " : "") << "[" << pn.pairs[j].first << ", " << pn.pairs[j].second << "]";
                out << "]";
            } else if (pn.kind == NodeKind::ES_LEAF) {
                out << "\"kind\": \"es_leaf\"";
            } else if (pn.kind == NodeKind::ES_WHITE_LEAF) {
                out << "\"kind\": \"es_white_leaf\"";
            } else if (pn.kind == NodeKind::SPLIT_COMPS) {
                out << "\"kind\": \"split\", \"children\": [";
                for (size_t j = 0; j < pn.comp_ids.size(); ++j)
                    out << (j ? ", " : "") << remap[pn.comp_ids[j]];
                out << "]";
            } else if (pn.kind == NodeKind::PARTIAL_PAIR) {
                out << "\"kind\": \"partial_pair\", \"pairs\": [";
                for (size_t j = 0; j < pn.pairs.size(); ++j)
                    out << (j ? ", " : "") << "[" << pn.pairs[j].first << ", " << pn.pairs[j].second << "]";
                out << "], \"child\": " << remap[pn.child1];
            } else if (pn.kind == NodeKind::EAGER_2LINE) {
                out << "\"kind\": \"eager_2line\", \"s_white\": " << pn.aux_u
                    << ", \"s_black\": " << pn.aux_v
                    << ", \"child\": " << remap[pn.child1];
            } else if (pn.kind == NodeKind::CUT_VERTEX) {
                out << "\"kind\": \"cut_vertex\", \"v\": " << pn.aux_u
                    << ", \"normal_edges\": [";
                for (size_t j = 0; j < pn.aux_edges1.size(); ++j)
                    out << (j ? ", " : "") << pn.aux_edges1[j];
                out << "], \"normal_triggers\": [";
                for (size_t j = 0; j < pn.aux_trigs1.size(); ++j)
                    out << (j ? ", " : "") << pn.aux_trigs1[j];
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
                    int b = pn.replies[j].first, w = pn.replies[j].second;
                    int cid = remap[pn.next_node_ids[j].second];
                    out << (j ? ", " : "") << "\"" << b << "\": [" << w << ", " << cid << "]";
                }
                out << "}";
            }
            out << "}" << (idx + 1 < order.size() ? "," : "") << "\n";
        }
        out << "  ]\n}\n";
    }
};

static std::vector<u64> parse_u64_list(const std::string& s) {
    std::vector<u64> out;
    size_t pos = 0;
    while (pos < s.size()) {
        size_t comma = s.find(',', pos);
        if (comma == std::string::npos) comma = s.size();
        if (comma > pos) out.push_back(std::stoull(s.substr(pos, comma - pos)));
        pos = comma + 1;
    }
    return out;
}

int main(int argc, char** argv) {
    int n_cells = 32;
    uint64_t max_nodes = 2000000;
    size_t max_memo = 500000;
    double time_limit = 30.0;
    uint64_t oracle_cap = 200;
    int decomp_min_edges = 6;
    int max_kappa_q = 4;
    int root_move = -1;
    std::string duties_str, trig_str, export_path;

    int f_es = -1, f_es_ab = -1, f_pp = -1, f_e2 = -1, f_wd = -1, f_cv = -1, f_be = -1;
    int f_paving = -1, f_hsp = -1, f_kg = -1, f_comp = -1;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--n" && i + 1 < argc) n_cells = std::stoi(argv[++i]);
        else if (a == "--duties" && i + 1 < argc) duties_str = argv[++i];
        else if (a == "--triggers" && i + 1 < argc) trig_str = argv[++i];
        else if (a == "--root-move" && i + 1 < argc) root_move = std::stoi(argv[++i]);
        else if (a == "--max-nodes" && i + 1 < argc) max_nodes = std::stoull(argv[++i]);
        else if (a == "--max-memo" && i + 1 < argc) max_memo = std::stoull(argv[++i]);
        else if (a == "--time-limit" && i + 1 < argc) time_limit = std::stod(argv[++i]);
        else if (a == "--oracle-cap" && i + 1 < argc) oracle_cap = std::stoull(argv[++i]);
        else if (a == "--decomp-min" && i + 1 < argc) decomp_min_edges = std::stoi(argv[++i]);
        else if (a == "--max-kappa" && i + 1 < argc) max_kappa_q = std::stoi(argv[++i]);
        else if (a == "--export" && i + 1 < argc) export_path = argv[++i];
        else if (a == "--es") f_es = 1;
        else if (a == "--no-es") f_es = 0;
        else if (a == "--es-ab") f_es_ab = 1;
        else if (a == "--no-es-ab") f_es_ab = 0;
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
        else if (a == "--kg") f_kg = 1;
        else if (a == "--no-kg") f_kg = 0;
        else if (a == "--no-comp") f_comp = 0;
    }

    auto duties = parse_u64_list(duties_str);
    auto trigs = parse_u64_list(trig_str);
    if (!reduce_antichain(duties)) {
        std::cout << "RESULT=BLACK (initial size<=1 duty)\n";
        return 0;
    }
    normalize_triggers(trigs);

    CzifraC1ASolver S;
    S.n_cells = n_cells;
    S.max_nodes = max_nodes;
    S.max_memo = max_memo;
    S.time_limit_sec = time_limit;
    S.oracle.node_cap = oracle_cap;
    S.decomp_min_edges = decomp_min_edges;
    S.max_kappa_query = max_kappa_q;

    if (f_es >= 0) S.use_es_leaf = f_es;
    if (f_es_ab >= 0) S.use_es_after_b = f_es_ab;
    if (f_pp >= 0) S.use_partial_pair = f_pp;
    if (f_e2 >= 0) S.use_eager_2line = f_e2;
    if (f_wd >= 0) S.use_white_dom = f_wd;
    if (f_cv >= 0) S.use_cut_vertex = f_cv;
    if (f_be >= 0) S.use_bridge_edge = f_be;
    if (f_paving >= 0) S.use_paving = f_paving;
    if (f_hsp >= 0) S.use_hsp = f_hsp;
    if (f_kg >= 0) S.use_kappa_guide = f_kg;
    if (f_comp >= 0) S.use_comp_split = f_comp;

    S.t_start = std::chrono::steady_clock::now();
    int root_id = S.solve(duties, trigs, root_move);
    double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - S.t_start).count();

    std::string status = (root_id >= 0) ? "WHITE" : (root_id == -2 ? "LIMIT" : "BLACK");
    std::cout << "RESULT=" << status
              << " nodes=" << S.search_nodes
              << " memo=" << S.memo.size()
              << " hits=" << S.memo_hits
              << " pav=" << S.paving_cuts
              << " es=" << S.es_cuts
              << " es_ab=" << S.es_after_b_cuts
              << " pp=" << S.partial_pair_elims
              << " e2=" << S.eager_2line_elims
              << " d2=" << S.double_2line_prunes
              << " wd=" << S.white_dom_prunes
              << " comp=" << S.comp_splits
              << " cv=" << S.cut_vertex_splits
              << " be=" << S.bridge_edge_splits
              << " hsp=" << S.hsp_piled_moves
              << " oracle=" << S.oracle.calls
              << " ms=" << ms << "\n";
    if (root_id >= 0 && !export_path.empty()) {
        S.export_json(export_path, root_id, duties, trigs, root_move);
        std::cout << "EXPORTED=" << export_path << "\n";
    }
    return 0;
}
