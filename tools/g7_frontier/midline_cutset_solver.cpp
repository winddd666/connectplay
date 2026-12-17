// Czifra-2021 + PavingOracle + kappa(P) + HSP + 2-Connectivity Decomposition Defense Solver
// 100% mathematically lossless hypergraph reductions:
//   1. O(|E|) Erdős-Selfridge leaves (ES < 0.5 before Black move, ES < 1.0 before White move)
//   2. Mutual-domination partial pairing elimination (fixed-point) + Eager 2-line domination +
//      Theorem IV.1 double-2-line instant Black-win + White-side vertex domination pruning
//   3. Connected-component split + Theorem IV.2 (Cut Vertex) & Theorem IV.3 (Bridge Edge) exact decomposition
// Single-threaded, bounded memory, up to 64 cells (uint64_t bitmask).

#include <algorithm>
#include <chrono>
#include <cmath>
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

        // Connected-component split inside PavingOracle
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
    std::vector<u64> e1; // smaller side
    std::vector<u64> e2; // larger side
};

struct BridgeEdgeSplit {
    bool found = false;
    u64 bridge_e = 0;
    u64 iso_mask = 0;    // degree-1 vertices of bridge_e
    std::vector<u64> e1; // smaller side (excluding bridge_e)
    std::vector<u64> e2; // larger side (excluding bridge_e)
    u64 v1_mask = 0;
    u64 v2_mask = 0;
};

// Find most balanced cut vertex (Theorem IV.2) on connected hypergraph
CutVertexSplit find_cut_vertex(const std::vector<u64>& edges) {
    CutVertexSplit best;
    int m = (int)edges.size();
    if (m < 2) return best;

    // Collect active vertices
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

    int N = nv + m; // 0..nv-1 are vertices, nv..nv+m-1 are edges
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

    // Tarjan articulation points on Levi graph; track subtree edge counts
    std::vector<int> disc(N, -1), low(N, -1), parent(N, -1);
    std::vector<int> sub_edges(N, 0);
    int timer = 0;
    int best_max_side = m;
    int best_cut_vid = -1;

    // Iterative or recursive DFS (N <= ~200, recursion depth <= 200 is tiny)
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
            // Evaluate best balance if we cut at vertex u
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

    // Actually split edges into components of Levi graph \ {best_cut_vid}, then greedily balance into 2 sides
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

    // Sort components largest first and pack into 2 sides for best balance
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

// Find most balanced nontrivial bridge edge (Theorem IV.3) on connected hypergraph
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

// ---------------- Main Defense Solver ----------------
enum class NodeKind {
    PAVING_LEAF,
    ES_LEAF,           // Black to move, ES < 0.5
    ES_WHITE_LEAF,     // White to move (after Black move b), ES(after_b) < 1.0
    FIREWALL_ES,       // Black to move: disjoint pairing P such that ES(H \ V_P) < 0.5
    FIREWALL_ES_WHITE, // White to move (on after_b): disjoint pairing P such that ES(after_b \ V_P) < 1.0
    SPLIT_COMPS,
    PARTIAL_PAIR,      // Mutual domination partial pairing elimination
    EAGER_2LINE,       // Degree-1 vertex s in 2-line {s, s'}: force b=s', w=s
    CUT_VERTEX,        // Theorem IV.2
    BRIDGE_EDGE,       // Theorem IV.3
    FIREWALL_CUT,      // Midline Firewall Pairing + Multi-Cut-Edge Assignment (Theorems 1 & 2)
    INTERNAL
};

struct PolicyNode {
    NodeKind kind = NodeKind::INTERNAL;
    std::vector<std::pair<int, int>> pairs;          // PAVING_LEAF / PARTIAL_PAIR / FIREWALL_ES / FIREWALL_CUT
    std::vector<int> comp_ids;                       // SPLIT_COMPS
    int child1 = -1;                                 // PARTIAL_PAIR / EAGER_2LINE / CUT_VERTEX(normal) / BRIDGE_EDGE(with_e) / FIREWALL_CUT(side1)
    int child2 = -1;                                 // CUT_VERTEX(strong) / BRIDGE_EDGE(no_e) / FIREWALL_CUT(side2)
    int aux_u = -1;                                  // EAGER_2LINE(s_white) / CUT_VERTEX(cut_v)
    int aux_v = -1;                                  // EAGER_2LINE(s_black)
    u64 aux_mask1 = 0;                               // BRIDGE_EDGE(bridge_e) / FIREWALL_CUT(v1_mask)
    u64 aux_mask2 = 0;                               // BRIDGE_EDGE(v_with_e mask)
    std::vector<u64> aux_edges1;                     // CUT_VERTEX(normal side edges) / FIREWALL_CUT(e1_orig)
    std::vector<std::pair<int, int>> replies;        // INTERNAL: (black_cell, white_cell or -1 for ES_WHITE_LEAF)
    std::vector<std::pair<int, int>> next_node_ids;  // INTERNAL: (black_cell, child_node_id)
};

struct FirewallCutCand {
    std::vector<std::pair<int, int>> pairs;
    u64 v1_mask = 0;
    std::vector<u64> e1_orig;
    std::vector<u64> e1_sub;
    std::vector<u64> e2_sub;
    double es1 = 0.0;
    double es2 = 0.0;
    double score = 1e9;
    int cut_cnt = 0;
    bool zero_search_peel = false;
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
    bool use_fw_es = true;
    bool use_fw_cut = true;
    bool use_fw_pair_cut = true;
    int decomp_min_edges = 6;
    int fw_cut_min_edges = 12;
    int fw_max_cut_edges = 3;
    double fw_max_es_penalty = 0.15;
    int geom_w = 0;
    int max_kappa_query = 4;
    size_t max_memo = 500000;
    uint64_t max_nodes = 5000000;

    uint64_t search_nodes = 0;
    uint64_t memo_hits = 0;
    uint64_t paving_cuts = 0;
    uint64_t es_cuts = 0;
    uint64_t es_after_b_cuts = 0;
    uint64_t fw_es_cuts = 0;
    uint64_t fw_es_white_cuts = 0;
    uint64_t comp_splits = 0;
    uint64_t partial_pair_elims = 0;
    uint64_t eager_2line_elims = 0;
    uint64_t double_2line_prunes = 0;
    uint64_t white_dom_prunes = 0;
    uint64_t cut_vertex_splits = 0;
    uint64_t bridge_edge_splits = 0;
    uint64_t fw_cut_attempts = 0;
    uint64_t fw_cut_splits = 0;
    uint64_t fw_pair_cut_splits = 0;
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

    // Exact integer check: sum_{e} 2^{-|e|} < 1/2 (before Black moves)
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

    // Exact integer check: sum_{e} 2^{-|e|} < 1 (before White moves, on after_b)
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

    static double es_val_double(const std::vector<u64>& edges) {
        double s = 0.0;
        for (u64 e : edges) {
            int c = popc(e);
            if (c <= 0) return 1e9;
            if (c < 50) s += std::ldexp(1.0, -c);
        }
        return s;
    }

    // Lemma 3: Greedy Firewall Pairing -> ES < 0.5 instant leaf!
    // Selects disjoint pairs P such that killing edges containing a full pair in P
    // and shrinking remaining edges by removing V(P) keeps all |e'| >= 2 and yields ES < 0.5.
    static bool try_firewall_es(const std::vector<u64>& edges,
                                std::vector<std::pair<int, int>>& out_pairs) {
        out_pairs.clear();
        u64 cur_es = 0;
        for (u64 e : edges) {
            int c = popc(e);
            if (c <= 1) return false;
            if (c < 40) cur_es += (1ULL << (40 - c));
        }
        if (cur_es < (1ULL << 39)) return false; // already handled by ES_LEAF
        if (cur_es >= (1ULL << 41)) return false; // ES >= 2.0: unlikely to reach <0.5 in <=6 pairs

        std::vector<u64> cur = edges;
        u64 used_vp = 0;
        const int MAX_PAIRS = 6;
        for (int step = 0; step < MAX_PAIRS; ++step) {
            // Enumerate only co-occurring pairs (u, v) in cur
            u64 co_seen[64] = {0};
            int best_u = -1, best_v = -1;
            int64_t best_delta = 0; // must be strictly negative

            for (u64 e : cur) {
                u64 em = e & ~used_vp;
                for (u64 t1 = em; t1; t1 &= t1 - 1) {
                    int u = ctz(t1);
                    u64 rest = t1 & (t1 - 1);
                    for (u64 t2 = rest; t2; t2 &= t2 - 1) {
                        int v = ctz(t2);
                        if (co_seen[u] & (1ULL << v)) continue;
                        co_seen[u] |= (1ULL << v);
                        u64 pm = (1ULL << u) | (1ULL << v);
                        int64_t delta = 0;
                        bool legal = true;
                        for (u64 ee : cur) {
                            u64 hit = ee & pm;
                            if (!hit) continue;
                            int c = popc(ee);
                            u64 w = (c < 40) ? (1ULL << (40 - c)) : 0ULL;
                            if (hit == pm) {
                                delta -= (int64_t)w;
                            } else {
                                if (c <= 2) { legal = false; break; }
                                delta += (int64_t)w;
                            }
                        }
                        if (legal && delta < best_delta) {
                            best_delta = delta;
                            best_u = u;
                            best_v = v;
                        }
                    }
                }
            }
            if (best_u < 0) break;
            u64 pm = (1ULL << best_u) | (1ULL << best_v);
            used_vp |= pm;
            out_pairs.emplace_back(best_u, best_v);

            std::vector<u64> nxt;
            nxt.reserve(cur.size());
            u64 new_es = 0;
            for (u64 ee : cur) {
                if ((ee & pm) == pm) continue;
                u64 ne = ee & ~pm;
                int c = popc(ne);
                if (c <= 1) { out_pairs.clear(); return false; }
                nxt.push_back(ne);
                if (c < 40) new_es += (1ULL << (40 - c));
            }
            cur.swap(nxt);
            cur_es = new_es;
            if (cur.empty() || cur_es < (1ULL << 39)) {
                return true;
            }
        }
        out_pairs.clear();
        return false;
    }

    // Lemma 3B: Greedy Firewall Pairing -> ES < 1.0 instant leaf on White-to-move (after_b)!
    // Selects disjoint pairs P (not containing Black's move b, which is already removed from after_b)
    // such that killing edges containing a full pair in P and shrinking remaining edges by removing V(P)
    // keeps all |e'| >= 1 and yields ES < 1.0.
    static bool try_firewall_es_white(const std::vector<u64>& after_b,
                                      std::vector<std::pair<int, int>>& out_pairs) {
        out_pairs.clear();
        u64 cur_es = 0;
        for (u64 e : after_b) {
            int c = popc(e);
            if (c == 0) return false;
            if (c < 40) cur_es += (1ULL << (40 - c));
        }
        if (cur_es < (1ULL << 40)) return false; // already handled by es_safe_before_white
        if (cur_es >= (1ULL << 41)) return false; // ES >= 2.0: skip to stay O(1) fast

        std::vector<u64> cur = after_b;
        u64 used_vp = 0;
        const int MAX_PAIRS = 4;
        for (int step = 0; step < MAX_PAIRS; ++step) {
            u64 co_seen[64] = {0};
            int best_u = -1, best_v = -1;
            int64_t best_delta = 0;

            for (u64 e : cur) {
                u64 em = e & ~used_vp;
                if (popc(em) < 2) continue;
                for (u64 t1 = em; t1; t1 &= t1 - 1) {
                    int u = ctz(t1);
                    u64 rest = t1 & (t1 - 1);
                    for (u64 t2 = rest; t2; t2 &= t2 - 1) {
                        int v = ctz(t2);
                        if (co_seen[u] & (1ULL << v)) continue;
                        co_seen[u] |= (1ULL << v);
                        u64 pm = (1ULL << u) | (1ULL << v);
                        int64_t delta = 0;
                        bool legal = true;
                        for (u64 ee : cur) {
                            u64 hit = ee & pm;
                            if (!hit) continue;
                            int c = popc(ee);
                            u64 w = (c < 40) ? (1ULL << (40 - c)) : 0ULL;
                            if (hit == pm) {
                                delta -= (int64_t)w;
                            } else {
                                if (c <= 1) { legal = false; break; }
                                delta += (int64_t)w;
                            }
                        }
                        if (legal && delta < best_delta) {
                            best_delta = delta;
                            best_u = u;
                            best_v = v;
                        }
                    }
                }
            }
            if (best_u < 0) break;
            u64 pm = (1ULL << best_u) | (1ULL << best_v);
            used_vp |= pm;
            out_pairs.emplace_back(best_u, best_v);

            std::vector<u64> nxt;
            nxt.reserve(cur.size());
            u64 new_es = 0;
            for (u64 ee : cur) {
                if ((ee & pm) == pm) continue;
                u64 ne = ee & ~pm;
                int c = popc(ne);
                if (c == 0) { out_pairs.clear(); return false; }
                nxt.push_back(ne);
                if (c < 40) new_es += (1ULL << (40 - c));
            }
            cur.swap(nxt);
            cur_es = new_es;
            if (cur.empty() || cur_es < (1ULL << 40)) {
                return true;
            }
        }
        out_pairs.clear();
        return false;
    }

    // Lemma 1 & Lemma 2: Evaluate candidate (V1, V2) partitions for Zero-Waste Peel & Tight Balanced Cut
    std::vector<FirewallCutCand> find_firewall_cuts(const std::vector<u64>& edges, int cur_depth) const {
        std::vector<FirewallCutCand> cands;
        int m = (int)edges.size();
        if (m < fw_cut_min_edges) return cands;

        u64 uni = 0;
        for (u64 e : edges) uni |= e;
        int nv = popc(uni);
        if (nv < 6) return cands;

        double es_cur = es_val_double(edges);
        int max_cut_lim = (cur_depth == 0) ? std::max(fw_max_cut_edges, 24) : fw_max_cut_edges;

        // Collect candidate vertex orderings to generate prefix cuts V1 = order[0..k-1]
        std::vector<std::vector<int>> orderings;

        // Ordering 1: Natural vertex index order (column-major on Czifra 4xN)
        {
            std::vector<int> ord;
            ord.reserve(nv);
            for (u64 t = uni; t; t &= t - 1) ord.push_back(ctz(t));
            orderings.push_back(std::move(ord));
        }

        // Ordering 2: Optional 2D x-coordinate order when geom_w > 0 (row-major WxH brickwalls)
        if (geom_w > 1) {
            std::vector<int> ord;
            ord.reserve(nv);
            for (u64 t = uni; t; t &= t - 1) ord.push_back(ctz(t));
            std::sort(ord.begin(), ord.end(), [&](int a, int b) {
                int xa = a % geom_w, xb = b % geom_w;
                if (xa != xb) return xa < xb;
                return a < b;
            });
            orderings.push_back(std::move(ord));
        }

        // Ordering 3: Double-BFS topological diameter order on co-occurrence graph
        {
            u64 adj[64] = {0};
            for (u64 e : edges) {
                for (u64 t = e; t; t &= t - 1) {
                    int v = ctz(t);
                    adj[v] |= (e & ~(1ULL << v));
                }
            }
            auto bfs_farthest = [&](int start, int dist_out[64]) -> int {
                for (int i = 0; i < 64; ++i) dist_out[i] = -1;
                int q[64], qh = 0, qt = 0;
                q[qt++] = start;
                dist_out[start] = 0;
                int last = start;
                while (qh < qt) {
                    int u = q[qh++];
                    last = u;
                    u64 nb = adj[u] & uni;
                    for (u64 t = nb; t; t &= t - 1) {
                        int w = ctz(t);
                        if (dist_out[w] < 0) {
                            dist_out[w] = dist_out[u] + 1;
                            q[qt++] = w;
                        }
                    }
                }
                return last;
            };
            int dtmp[64];
            int s0 = ctz(uni);
            int a = bfs_farthest(s0, dtmp);
            bfs_farthest(a, dtmp);
            std::vector<int> ord;
            ord.reserve(nv);
            for (u64 t = uni; t; t &= t - 1) ord.push_back(ctz(t));
            std::sort(ord.begin(), ord.end(), [&](int u, int v) {
                if (dtmp[u] != dtmp[v]) return dtmp[u] < dtmp[v];
                return u < v;
            });
            orderings.push_back(std::move(ord));
        }

        auto eval_partition = [&](u64 v1_mask, u64 v2_mask,
                                  const std::vector<std::pair<int, int>>& pairs) {
            u64 vp = 0;
            std::vector<u64> pmasks;
            pmasks.reserve(pairs.size());
            for (auto [u, v] : pairs) {
                u64 pm = (1ULL << u) | (1ULL << v);
                vp |= pm;
                pmasks.push_back(pm);
            }
            u64 v1p = v1_mask & ~vp;
            u64 v2p = v2_mask & ~vp;
            if (!v1p || !v2p) return;

            std::vector<u64> e1_orig, e1_sub, e2_sub;
            std::vector<u64> cut_rem;
            e1_orig.reserve(m);
            e1_sub.reserve(m);
            e2_sub.reserve(m);
            int rem_total = 0;

            for (u64 e : edges) {
                bool killed = false;
                for (u64 pm : pmasks) {
                    if ((e & pm) == pm) { killed = true; break; }
                }
                if (killed) continue;
                rem_total++;
                u64 m1 = e & v1p;
                u64 m2 = e & v2p;
                int c1 = popc(m1), c2 = popc(m2);
                if (c1 == 0 && c2 == 0) return;
                if (c2 == 0) {
                    if (c1 < 2) return;
                    e1_orig.push_back(e);
                    e1_sub.push_back(m1);
                } else if (c1 == 0) {
                    if (c2 < 2) return;
                    e2_sub.push_back(m2);
                } else {
                    cut_rem.push_back(e);
                }
            }
            if ((int)cut_rem.size() > max_cut_lim) return;
            if (rem_total < 2) return;

            double cur_es1 = es_val_double(e1_sub);
            double cur_es2 = es_val_double(e2_sub);
            for (u64 e : cut_rem) {
                u64 m1 = e & v1p;
                u64 m2 = e & v2p;
                int c1 = popc(m1), c2 = popc(m2);
                if (std::max(c1, c2) < 2) return;
                bool go1 = (c1 > c2) || (c1 == c2 && cur_es1 <= cur_es2);
                if (go1) {
                    e1_orig.push_back(e);
                    e1_sub.push_back(m1);
                    cur_es1 += std::ldexp(1.0, -c1);
                } else {
                    e2_sub.push_back(m2);
                    cur_es2 += std::ldexp(1.0, -c2);
                }
            }
            if (e1_orig.empty() || (int)e1_orig.size() >= rem_total) return;

            if (!reduce_antichain(e1_sub)) return;
            if (!reduce_antichain(e2_sub)) return;
            if (has_crossing_2lines(e1_sub) || has_crossing_2lines(e2_sub)) return;

            int m1 = (int)e1_sub.size(), m2 = (int)e2_sub.size();
            if (m1 == 0 || m2 == 0) return;
            if (std::max(m1, m2) > m - 2 && cur_depth > 0) return;

            double es1 = es_val_double(e1_sub);
            double es2 = es_val_double(e2_sub);
            double pen = (es1 + es2) - es_cur;
            bool side1_es = (es1 < 0.5);
            bool side2_es = (es2 < 0.5);
            bool zero_peel = (side1_es && es2 <= es_cur + 0.01 && m2 < m) ||
                             (side2_es && es1 <= es_cur + 0.01 && m1 < m);
            if (!zero_peel) {
                if ((int)cut_rem.size() > fw_max_cut_edges) return;
                if (std::max(m1, m2) > (m * 3) / 4) return;
                if (pen > fw_max_es_penalty) return;
                if (std::max(es1, es2) > es_cur - 0.25) return;
            }

            FirewallCutCand cand;
            cand.pairs = pairs;
            cand.v1_mask = v1p;
            cand.e1_orig = std::move(e1_orig);
            cand.e1_sub = std::move(e1_sub);
            cand.e2_sub = std::move(e2_sub);
            cand.es1 = es1;
            cand.es2 = es2;
            cand.cut_cnt = (int)cut_rem.size();
            cand.zero_search_peel = zero_peel;
            cand.score = (zero_peel ? -10.0 : 0.0) + std::max(es1, es2) + 0.5 * pen + 0.02 * std::max(m1, m2);
            cands.push_back(std::move(cand));
        };

        std::vector<u64> seen_v1;
        seen_v1.reserve(64);
        int k_lo = std::max(3, nv / 4);
        int k_hi = std::min(nv - 3, (3 * nv) / 4);

        for (const auto& ord : orderings) {
            u64 v1 = 0;
            for (int k = 0; k < k_hi; ++k) {
                v1 |= (1ULL << ord[k]);
                if (k + 1 < k_lo) continue;
                u64 v2 = uni & ~v1;
                u64 canon = std::min(v1, v2);
                bool dup = false;
                for (u64 sv : seen_v1) {
                    if (sv == canon) { dup = true; break; }
                }
                if (dup) continue;
                seen_v1.push_back(canon);

                // Mode A: Pure Multi-Cut-Edge Assignment (pairs = empty)
                eval_partition(v1, v2, {});

                // Mode B: Midline Firewall Pairing + Multi-Cut-Edge Assignment
                if (use_fw_pair_cut) {
                    std::vector<u64> cur = edges;
                    u64 used_vp = 0;
                    std::vector<std::pair<int, int>> fw_pairs;
                    for (int step = 0; step < 3; ++step) {
                        u64 v1p = v1 & ~used_vp;
                        u64 v2p = v2 & ~used_vp;
                        // Find cut edges
                        std::vector<u64> cuts;
                        for (u64 e : cur) {
                            if ((e & v1p) && (e & v2p)) cuts.push_back(e);
                        }
                        if (cuts.empty()) break;
                        u64 co_seen[64] = {0};
                        int bu = -1, bv = -1;
                        double bscore = 0.0;
                        for (u64 ce : cuts) {
                            for (u64 t1 = ce; t1; t1 &= t1 - 1) {
                                int u = ctz(t1);
                                for (u64 t2 = t1 & (t1 - 1); t2; t2 &= t2 - 1) {
                                    int v = ctz(t2);
                                    if (co_seen[u] & (1ULL << v)) continue;
                                    co_seen[u] |= (1ULL << v);
                                    u64 pm = (1ULL << u) | (1ULL << v);
                                    double sc = 0.0;
                                    bool ok = true;
                                    for (u64 ee : cur) {
                                        u64 hit = ee & pm;
                                        if (!hit) continue;
                                        int c = popc(ee);
                                        double w = (c < 40) ? std::ldexp(1.0, -c) : 0.0;
                                        if (hit == pm) {
                                            bool is_cut = ((ee & v1p) && (ee & v2p));
                                            sc += is_cut ? (2.5 * w) : (1.0 * w);
                                        } else {
                                            if (c <= 2) { ok = false; break; }
                                            sc -= w;
                                        }
                                    }
                                    if (ok && sc > bscore) {
                                        bscore = sc;
                                        bu = u;
                                        bv = v;
                                    }
                                }
                            }
                        }
                        if (bu < 0) break;
                        u64 pm = (1ULL << bu) | (1ULL << bv);
                        used_vp |= pm;
                        fw_pairs.emplace_back(bu, bv);
                        std::vector<u64> nxt;
                        nxt.reserve(cur.size());
                        for (u64 ee : cur) {
                            if ((ee & pm) == pm) continue;
                            nxt.push_back(ee & ~pm);
                        }
                        cur.swap(nxt);
                        eval_partition(v1, v2, fw_pairs);
                    }
                }
            }
        }

        std::sort(cands.begin(), cands.end(), [](const FirewallCutCand& a, const FirewallCutCand& b) {
            return a.score < b.score;
        });
        if (cands.size() > 1) cands.resize(1);
        return cands;
    }

    int solve_with_probe_budget(const std::vector<u64>& edges, int depth_budget,
                                int cur_depth, uint64_t probe_nodes) {
        uint64_t orig_max = max_nodes;
        uint64_t cap = search_nodes + probe_nodes;
        if (cap < orig_max) max_nodes = cap;
        int res = solve(edges, depth_budget, cur_depth);
        max_nodes = orig_max;
        if (res == -2 && search_nodes < orig_max && memo.size() < max_memo) {
            hit_limit = false;
        }
        return res;
    }

    // Theorem IV.1: two 2-lines sharing a vertex => instant Black win
    static bool has_crossing_2lines(const std::vector<u64>& edges) {
        u64 seen = 0;
        for (u64 e : edges) {
            int c = popc(e);
            if (c > 2) break; // edges are sorted by popcount!
            if (c == 2) {
                if (seen & e) return true;
                seen |= e;
            }
        }
        return false;
    }

    // Fixed-point mutual domination (E(u) == E(v)) partial pairing elimination.
    // Returns pairs collected and remaining edges (all edges disjoint from V_P).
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
            u64 killed_e_mask = 0; // only used if m <= 64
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
                // General m > 64: hash incident edge indices + verify exact equality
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
                            // Exact verify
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

    int solve(const std::vector<u64>& edges, int depth_budget = 64, int cur_depth = 0) {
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

        // 0. Instant Theorem IV.1 crossing 2-lines => Black wins immediately!
        if (has_crossing_2lines(edges)) {
            double_2line_prunes++;
            return record_fail(key, depth_budget);
        }

        // 1. O(|E|) Instant ES < 0.5 leaf cut!
        if (use_es_leaf && es_safe_before_black(edges)) {
            es_cuts++;
            int id = (int)policy_nodes.size();
            PolicyNode pn;
            pn.kind = NodeKind::ES_LEAF;
            policy_nodes.push_back(std::move(pn));
            memo.emplace(std::move(key), id);
            return id;
        }

        // 2. Mutual-domination partial pairing elimination (100% lossless!)
        if (use_partial_pair) {
            std::vector<std::pair<int, int>> ppairs;
            std::vector<u64> prem;
            if (extract_mutual_dom_pairs(edges, ppairs, prem)) {
                partial_pair_elims++;
                int cid = solve(prem, depth_budget, cur_depth);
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

        // 3. Eager 2-line domination (Czifra §IV.B): 2-line {s, s'} with deg(s) == 1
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
                        int cid = solve(nxt, next_d, cur_depth + 1);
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
                    int cid = solve(c, depth_budget, cur_depth);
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

        // 5. Instant kappa(P) == 0 Paving leaf cut!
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

        // 5.5 Lemma 3A: Firewall Pairing -> ES < 0.5 instant leaf (catches what Paving(0) missed!)
        if (use_fw_es && use_es_leaf) {
            std::vector<std::pair<int, int>> fwp;
            if (try_firewall_es(edges, fwp)) {
                fw_es_cuts++;
                int id = (int)policy_nodes.size();
                PolicyNode pn;
                pn.kind = NodeKind::FIREWALL_ES;
                pn.pairs = std::move(fwp);
                policy_nodes.push_back(std::move(pn));
                memo.emplace(std::move(key), id);
                return id;
            }
        }

        // 6. Theorem IV.2 (Cut Vertex) & Theorem IV.3 (Bridge Edge) exact 2-connectivity decomposition!
        if ((int)edges.size() >= decomp_min_edges) {
            if (use_cut_vertex) {
                auto cv = find_cut_vertex(edges);
                if (cv.found) {
                    cut_vertex_splits++;
                    u64 vm = 1ULL << cv.cut_v;
                    // Test smaller side e1 (normal) first
                    int c1_norm = solve(cv.e1, depth_budget, cur_depth);
                    if (c1_norm == -2) return -2;
                    if (c1_norm < 0) return record_fail(key, depth_budget);

                    // Try strong on smaller side e1 (v colored Black)
                    std::vector<u64> e1_str;
                    e1_str.reserve(cv.e1.size());
                    for (u64 e : cv.e1) e1_str.push_back(e & ~vm);
                    int c1_str = -1;
                    if (reduce_antichain(e1_str)) {
                        c1_str = solve(e1_str, depth_budget, cur_depth);
                        if (c1_str == -2) return -2;
                    }
                    if (c1_str >= 0) {
                        // Need normal on e2
                        int c2_norm = solve(cv.e2, depth_budget, cur_depth);
                        if (c2_norm == -2) return -2;
                        if (c2_norm < 0) return record_fail(key, depth_budget);
                        int id = (int)policy_nodes.size();
                        PolicyNode pn;
                        pn.kind = NodeKind::CUT_VERTEX;
                        pn.aux_u = cv.cut_v;
                        pn.aux_edges1 = std::move(cv.e2); // normal side
                        pn.child1 = c2_norm;
                        pn.child2 = c1_str;
                        policy_nodes.push_back(std::move(pn));
                        memo.emplace(std::move(key), id);
                        return id;
                    } else {
                        // Must win strong on e2
                        std::vector<u64> e2_str;
                        e2_str.reserve(cv.e2.size());
                        for (u64 e : cv.e2) e2_str.push_back(e & ~vm);
                        int c2_str = -1;
                        if (reduce_antichain(e2_str)) {
                            c2_str = solve(e2_str, depth_budget, cur_depth);
                            if (c2_str == -2) return -2;
                        }
                        if (c2_str < 0) return record_fail(key, depth_budget);
                        int id = (int)policy_nodes.size();
                        PolicyNode pn;
                        pn.kind = NodeKind::CUT_VERTEX;
                        pn.aux_u = cv.cut_v;
                        pn.aux_edges1 = std::move(cv.e1); // normal side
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
                    // Test smaller side e1 (without bridge) first
                    int c1_no = solve(be.e1, depth_budget, cur_depth);
                    if (c1_no == -2) return -2;
                    if (c1_no < 0) return record_fail(key, depth_budget);

                    // Case A: give bridge piece (plus iso vertices) to side 1
                    u64 v1_full = be.v1_mask | be.iso_mask;
                    u64 b1 = be.bridge_e & v1_full;
                    int c1_with = -1;
                    if (popc(b1) >= 2) {
                        std::vector<u64> e1_with = be.e1;
                        e1_with.push_back(b1);
                        if (reduce_antichain(e1_with)) {
                            c1_with = solve(e1_with, depth_budget, cur_depth);
                            if (c1_with == -2) return -2;
                        }
                    }
                    if (c1_with >= 0) {
                        int c2_no = solve(be.e2, depth_budget, cur_depth);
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
                        // Case B: give bridge piece (plus iso vertices) to side 2
                        u64 v2_full = be.v2_mask | be.iso_mask;
                        u64 b2 = be.bridge_e & v2_full;
                        int c2_with = -1;
                        if (popc(b2) >= 2) {
                            std::vector<u64> e2_with = be.e2;
                            e2_with.push_back(b2);
                            if (reduce_antichain(e2_with)) {
                                c2_with = solve(e2_with, depth_budget, cur_depth);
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

        // 6.5 Lemma 1 & Lemma 2: Zero-Waste Peel + Tight Balanced Firewall-Cut
        // IMPORTANT: Sufficient condition only! If all candidates fail, fall through to normal search.
        if (use_fw_cut && (int)edges.size() >= fw_cut_min_edges) {
            auto fcands = find_firewall_cuts(edges, cur_depth);
            for (auto& cand : fcands) {
                fw_cut_attempts++;
                uint64_t probe = cand.zero_search_peel ? 400 : 250;
                bool first_is_1 = (cand.es1 < cand.es2);
                int c1 = -1, c2 = -1;
                if (first_is_1) {
                    c1 = solve_with_probe_budget(cand.e1_sub, depth_budget, cur_depth + 1, probe);
                    if (c1 >= 0) {
                        c2 = solve_with_probe_budget(cand.e2_sub, depth_budget, cur_depth + 1, probe);
                    }
                } else {
                    c2 = solve_with_probe_budget(cand.e2_sub, depth_budget, cur_depth + 1, probe);
                    if (c2 >= 0) {
                        c1 = solve_with_probe_budget(cand.e1_sub, depth_budget, cur_depth + 1, probe);
                    }
                }
                if (search_nodes >= max_nodes || memo.size() >= max_memo) {
                    hit_limit = true;
                    return -2;
                }
                if (c1 >= 0 && c2 >= 0) {
                    fw_cut_splits++;
                    if (!cand.pairs.empty()) fw_pair_cut_splits++;
                    int id = (int)policy_nodes.size();
                    PolicyNode pn;
                    pn.kind = NodeKind::FIREWALL_CUT;
                    pn.pairs = std::move(cand.pairs);
                    pn.aux_mask1 = cand.v1_mask;
                    pn.aux_edges1 = std::move(cand.e1_orig);
                    pn.child1 = c1;
                    pn.child2 = c2;
                    policy_nodes.push_back(std::move(pn));
                    memo.emplace(std::move(key), id);
                    return id;
                }
            }
        }

        // 7. Branch on Black moves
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

            // Instant ES < 1.0 before White moves!
            if (use_es_after_b && es_safe_before_white(after_b)) {
                es_after_b_cuts++;
                covered_black |= bx;
                replies.emplace_back(bi, -1);
                next_ids.emplace_back(bi, get_es_white_leaf());
                continue;
            }

            // HSP Piling check
            if (use_paving && use_hsp && !forced) {
                bool aborted = false;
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

            // Lemma 3B: Firewall Pairing -> ES < 1.0 before White moves (after HSP piling!)
            if (use_fw_es && use_es_after_b) {
                std::vector<std::pair<int, int>> fwp_w;
                if (try_firewall_es_white(after_b, fwp_w)) {
                    fw_es_white_cuts++;
                    int leaf_id = (int)policy_nodes.size();
                    PolicyNode lpn;
                    lpn.kind = NodeKind::FIREWALL_ES_WHITE;
                    lpn.pairs = std::move(fwp_w);
                    policy_nodes.push_back(std::move(lpn));
                    covered_black |= bx;
                    replies.emplace_back(bi, -1);
                    next_ids.emplace_back(bi, leaf_id);
                    continue;
                }
            }

            // White move list with kappa guidance + White-side vertex domination pruning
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
                                if (ab2) {
                                    tight_budget = false;
                                    break;
                                }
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

                // White-side vertex domination filter (100% lossless: if E(u) >= E(v), skip v)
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
                int cid = solve(nxt, next_d, cur_depth + 1);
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
            } else if (pn.kind == NodeKind::PARTIAL_PAIR || pn.kind == NodeKind::EAGER_2LINE) {
                push_cid(pn.child1);
            } else if (pn.kind == NodeKind::CUT_VERTEX || pn.kind == NodeKind::BRIDGE_EDGE ||
                       pn.kind == NodeKind::FIREWALL_CUT) {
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
            } else if (pn.kind == NodeKind::FIREWALL_ES) {
                out << "\"kind\": \"firewall_es\", \"pairs\": [";
                for (size_t j = 0; j < pn.pairs.size(); ++j) {
                    if (j) out << ", ";
                    out << "[" << pn.pairs[j].first << ", " << pn.pairs[j].second << "]";
                }
                out << "]";
            } else if (pn.kind == NodeKind::FIREWALL_ES_WHITE) {
                out << "\"kind\": \"firewall_es_white\", \"pairs\": [";
                for (size_t j = 0; j < pn.pairs.size(); ++j) {
                    if (j) out << ", ";
                    out << "[" << pn.pairs[j].first << ", " << pn.pairs[j].second << "]";
                }
                out << "]";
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
            } else if (pn.kind == NodeKind::FIREWALL_CUT) {
                out << "\"kind\": \"firewall_cut\", \"pairs\": [";
                for (size_t j = 0; j < pn.pairs.size(); ++j) {
                    if (j) out << ", ";
                    out << "[" << pn.pairs[j].first << ", " << pn.pairs[j].second << "]";
                }
                out << "], \"v1_mask\": " << pn.aux_mask1
                    << ", \"e1_orig\": [";
                for (size_t j = 0; j < pn.aux_edges1.size(); ++j) {
                    if (j) out << ", ";
                    out << pn.aux_edges1[j];
                }
                out << "], \"child1\": " << remap[pn.child1]
                    << ", \"child2\": " << remap[pn.child2];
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
    std::string mode = "czifra";
    std::string duties_str;
    std::string duties_file;
    std::string export_path;
    int n_cells = 16;
    int depth_budget = 64;
    uint64_t max_nodes = 2000000;
    size_t max_memo = 500000;
    int max_kappa_q = 4;
    uint64_t oracle_cap = 200000;
    int decomp_min_edges = 6;
    int fw_cut_min_edges = 12;
    int fw_max_cut_edges = 3;
    double fw_max_es_penalty = 0.15;
    int geom_w = 0;

    // Fine-grained toggles for ablation
    int f_es = -1, f_es_ab = -1, f_pp = -1, f_e2 = -1, f_wd = -1, f_cv = -1, f_be = -1;
    int f_paving = -1, f_hsp = -1, f_kg = -1, f_comp = -1;
    int f_fw_es = -1, f_fw_cut = -1, f_fw_pair = -1;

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
        else if (a == "--fw-es") f_fw_es = 1;
        else if (a == "--no-fw-es") f_fw_es = 0;
        else if (a == "--fw-cut") f_fw_cut = 1;
        else if (a == "--no-fw-cut") f_fw_cut = 0;
        else if (a == "--fw-pair") f_fw_pair = 1;
        else if (a == "--no-fw-pair") f_fw_pair = 0;
        else if (a == "--fw-min-edges" && i + 1 < argc) fw_cut_min_edges = std::stoi(argv[++i]);
        else if (a == "--fw-max-cut" && i + 1 < argc) fw_max_cut_edges = std::stoi(argv[++i]);
        else if (a == "--fw-es-pen" && i + 1 < argc) fw_max_es_penalty = std::stod(argv[++i]);
        else if (a == "--geom" && i + 1 < argc) geom_w = std::stoi(argv[++i]);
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
    solver.fw_cut_min_edges = fw_cut_min_edges;
    solver.fw_max_cut_edges = fw_max_cut_edges;
    solver.fw_max_es_penalty = fw_max_es_penalty;
    solver.geom_w = geom_w;

    if (mode == "baseline") {
        solver.use_paving = true;
        solver.use_hsp = true;
        solver.use_kappa_guide = true;
        solver.use_comp_split = true;
        solver.use_es_leaf = false;
        solver.use_es_after_b = false;
        solver.use_partial_pair = false;
        solver.use_eager_2line = false;
        solver.use_white_dom = false;
        solver.use_cut_vertex = false;
        solver.use_bridge_edge = false;
        solver.use_fw_es = false;
        solver.use_fw_cut = false;
        solver.use_fw_pair_cut = false;
    } else if (mode == "czifra") {
        // Pure Czifra-2021 baseline (no new Track 47 lemmas)
        solver.use_paving = true;
        solver.use_hsp = true;
        solver.use_kappa_guide = true;
        solver.use_comp_split = true;
        solver.use_es_leaf = true;
        solver.use_es_after_b = true;
        solver.use_partial_pair = true;
        solver.use_eager_2line = true;
        solver.use_white_dom = true;
        solver.use_cut_vertex = true;
        solver.use_bridge_edge = true;
        solver.use_fw_es = false;
        solver.use_fw_cut = false;
        solver.use_fw_pair_cut = false;
    } else {
        // Full Track 47: Czifra + Firewall-ES + Midline Firewall-Cut
        solver.use_paving = true;
        solver.use_hsp = true;
        solver.use_kappa_guide = true;
        solver.use_comp_split = true;
        solver.use_es_leaf = true;
        solver.use_es_after_b = true;
        solver.use_partial_pair = true;
        solver.use_eager_2line = true;
        solver.use_white_dom = true;
        solver.use_cut_vertex = true;
        solver.use_bridge_edge = true;
        solver.use_fw_es = true;
        solver.use_fw_cut = true;
        solver.use_fw_pair_cut = true;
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
    if (f_fw_es >= 0) solver.use_fw_es = f_fw_es;
    if (f_fw_cut >= 0) solver.use_fw_cut = f_fw_cut;
    if (f_fw_pair >= 0) solver.use_fw_pair_cut = f_fw_pair;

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
              << " es=" << solver.es_cuts
              << " es_ab=" << solver.es_after_b_cuts
              << " pp=" << solver.partial_pair_elims
              << " e2=" << solver.eager_2line_elims
              << " d2=" << solver.double_2line_prunes
              << " wd=" << solver.white_dom_prunes
              << " comp=" << solver.comp_splits
              << " cv=" << solver.cut_vertex_splits
              << " be=" << solver.bridge_edge_splits
              << " fw_es=" << solver.fw_es_cuts
              << " fw_esw=" << solver.fw_es_white_cuts
              << " fw_att=" << solver.fw_cut_attempts
              << " fw_cut=" << solver.fw_cut_splits
              << " fw_pcut=" << solver.fw_pair_cut_splits
              << " hsp=" << solver.hsp_piled_moves
              << " oracle=" << solver.oracle.calls
              << " ms=" << ms << "\n";

    if (root_id >= 0 && !export_path.empty()) {
        solver.export_json(export_path, root_id, duties);
        std::cout << "EXPORTED=" << export_path << "\n";
    }
    return 0;
}
