// G7 PavingOracle + kappa(P) + HSP Piling + Connected-Component Defense Solver
// Single-threaded, Bounded Memory, up to 64 cells (uint64_t bitmask).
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
        // Keep canonical sorted order inside component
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

        // Connected-component split inside PavingOracle when budget == 0 (or small)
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
                    // Sum of min kappa across components <= budget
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

        // Prefer high-conflict size-2 edge if budget > 0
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

// ---------------- Main Defense Solver ----------------
enum class NodeKind { PAVING_LEAF, SPLIT_COMPS, INTERNAL };

struct PolicyNode {
    NodeKind kind = NodeKind::INTERNAL;
    std::vector<std::pair<int, int>> pairs;          // PAVING_LEAF
    std::vector<int> comp_ids;                       // SPLIT_COMPS (disjoint sub-policies)
    std::vector<std::pair<int, int>> replies;        // INTERNAL: (black_cell, white_cell)
    std::vector<std::pair<int, int>> next_node_ids;  // INTERNAL: (black_cell, child_node_id)
};

struct DefenseSolver {
    int n_cells = 0;
    bool use_paving = true;
    bool use_hsp = true;
    bool use_kappa_guide = true;
    bool use_es_leaf = false;
    bool use_comp_split = true;
    int max_kappa_query = 4;
    size_t max_memo = 500000;
    uint64_t max_nodes = 5000000;

    uint64_t search_nodes = 0;
    uint64_t memo_hits = 0;
    uint64_t paving_cuts = 0;
    uint64_t comp_splits = 0;
    uint64_t hsp_piled_moves = 0;
    uint64_t kappa_prunes = 0;
    uint64_t es_cuts = 0;
    bool hit_limit = false;

    PavingOracle oracle;
    std::unordered_map<EdgeList, int, EdgeListHash> memo;
    std::unordered_map<EdgeList, int, EdgeListHash> fail_depth;
    std::vector<PolicyNode> policy_nodes;

    static bool es_safe_before_black(const std::vector<u64>& edges) {
        u64 total = 0;
        for (u64 e : edges) {
            int c = popc(e);
            if (c <= 1) return false;
            if (c < 30) {
                total += (1ULL << (30 - c));
                if (total >= (1ULL << 29)) return false;
            }
        }
        return true;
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

        // 0. Connected-component decomposition!
        if (use_comp_split && edges.size() >= 2) {
            auto comps = split_components(edges);
            if (comps.size() >= 2) {
                comp_splits++;
                // Solve smallest components first (fail fast!)
                std::sort(comps.begin(), comps.end(), [](const auto& a, const auto& b) {
                    if (a.size() != b.size()) return a.size() < b.size();
                    return a[0] < b[0];
                });
                std::vector<int> cids;
                cids.reserve(comps.size());
                for (const auto& c : comps) {
                    int cid = solve(c, depth_budget);
                    if (cid == -2) return -2;
                    if (cid < 0) {
                        memo[key] = -1;
                        fail_depth[key] = std::max(fail_depth[key], depth_budget);
                        return -1;
                    }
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

        // 1. Instant ES cut (optional)
        if (use_es_leaf && es_safe_before_black(edges)) {
            es_cuts++;
            int id = (int)policy_nodes.size();
            PolicyNode pn;
            pn.kind = NodeKind::PAVING_LEAF;
            policy_nodes.push_back(std::move(pn));
            memo.emplace(std::move(key), id);
            return id;
        }

        // 2. Instant kappa(P) == 0 Paving leaf cut!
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
            if (dead) {
                memo[key] = -1;
                fail_depth[key] = std::max(fail_depth[key], depth_budget);
                return -1;
            }

            // 3. HSP Piling check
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

            // 4. White move list with kappa guidance + tight-budget pruning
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
                        memo[key] = -1;
                        fail_depth[key] = std::max(fail_depth[key], depth_budget);
                        return -1;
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
                        // If kb == depth_budget (tight budget!), ONLY vertices w that belong to
                        // SOME optimal kb-white paving solution can achieve kappa(P+b+w) <= kb - 1!
                        // Enumerate all such vertices by iteratively forbidding found whites!
                        if (kb == depth_budget && depth_budget < 64) {
                            tight_budget = true;
                            u64 all_opt_w = kpr.whites;
                            u64 allow_w = active_after & ~all_opt_w;
                            while (allow_w) {
                                bool ab2 = false;
                                PavingResult r2 = oracle.solve_limit(after_b, kb, active_after, allow_w, &ab2);
                                if (ab2) {
                                    // Oracle aborted; fall back to full list for soundness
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

                std::vector<int> hint_v, rest_v;
                for (u64 t = active_after; t; t &= t - 1) {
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
            for (int wi : wmoves) {
                u64 wy = 1ULL << wi;
                std::vector<u64> nxt;
                nxt.reserve(after_b.size());
                for (u64 e : after_b) {
                    if (!(e & wy)) nxt.push_back(e);
                }
                if (!reduce_antichain(nxt)) continue;
                int cid = solve(nxt, depth_budget - 1);
                if (cid == -2) return -2;
                if (cid >= 0) {
                    chosen_w = wi;
                    chosen_child = cid;
                    break;
                }
            }
            if (chosen_w < 0) {
                memo[key] = -1;
                fail_depth[key] = std::max(fail_depth[key], depth_budget);
                return -1;
            }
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
        while (!stack.empty()) {
            int u = stack.back();
            stack.pop_back();
            const auto& pn = policy_nodes[u];
            if (pn.kind == NodeKind::INTERNAL) {
                for (auto [b, cid] : pn.next_node_ids) {
                    if (remap[cid] < 0) {
                        remap[cid] = (int)order.size();
                        order.push_back(cid);
                        stack.push_back(cid);
                    }
                }
            } else if (pn.kind == NodeKind::SPLIT_COMPS) {
                for (int cid : pn.comp_ids) {
                    if (remap[cid] < 0) {
                        remap[cid] = (int)order.size();
                        order.push_back(cid);
                        stack.push_back(cid);
                    }
                }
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
            } else if (pn.kind == NodeKind::SPLIT_COMPS) {
                out << "\"kind\": \"split\", \"children\": [";
                for (size_t j = 0; j < pn.comp_ids.size(); ++j) {
                    if (j) out << ", ";
                    out << remap[pn.comp_ids[j]];
                }
                out << "]";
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
    std::string mode = "paving";
    std::string duties_str;
    std::string duties_file;
    std::string export_path;
    int n_cells = 16;
    int depth_budget = 64;
    uint64_t max_nodes = 2000000;
    size_t max_memo = 500000;
    int max_kappa_q = 4;
    bool kappa_only = false;
    bool no_comp = false;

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
        else if (a == "--export" && i + 1 < argc) export_path = argv[++i];
        else if (a == "--kappa-only") kappa_only = true;
        else if (a == "--no-comp") no_comp = true;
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

    if (kappa_only) {
        PavingOracle po;
        po.node_cap = 2000000;
        auto t0 = std::chrono::steady_clock::now();
        PavingResult res;
        int k = po.compute_kappa(duties, 0, max_kappa_q, res);
        auto t1 = std::chrono::steady_clock::now();
        double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
        std::cout << "KAPPA=" << k << " ms=" << ms << " bb_nodes=" << po.bb_nodes
                  << " whites=" << res.whites << " pairs=" << res.pairs.size() << "\n";
        return 0;
    }

    DefenseSolver solver;
    solver.n_cells = n_cells;
    solver.max_nodes = max_nodes;
    solver.max_memo = max_memo;
    solver.max_kappa_query = max_kappa_q;
    solver.use_comp_split = !no_comp;

    if (mode == "minimax") {
        solver.use_paving = false;
        solver.use_hsp = false;
        solver.use_kappa_guide = false;
        solver.use_es_leaf = false;
        solver.use_comp_split = false;
    } else if (mode == "es") {
        solver.use_paving = false;
        solver.use_hsp = false;
        solver.use_kappa_guide = false;
        solver.use_es_leaf = true;
        solver.use_comp_split = false;
    } else if (mode == "paving_no_hsp") {
        solver.use_paving = true;
        solver.use_hsp = false;
        solver.use_kappa_guide = true;
        solver.use_es_leaf = false;
    } else {
        solver.use_paving = true;
        solver.use_hsp = true;
        solver.use_kappa_guide = true;
        solver.use_es_leaf = false;
    }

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
              << " paving_cuts=" << solver.paving_cuts
              << " comp_splits=" << solver.comp_splits
              << " hsp_piled=" << solver.hsp_piled_moves
              << " kappa_prunes=" << solver.kappa_prunes
              << " oracle_calls=" << solver.oracle.calls
              << " ms=" << ms << "\n";

    if (root_id >= 0 && !export_path.empty()) {
        solver.export_json(export_path, root_id, duties);
        std::cout << "EXPORTED=" << export_path << "\n";
    }
    return 0;
}
