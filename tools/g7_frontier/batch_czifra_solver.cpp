// Track 51: Batch-AND Subsumption + Killer-Reply + Proof-Tree Replay + Root Symmetry Solver
// Built on Czifra-2021 + PavingOracle + HSP + 2-Connectivity Decomposition (100% lossless).
//
// Core Theorems (100% Sound):
//   1. Batch-AND Subsumption Lemma:
//      If H[B -> Black, w -> White] is WHITE_WINS (w not in B), then for every b in B,
//      H[b -> Black, w -> White] is WHITE_WINS reusing the same policy.
//   2. Dead-after-w Free Subsumption (0 search nodes):
//      Any uncovered b != w not appearing in E_no_w = {e in E : w not in e} can be
//      merged into B for free without changing H[B -> Black, w -> White] at all!
//   3. Proof-Tree Replay Subsumption (0 search nodes):
//      Test if existing policy child_id directly proves H[(B u {b}) -> Black, w -> White].
//   4. Independent-Set Adaptive Search Batch-AND:
//      Only triggered when single-step search was non-trivial (step_nodes >= batch_min_step),
//      packs low-threat vertices with no short-edge collision (popc(e & B) <= 1 for |e| <= 4),
//      uses tight probe budget returning PROBE_ABORT (-3) with ZERO memo pollution!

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

// ---------------- PavingOracle + kappa(P) ----------------
struct PavingResult {
    bool ok = false;
    u64 whites = 0;
    std::vector<std::pair<int, int>> pairs;
};

struct PavingOracle {
    uint64_t calls = 0;
    uint64_t bb_nodes = 0;
    uint64_t node_cap = 200000;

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
            auto comps = split_components(cur);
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

    std::vector<int> disc(N, -1), low(N, -1), parent(N, -1);
    std::vector<int> sub_edges(N, 0);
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
        if (s1.size() <= s2.size()) s1.insert(s1.end(), c.begin(), c.end());
        else s2.insert(s2.end(), c.begin(), c.end());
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
        int children = 0;
        int detached_edges = 0;
        int nontrivial_child_comps = 0;
        bool is_ap = false;
        for (int w : adj[u]) {
            if (disc[w] == -1) {
                parent[w] = u;
                children++;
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

// ---------------- Root Automorphism Detection ----------------
struct SymPerm {
    std::vector<int> fwd;
    std::vector<int> inv;
};

u64 apply_perm_mask(u64 mask, const std::vector<int>& p) {
    u64 res = 0;
    for (u64 t = mask; t; t &= t - 1) {
        res |= (1ULL << p[ctz(t)]);
    }
    return res;
}

bool is_automorphism(const std::vector<u64>& edges, const std::vector<int>& p) {
    std::vector<u64> mapped;
    mapped.reserve(edges.size());
    for (u64 e : edges) mapped.push_back(apply_perm_mask(e, p));
    std::sort(mapped.begin(), mapped.end(), [](u64 a, u64 b) {
        int pa = popc(a), pb = popc(b);
        if (pa != pb) return pa < pb;
        return a < b;
    });
    return mapped == edges;
}

std::vector<SymPerm> detect_grid_automorphisms(const std::vector<u64>& edges, int n_cells, int H, int W) {
    std::vector<SymPerm> syms;
    if (H * W != n_cells || H <= 0 || W <= 0) return syms;

    std::vector<std::vector<int>> cands;
    auto add_layout = [&](bool row_major) {
        auto idx = [&](int r, int c) { return row_major ? (r * W + c) : (c * H + r); };
        std::vector<int> fh(n_cells), fv(n_cells), rot(n_cells);
        for (int r = 0; r < H; ++r) {
            for (int c = 0; c < W; ++c) {
                int u = idx(r, c);
                fh[u] = idx(r, W - 1 - c);
                fv[u] = idx(H - 1 - r, c);
                rot[u] = idx(H - 1 - r, W - 1 - c);
            }
        }
        cands.push_back(std::move(fh));
        cands.push_back(std::move(fv));
        cands.push_back(std::move(rot));
    };
    add_layout(true);
    add_layout(false);

    std::vector<int> id(n_cells);
    for (int i = 0; i < n_cells; ++i) id[i] = i;

    std::vector<std::vector<int>> group = {id};
    for (const auto& p : cands) {
        if (p == id) continue;
        if (!is_automorphism(edges, p)) continue;
        if (std::find(group.begin(), group.end(), p) == group.end()) {
            group.push_back(p);
        }
    }
    bool grew = true;
    while (grew && group.size() < 16) {
        grew = false;
        size_t cur_sz = group.size();
        for (size_t i = 0; i < cur_sz; ++i) {
            for (size_t j = 0; j < cur_sz; ++j) {
                std::vector<int> comp(n_cells);
                for (int k = 0; k < n_cells; ++k) comp[k] = group[i][group[j][k]];
                if (std::find(group.begin(), group.end(), comp) == group.end()) {
                    group.push_back(std::move(comp));
                    grew = true;
                }
            }
        }
    }
    for (const auto& p : group) {
        if (p == id) continue;
        std::vector<int> inv(n_cells);
        for (int i = 0; i < n_cells; ++i) inv[p[i]] = i;
        syms.push_back({p, inv});
    }
    return syms;
}

// ---------------- Main Defense Solver ----------------
enum class NodeKind {
    PAVING_LEAF,
    ES_LEAF,
    ES_WHITE_LEAF,
    SPLIT_COMPS,
    PARTIAL_PAIR,
    EAGER_2LINE,
    CUT_VERTEX,
    BRIDGE_EDGE,
    PERM,
    INTERNAL
};

struct BatchEntry {
    std::vector<int> blacks;
    int white = -1;
    int child = -1;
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
    std::vector<int> perm_map;
    std::vector<std::pair<int, int>> replies;
    std::vector<std::pair<int, int>> next_node_ids;
    std::vector<BatchEntry> batches;
};

struct DefenseSolver {
    int n_cells = 0;
    bool use_paving = true;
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

    // Track 51 enhancements
    bool use_killer = false;       // Disabled by default (ablation showed killer hurts wwgt ordering)
    bool use_zero_subsume = true;  // Dead-after-w + Proof-tree replay + Free ES-batch
    bool use_batch_and = true;     // wgt_no_w Independent-set adaptive search Batch-AND
    bool use_hsp_fuse = true;      // Consecutive HSP-abort circuit breaker (100% lossless)
    int batch_max = 3;
    int batch_min_n = 16;
    int batch_min_rem = 2;
    uint64_t batch_min_step = 25;
    double batch_budget_mult = 1.5;
    uint64_t batch_max_budget = 6000;
    std::vector<SymPerm> root_syms;

    int decomp_min_edges = 6;
    int max_kappa_query = 4;
    size_t max_memo = 500000;
    uint64_t max_nodes = 5000000;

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
    uint64_t kappa_prunes = 0;
    uint64_t zero_sub_saved = 0;
    uint64_t batch_es_saved = 0;
    uint64_t batch_ok = 0;
    uint64_t batch_fail = 0;
    uint64_t batch_abort = 0;
    uint64_t batch_moves_saved = 0;
    uint64_t sym_moves_saved = 0;
    bool hit_limit = false;

    PavingOracle oracle;
    std::unordered_map<EdgeList, int, EdgeListHash> memo;
    std::unordered_map<EdgeList, int, EdgeListHash> fail_depth;
    std::vector<PolicyNode> policy_nodes;
    int shared_es_white_leaf_id = -1;
    int shared_es_leaf_id = -1;

    int get_es_white_leaf() {
        if (shared_es_white_leaf_id < 0) {
            shared_es_white_leaf_id = (int)policy_nodes.size();
            PolicyNode pn;
            pn.kind = NodeKind::ES_WHITE_LEAF;
            policy_nodes.push_back(std::move(pn));
        }
        return shared_es_white_leaf_id;
    }

    int get_es_leaf() {
        if (shared_es_leaf_id < 0) {
            shared_es_leaf_id = (int)policy_nodes.size();
            PolicyNode pn;
            pn.kind = NodeKind::ES_LEAF;
            policy_nodes.push_back(std::move(pn));
        }
        return shared_es_leaf_id;
    }

    int make_perm_node(const std::vector<int>& inv_map, int child_id) {
        int id = (int)policy_nodes.size();
        PolicyNode pn;
        pn.kind = NodeKind::PERM;
        pn.perm_map = inv_map;
        pn.child1 = child_id;
        policy_nodes.push_back(std::move(pn));
        return id;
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

    // Fast read-only proof-tree replay check (0 search nodes!).
    // Verifies whether existing policy node `nid` directly solves `state`.
    bool replay_policy(int nid, const std::vector<u64>& state, int& budget) const {
        if (--budget < 0) return false;
        const auto& pn = policy_nodes[nid];
        if (pn.kind == NodeKind::PAVING_LEAF) {
            u64 pmasks[32];
            int np = 0;
            for (auto [u, v] : pn.pairs) {
                if (np < 32) pmasks[np++] = (1ULL << u) | (1ULL << v);
            }
            for (u64 e : state) {
                if (popc(e) < 2) return false;
                bool cov = false;
                for (int i = 0; i < np; ++i) {
                    if ((e & pmasks[i]) == pmasks[i]) { cov = true; break; }
                }
                if (!cov) return false;
            }
            return true;
        }
        if (pn.kind == NodeKind::ES_LEAF) {
            return es_safe_before_black(state);
        }
        if (pn.kind == NodeKind::SPLIT_COMPS) {
            auto comps = split_components(state);
            if (comps.size() != pn.comp_ids.size()) return false;
            std::sort(comps.begin(), comps.end(), [](const auto& a, const auto& b) {
                if (a.size() != b.size()) return a.size() < b.size();
                return a[0] < b[0];
            });
            for (size_t i = 0; i < comps.size(); ++i) {
                if (!replay_policy(pn.comp_ids[i], comps[i], budget)) return false;
            }
            return true;
        }
        if (pn.kind == NodeKind::PARTIAL_PAIR) {
            u64 used = 0;
            u64 pmasks[32];
            int np = 0;
            for (auto [u, v] : pn.pairs) {
                u64 pm = (1ULL << u) | (1ULL << v);
                used |= pm;
                if (np < 32) pmasks[np++] = pm;
            }
            std::vector<u64> rem;
            rem.reserve(state.size());
            for (u64 e : state) {
                if (e & used) {
                    bool cov = false;
                    for (int i = 0; i < np; ++i) {
                        if ((e & pmasks[i]) == pmasks[i]) { cov = true; break; }
                    }
                    if (!cov) return false;
                } else {
                    rem.push_back(e);
                }
            }
            if (!reduce_antichain(rem)) return false;
            return replay_policy(pn.child1, rem, budget);
        }
        if (pn.kind == NodeKind::EAGER_2LINE) {
            u64 line = (1ULL << pn.aux_u) | (1ULL << pn.aux_v);
            bool found = false;
            u64 sw_bit = 1ULL << pn.aux_u;
            u64 sb_bit = 1ULL << pn.aux_v;
            std::vector<u64> nxt;
            nxt.reserve(state.size());
            for (u64 e : state) {
                if (e == line) { found = true; continue; }
                if (e & sw_bit) return false;
                u64 ne = e & ~sb_bit;
                if (popc(ne) < 2) return false;
                nxt.push_back(ne);
            }
            if (!found) return false;
            if (!reduce_antichain(nxt)) return false;
            return replay_policy(pn.child1, nxt, budget);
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

    int solve(const std::vector<u64>& edges, int depth_budget, uint64_t node_limit_abs,
              bool is_root = false, bool in_batch_probe = false) {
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
        if (search_nodes >= node_limit_abs) {
            return -3;
        }
        search_nodes++;

        // 0. Theorem IV.1 crossing 2-lines
        if (has_crossing_2lines(edges)) {
            double_2line_prunes++;
            return record_fail(key, depth_budget);
        }

        // 1. ES < 0.5 leaf
        if (use_es_leaf && es_safe_before_black(edges)) {
            es_cuts++;
            int id = get_es_leaf();
            memo.emplace(std::move(key), id);
            return id;
        }

        // 2. Mutual-domination partial pairing
        if (use_partial_pair) {
            std::vector<std::pair<int, int>> ppairs;
            std::vector<u64> prem;
            if (extract_mutual_dom_pairs(edges, ppairs, prem)) {
                partial_pair_elims++;
                int cid = solve(prem, depth_budget, node_limit_abs, false, in_batch_probe);
                if (cid == -2 || cid == -3) return cid;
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

        // 3. Eager 2-line domination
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
                        int cid = solve(nxt, next_d, node_limit_abs, false, in_batch_probe);
                        if (cid == -2 || cid == -3) return cid;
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
                    int cid = solve(c, depth_budget, node_limit_abs, false, in_batch_probe);
                    if (cid == -2 || cid == -3) return cid;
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

        // 5. Paving leaf cut
        if (use_paving) {
            bool aborted = false;
            PavingResult pr = oracle.solve_limit(edges, 0, ~0ULL, ~0ULL, &aborted);
            if (pr.ok) {
                paving_cuts++;
                int id = (int)policy_nodes.size();
                PolicyNode pn;
                pn.kind = NodeKind::PAVING_LEAF;
                pn.pairs = std::move(pr.pairs);
                policy_nodes.push_back(std::move(pn));
                memo.emplace(std::move(key), id);
                return id;
            }
        }

        // 6. Cut Vertex & Bridge Edge decomposition
        if ((int)edges.size() >= decomp_min_edges) {
            if (use_cut_vertex) {
                auto cv = find_cut_vertex(edges);
                if (cv.found) {
                    cut_vertex_splits++;
                    u64 vm = 1ULL << cv.cut_v;
                    int c1_norm = solve(cv.e1, depth_budget, node_limit_abs, false, in_batch_probe);
                    if (c1_norm == -2 || c1_norm == -3) return c1_norm;
                    if (c1_norm < 0) return record_fail(key, depth_budget);

                    std::vector<u64> e1_str;
                    e1_str.reserve(cv.e1.size());
                    for (u64 e : cv.e1) e1_str.push_back(e & ~vm);
                    int c1_str = -1;
                    if (reduce_antichain(e1_str)) {
                        c1_str = solve(e1_str, depth_budget, node_limit_abs, false, in_batch_probe);
                        if (c1_str == -2 || c1_str == -3) return c1_str;
                    }
                    if (c1_str >= 0) {
                        int c2_norm = solve(cv.e2, depth_budget, node_limit_abs, false, in_batch_probe);
                        if (c2_norm == -2 || c2_norm == -3) return c2_norm;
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
                            c2_str = solve(e2_str, depth_budget, node_limit_abs, false, in_batch_probe);
                            if (c2_str == -2 || c2_str == -3) return c2_str;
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
                    int c1_no = solve(be.e1, depth_budget, node_limit_abs, false, in_batch_probe);
                    if (c1_no == -2 || c1_no == -3) return c1_no;
                    if (c1_no < 0) return record_fail(key, depth_budget);

                    u64 v1_full = be.v1_mask | be.iso_mask;
                    u64 b1 = be.bridge_e & v1_full;
                    int c1_with = -1;
                    if (popc(b1) >= 2) {
                        std::vector<u64> e1_with = be.e1;
                        e1_with.push_back(b1);
                        if (reduce_antichain(e1_with)) {
                            c1_with = solve(e1_with, depth_budget, node_limit_abs, false, in_batch_probe);
                            if (c1_with == -2 || c1_with == -3) return c1_with;
                        }
                    }
                    if (c1_with >= 0) {
                        int c2_no = solve(be.e2, depth_budget, node_limit_abs, false, in_batch_probe);
                        if (c2_no == -2 || c2_no == -3) return c2_no;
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
                                c2_with = solve(e2_with, depth_budget, node_limit_abs, false, in_batch_probe);
                                if (c2_with == -2 || c2_with == -3) return c2_with;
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

        // 7. Branch on Black moves (AND node)
        u64 uni = 0;
        u64 wgt[64] = {0};
        for (u64 e : edges) {
            uni |= e;
            int c = popc(e);
            u64 w = (c < 20) ? (1ULL << (20 - c)) : 1ULL;
            for (u64 t = e; t; t &= t - 1) wgt[ctz(t)] += w;
        }
        int active_n = popc(uni);

        std::vector<int> bmoves;
        bmoves.reserve(active_n);
        for (u64 t = uni; t; t &= t - 1) bmoves.push_back(ctz(t));
        std::sort(bmoves.begin(), bmoves.end(), [&](int a, int b) { return wgt[a] > wgt[b]; });

        std::vector<std::pair<int, int>> replies;
        std::vector<std::pair<int, int>> next_ids;
        std::vector<BatchEntry> batches;
        replies.reserve(bmoves.size());
        next_ids.reserve(bmoves.size());
        u64 covered_black = 0;
        std::vector<int> killers;

        auto add_killer = [&](int w) {
            if (!use_killer || w < 0) return;
            auto itk = std::find(killers.begin(), killers.end(), w);
            if (itk != killers.end()) killers.erase(itk);
            killers.insert(killers.begin(), w);
            if (killers.size() > 3) killers.pop_back();
        };

        auto apply_root_sym_single = [&](int bi, int wi, int cid) {
            if (!is_root || root_syms.empty()) return;
            for (const auto& sym : root_syms) {
                int bs = sym.fwd[bi];
                u64 bsm = 1ULL << bs;
                if (covered_black & bsm) continue;
                int ws = (wi >= 0) ? sym.fwd[wi] : -1;
                int cids = (wi >= 0) ? make_perm_node(sym.inv, cid) : cid;
                covered_black |= bsm;
                replies.emplace_back(bs, ws);
                next_ids.emplace_back(bs, cids);
                sym_moves_saved++;
            }
        };

        auto apply_root_sym_batch = [&](const std::vector<int>& B, int wi, int cid) {
            if (!is_root || root_syms.empty()) return;
            for (const auto& sym : root_syms) {
                std::vector<int> Bs;
                Bs.reserve(B.size());
                int newly = 0;
                for (int b : B) {
                    int bs = sym.fwd[b];
                    Bs.push_back(bs);
                    if (!(covered_black & (1ULL << bs))) newly++;
                }
                if (newly == 0) continue;
                int ws = sym.fwd[wi];
                int cids = make_perm_node(sym.inv, cid);
                for (int bs : Bs) covered_black |= (1ULL << bs);
                batches.push_back({std::move(Bs), ws, cids});
                sym_moves_saved += newly;
            }
        };

        // Zero-search subsumption + gated wgt_no_w Independent-Set Batch-AND!
        auto subsume_and_batch = [&](int bi_init, int w_star, int child_init, int next_d,
                                     uint64_t step_nodes, bool was_forced) -> int {
            u64 wy = 1ULL << w_star;
            std::vector<u64> edges_no_w;
            edges_no_w.reserve(edges.size());
            u64 uni_no_w = 0;
            u64 wgt_no_w[64] = {0};
            for (u64 e : edges) {
                if (!(e & wy)) {
                    edges_no_w.push_back(e);
                    uni_no_w |= e;
                    int c = popc(e);
                    u64 wt = (c < 20) ? (1ULL << (20 - c)) : 1ULL;
                    for (u64 t = e; t; t &= t - 1) wgt_no_w[ctz(t)] += wt;
                }
            }

            // (A) 0-search Dead-after-w + Proof-tree replay subsumption into bi_init's batch!
            std::vector<int> free_B = {bi_init};
            u64 free_mask = (1ULL << bi_init);
            if (use_zero_subsume) {
                for (int b : bmoves) {
                    if (b == w_star) continue;
                    u64 bm = 1ULL << b;
                    if ((covered_black & bm) || (free_mask & bm)) continue;
                    if (!(uni_no_w & bm)) {
                        free_mask |= bm;
                        free_B.push_back(b);
                        zero_sub_saved++;
                    }
                }
                NodeKind ck = policy_nodes[child_init].kind;
                if (ck == NodeKind::PAVING_LEAF || ck == NodeKind::ES_LEAF ||
                    ck == NodeKind::SPLIT_COMPS || ck == NodeKind::PARTIAL_PAIR ||
                    ck == NodeKind::EAGER_2LINE) {
                    for (int i = (int)bmoves.size() - 1; i >= 0; --i) {
                        int b = bmoves[i];
                        if (b == w_star) continue;
                        u64 bm = 1ULL << b;
                        if ((covered_black & bm) || (free_mask & bm)) continue;
                        u64 tmask = free_mask | bm;
                        std::vector<u64> nxt;
                        nxt.reserve(edges_no_w.size());
                        bool ok = true;
                        for (u64 e : edges_no_w) {
                            u64 ne = e & ~tmask;
                            if (popc(ne) < 2) { ok = false; break; }
                            nxt.push_back(ne);
                        }
                        if (!ok) continue;
                        if (!reduce_antichain(nxt)) continue;
                        int rbudget = 32;
                        if (replay_policy(child_init, nxt, rbudget)) {
                            free_mask = tmask;
                            free_B.push_back(b);
                            zero_sub_saved++;
                        }
                    }
                }
            }

            for (int b : free_B) covered_black |= (1ULL << b);
            if (free_B.size() == 1) {
                replies.emplace_back(bi_init, w_star);
                next_ids.emplace_back(bi_init, child_init);
                apply_root_sym_single(bi_init, w_star, child_init);
            } else {
                batches.push_back({free_B, w_star, child_init});
                apply_root_sym_batch(free_B, w_star, child_init);
            }

            int rem_uncovered = popc(uni & ~covered_black);
            if (rem_uncovered < batch_min_rem) return 0;

            // Collect individually safe candidates b != w_star, sorted by wgt_no_w[b] ASCENDING!
            std::vector<int> cands;
            for (int b : bmoves) {
                if (b == w_star) continue;
                u64 bm = 1ULL << b;
                if (covered_black & bm) continue;
                bool ok1 = true;
                for (u64 e : edges_no_w) {
                    if (popc(e & ~bm) < 2) { ok1 = false; break; }
                }
                if (ok1) cands.push_back(b);
            }
            if ((int)cands.size() < batch_min_rem) return 0;
            std::sort(cands.begin(), cands.end(), [&](int a, int b) {
                if (wgt_no_w[a] != wgt_no_w[b]) return wgt_no_w[a] < wgt_no_w[b];
                return a < b;
            });

            // (B) Free ES-Batch (0 search nodes!)
            if (use_zero_subsume && use_es_leaf) {
                std::vector<int> es_B;
                u64 es_mask = 0;
                for (int b : cands) {
                    u64 tmask = es_mask | (1ULL << b);
                    std::vector<u64> nxt;
                    nxt.reserve(edges_no_w.size());
                    bool ok = true;
                    for (u64 e : edges_no_w) {
                        u64 ne = e & ~tmask;
                        if (popc(ne) < 2) { ok = false; break; }
                        nxt.push_back(ne);
                    }
                    if (!ok) continue;
                    if (!reduce_antichain(nxt)) continue;
                    if (es_safe_before_black(nxt)) {
                        es_mask = tmask;
                        es_B.push_back(b);
                    }
                }
                if (!es_B.empty()) {
                    int es_id = get_es_leaf();
                    for (int b : es_B) covered_black |= (1ULL << b);
                    batch_es_saved += es_B.size();
                    if (es_B.size() == 1) {
                        replies.emplace_back(es_B[0], w_star);
                        next_ids.emplace_back(es_B[0], es_id);
                        apply_root_sym_single(es_B[0], w_star, es_id);
                    } else {
                        batches.push_back({es_B, w_star, es_id});
                        apply_root_sym_batch(es_B, w_star, es_id);
                    }
                    std::vector<int> rem_c;
                    rem_c.reserve(cands.size());
                    for (int b : cands) {
                        if (!(covered_black & (1ULL << b))) rem_c.push_back(b);
                    }
                    cands.swap(rem_c);
                }
            }

            // (C) Gated Independent-Set Search Batch-AND!
            if (!use_batch_and || was_forced || in_batch_probe ||
                active_n < batch_min_n || step_nodes < batch_min_step) {
                return 0;
            }
            if ((int)cands.size() < batch_min_rem) return 0;

            int cur_target = 2;
            size_t idx = 0;
            while (idx < cands.size()) {
                while (idx < cands.size() && (covered_black & (1ULL << cands[idx]))) idx++;
                if (cands.size() - idx < 2) break;

                std::vector<int> B;
                B.reserve(cur_target);
                u64 bmask = 0;
                for (size_t j = idx; j < cands.size() && (int)B.size() < cur_target; ++j) {
                    int b = cands[j];
                    if (covered_black & (1ULL << b)) continue;
                    u64 bm = 1ULL << b;
                    u64 tmask = bmask | bm;
                    bool ok = true;
                    std::vector<u64> nxt;
                    nxt.reserve(edges_no_w.size());
                    for (u64 e : edges_no_w) {
                        int hits = popc(e & tmask);
                        if (hits >= 2 && popc(e) <= 4) { ok = false; break; }
                        u64 ne = e & ~tmask;
                        if (popc(ne) < 2) { ok = false; break; }
                        nxt.push_back(ne);
                    }
                    if (!ok) continue;
                    if (!reduce_antichain(nxt)) continue;
                    if (has_crossing_2lines(nxt)) continue;
                    bmask = tmask;
                    B.push_back(b);
                }
                if ((int)B.size() < 2) break;

                std::vector<u64> nxt;
                nxt.reserve(edges_no_w.size());
                for (u64 e : edges_no_w) nxt.push_back(e & ~bmask);
                if (!reduce_antichain(nxt)) break;

                uint64_t budget = (uint64_t)(step_nodes * batch_budget_mult);
                if (budget < 40) budget = 40;
                if (budget > batch_max_budget) budget = batch_max_budget;
                uint64_t probe_lim = search_nodes + budget;
                if (probe_lim > node_limit_abs) probe_lim = node_limit_abs;
                if (probe_lim <= search_nodes) break;

                int bcid = solve(nxt, next_d, probe_lim, false, true);
                if (bcid == -2) return -2;
                if (bcid >= 0) {
                    batch_ok++;
                    if (use_zero_subsume) {
                        NodeKind bk = policy_nodes[bcid].kind;
                        if (bk == NodeKind::PAVING_LEAF || bk == NodeKind::ES_LEAF) {
                            for (int b : cands) {
                                u64 bm = 1ULL << b;
                                if ((covered_black & bm) || (bmask & bm)) continue;
                                u64 tmask = bmask | bm;
                                std::vector<u64> tnxt;
                                tnxt.reserve(edges_no_w.size());
                                bool ok = true;
                                for (u64 e : edges_no_w) {
                                    u64 ne = e & ~tmask;
                                    if (popc(ne) < 2) { ok = false; break; }
                                    tnxt.push_back(ne);
                                }
                                if (!ok || !reduce_antichain(tnxt)) continue;
                                int rbudget = 16;
                                if (replay_policy(bcid, tnxt, rbudget)) {
                                    bmask = tmask;
                                    B.push_back(b);
                                }
                            }
                        }
                    }
                    for (int b : B) covered_black |= (1ULL << b);
                    batch_moves_saved += (B.size() - 1);
                    batches.push_back({B, w_star, bcid});
                    apply_root_sym_batch(B, w_star, bcid);
                    if (cur_target < batch_max) cur_target = std::min(batch_max, cur_target + 1);
                } else {
                    if (bcid == -3) batch_abort++;
                    else batch_fail++;
                    break;
                }
            }
            return 0;
        };

        int next_d = (depth_budget < 64) ? (depth_budget - 1) : 64;
        int hsp_consec_aborts = 0;

        for (int bi : bmoves) {
            u64 bx = 1ULL << bi;
            if (covered_black & bx) continue;

            uint64_t nodes_before_bi = search_nodes;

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

            // Instant ES < 1.0 before White moves
            if (use_es_after_b && es_safe_before_white(after_b)) {
                es_after_b_cuts++;
                int esw = get_es_white_leaf();
                covered_black |= bx;
                replies.emplace_back(bi, -1);
                next_ids.emplace_back(bi, esw);
                apply_root_sym_single(bi, -1, esw);
                continue;
            }

            // HSP Piling check (with consecutive-abort circuit breaker)
            if (use_paving && use_hsp && !forced && (!use_hsp_fuse || hsp_consec_aborts < 2)) {
                bool aborted = false;
                PavingResult pr1 = oracle.solve_limit(edges, 1, ~bx, ~bx, &aborted);
                if (pr1.ok) {
                    hsp_consec_aborts = 0;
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
                            apply_root_sym_single(bj, wi, leaf_id);
                            piled++;
                        }
                    }
                    if (piled > 1) hsp_piled_moves += (piled - 1);
                    add_killer(wi);
                    if (covered_black & bx) continue;
                } else if (aborted) {
                    hsp_consec_aborts++;
                }
            }

            // White move list with Killer-Reply + kappa guidance + White-side vertex domination
            std::vector<int> wmoves;
            if (forced) {
                wmoves.push_back(ctz(forced));
            } else {
                u64 kappa_hint = 0;
                bool tight_budget = false;
                if (use_paving && use_kappa_guide) {
                    int qlim = std::min(max_kappa_query, depth_budget);
                    PavingResult kpr;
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
                            add_killer(wi);
                            int brc = subsume_and_batch(bi, wi, leaf_id, next_d, 1, false);
                            if (brc == -2) return -2;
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

                u64 valid_w = active_after & ~dom_skip;
                u64 killer_mask = 0;
                std::vector<int> killer_v;
                if (use_killer && !tight_budget) {
                    for (int kw : killers) {
                        u64 km = 1ULL << kw;
                        if (valid_w & km) {
                            killer_v.push_back(kw);
                            killer_mask |= km;
                        }
                    }
                }

                std::vector<int> hint_v, rest_v;
                for (u64 t = valid_w & ~killer_mask; t; t &= t - 1) {
                    int v = ctz(t);
                    if (kappa_hint & (1ULL << v)) hint_v.push_back(v);
                    else if (!tight_budget) rest_v.push_back(v);
                }
                auto cmp = [&](int a, int b) { return wwgt[a] > wwgt[b]; };
                std::sort(hint_v.begin(), hint_v.end(), cmp);
                std::sort(rest_v.begin(), rest_v.end(), cmp);
                wmoves.reserve(killer_v.size() + hint_v.size() + rest_v.size());
                wmoves.insert(wmoves.end(), killer_v.begin(), killer_v.end());
                wmoves.insert(wmoves.end(), hint_v.begin(), hint_v.end());
                wmoves.insert(wmoves.end(), rest_v.begin(), rest_v.end());
            }

            int chosen_w = -1;
            int chosen_child = -1;
            for (int wi : wmoves) {
                u64 wy = 1ULL << wi;
                std::vector<u64> nxt;
                nxt.reserve(after_b.size());
                for (u64 e : after_b) {
                    if (!(e & wy)) nxt.push_back(e);
                }
                if (!reduce_antichain(nxt)) continue;
                int cid = solve(nxt, next_d, node_limit_abs, false, in_batch_probe);
                if (cid == -2 || cid == -3) return cid;
                if (cid >= 0) {
                    chosen_w = wi;
                    chosen_child = cid;
                    break;
                }
            }
            if (chosen_w < 0) return record_fail(key, depth_budget);

            add_killer(chosen_w);
            uint64_t step_nodes = search_nodes - nodes_before_bi;
            int brc = subsume_and_batch(bi, chosen_w, chosen_child, next_d, step_nodes, forced != 0);
            if (brc == -2) return -2;
        }

        int id = (int)policy_nodes.size();
        PolicyNode pn;
        pn.kind = NodeKind::INTERNAL;
        pn.replies = std::move(replies);
        pn.next_node_ids = std::move(next_ids);
        pn.batches = std::move(batches);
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
                for (const auto& be : pn.batches) push_cid(be.child);
            } else if (pn.kind == NodeKind::SPLIT_COMPS) {
                for (int cid : pn.comp_ids) push_cid(cid);
            } else if (pn.kind == NodeKind::PARTIAL_PAIR || pn.kind == NodeKind::EAGER_2LINE || pn.kind == NodeKind::PERM) {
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
            } else if (pn.kind == NodeKind::ES_LEAF) {
                out << "\"kind\": \"es_leaf\"";
            } else if (pn.kind == NodeKind::ES_WHITE_LEAF) {
                out << "\"kind\": \"es_white_leaf\"";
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
            } else if (pn.kind == NodeKind::PERM) {
                out << "\"kind\": \"perm\", \"map\": [";
                for (size_t j = 0; j < pn.perm_map.size(); ++j) {
                    if (j) out << ", ";
                    out << pn.perm_map[j];
                }
                out << "], \"child\": " << remap[pn.child1];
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
                if (!pn.batches.empty()) {
                    out << ", \"batches\": [";
                    for (size_t j = 0; j < pn.batches.size(); ++j) {
                        if (j) out << ", ";
                        const auto& be = pn.batches[j];
                        out << "{\"blacks\": [";
                        for (size_t k = 0; k < be.blacks.size(); ++k) {
                            if (k) out << ", ";
                            out << be.blacks[k];
                        }
                        out << "], \"white\": " << be.white << ", \"child\": " << remap[be.child] << "}";
                    }
                    out << "]";
                }
            }
            out << "}" << (idx + 1 < order.size() ? "," : "") << "\n";
        }
        out << "  ]\n";
        out << "}\n";
    }
};

int main(int argc, char** argv) {
    std::string mode = "czifra";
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

    bool use_batch_and = true;
    bool use_killer = false;
    bool use_zero_subsume = true;
    bool use_hsp_fuse = true;
    int batch_max = 3;
    int batch_min_n = 16;
    int batch_min_rem = 2;
    uint64_t batch_min_step = 25;
    double batch_budget_mult = 1.5;
    uint64_t batch_max_budget = 6000;
    int sym_h = 0, sym_w = 0;

    int f_es = -1, f_es_ab = -1, f_pp = -1, f_e2 = -1, f_wd = -1, f_cv = -1, f_be = -1;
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
        else if (a == "--export" && i + 1 < argc) export_path = argv[++i];
        else if (a == "--no-batch") use_batch_and = false;
        else if (a == "--killer") use_killer = true;
        else if (a == "--no-killer") use_killer = false;
        else if (a == "--no-zero-sub") use_zero_subsume = false;
        else if (a == "--no-hsp-fuse") use_hsp_fuse = false;
        else if (a == "--batch-max" && i + 1 < argc) batch_max = std::stoi(argv[++i]);
        else if (a == "--batch-min-n" && i + 1 < argc) batch_min_n = std::stoi(argv[++i]);
        else if (a == "--batch-min-rem" && i + 1 < argc) batch_min_rem = std::stoi(argv[++i]);
        else if (a == "--batch-min-step" && i + 1 < argc) batch_min_step = std::stoull(argv[++i]);
        else if (a == "--batch-budget-mult" && i + 1 < argc) batch_budget_mult = std::stod(argv[++i]);
        else if (a == "--batch-max-budget" && i + 1 < argc) batch_max_budget = std::stoull(argv[++i]);
        else if (a == "--sym-grid" && i + 1 < argc) {
            std::string g = argv[++i];
            auto pos = g.find(',');
            if (pos != std::string::npos) {
                sym_h = std::stoi(g.substr(0, pos));
                sym_w = std::stoi(g.substr(pos + 1));
            }
        }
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
        else if (a == "--no-kg") f_kg = 0;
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
    solver.use_batch_and = use_batch_and;
    solver.use_killer = use_killer;
    solver.use_zero_subsume = use_zero_subsume;
    solver.use_hsp_fuse = use_hsp_fuse;
    solver.batch_max = batch_max;
    solver.batch_min_n = batch_min_n;
    solver.batch_min_rem = batch_min_rem;
    solver.batch_min_step = batch_min_step;
    solver.batch_budget_mult = batch_budget_mult;
    solver.batch_max_budget = batch_max_budget;

    if (sym_h > 0 && sym_w > 0) {
        solver.root_syms = detect_grid_automorphisms(duties, n_cells, sym_h, sym_w);
    }

    if (f_es >= 0) solver.use_es_leaf = f_es;
    if (f_es_ab >= 0) solver.use_es_after_b = f_es_ab;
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
    int root_id = solver.solve(duties, depth_budget, max_nodes, true, false);
    auto t1 = std::chrono::steady_clock::now();
    double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();

    std::string status = (root_id >= 0) ? "WHITE" : (root_id == -2 ? "LIMIT" : "BLACK");
    std::cout << "MODE=" << mode
              << " RESULT=" << status
              << " nodes=" << solver.search_nodes
              << " memo=" << solver.memo.size()
              << " hits=" << solver.memo_hits
              << " pav=" << solver.paving_cuts
              << " es=" << solver.es_cuts
              << " es_ab=" << solver.es_after_b_cuts
              << " hsp=" << solver.hsp_piled_moves
              << " zsub=" << solver.zero_sub_saved
              << " b_es=" << solver.batch_es_saved
              << " b_ok=" << solver.batch_ok
              << " b_fail=" << solver.batch_fail
              << " b_ab=" << solver.batch_abort
              << " b_saved=" << solver.batch_moves_saved
              << " syms=" << solver.root_syms.size()
              << " sym_saved=" << solver.sym_moves_saved
              << " oracle=" << solver.oracle.calls
              << " ms=" << ms << "\n";

    if (root_id >= 0 && !export_path.empty()) {
        solver.export_json(export_path, root_id, duties);
        std::cout << "EXPORTED=" << export_path << "\n";
    }
    return 0;
}
