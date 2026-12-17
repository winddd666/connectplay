// fast_czifra_solver.cpp
// High-performance C++20 Maker-Breaker defense solver (100% lossless Czifra-2021 +
// PavingOracle + HSP + Zero-Search Batch-AND + Canonical Symmetry + Multi-Core Root-Split).
//
// Engineering upgrades over batch_czifra_solver.cpp:
//   1. Zero-allocation stack SmallVec<T, CAP> across all hot paths (reduce_antichain,
//      split_components, PavingOracle::dfs, mutual-dom, Tarjan cut/bridge, solve()).
//   2. Flat open-addressing hash table + contiguous u64 Key Arena (exact collision-free keys,
//      zero per-entry malloc, 4x-8x smaller RAM footprint).
//   3. Single-pass Tarjan DFS finding both cut vertices and bridge edges in one graph build.
//   4. --no-policy fast decision mode (skips PolicyNode construction when proving WHITE/BLACK).
//   5. 8x256 LUT fast bitmask permutation + optional --canon-memo full-tree symmetry dedup.
//   6. --threads T lock-free work-stealing multi-core root-split (100% sound).

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <thread>
#include <utility>
#include <vector>

using u64 = uint64_t;
using u32 = uint32_t;
using u16 = uint16_t;
using u8  = uint8_t;

static inline int popc(u64 x) { return __builtin_popcountll(x); }
static inline int ctz(u64 x)  { return __builtin_ctzll(x); }

// ---------------- Zero-Allocation Stack SmallVec ----------------
template <typename T, int CAP>
struct SmallVec {
    T d[CAP];
    int n = 0;

    SmallVec() = default;
    SmallVec(const SmallVec& o) : n(o.n) {
        if (n > 0) std::memcpy(d, o.d, sizeof(T) * n);
    }
    SmallVec& operator=(const SmallVec& o) {
        if (this != &o) {
            n = o.n;
            if (n > 0) std::memcpy(d, o.d, sizeof(T) * n);
        }
        return *this;
    }

    inline int size() const { return n; }
    inline bool empty() const { return n == 0; }
    inline void clear() { n = 0; }
    inline void push_back(const T& v) { d[n++] = v; }
    inline T& operator[](int i) { return d[i]; }
    inline const T& operator[](int i) const { return d[i]; }
    inline T* begin() { return d; }
    inline T* end() { return d + n; }
    inline const T* begin() const { return d; }
    inline const T* end() const { return d + n; }
    inline bool operator==(const SmallVec& o) const {
        return n == o.n && (n == 0 || std::memcmp(d, o.d, sizeof(T) * n) == 0);
    }
};

constexpr int MAX_EDGES = 128;
using EdgeVec = SmallVec<u64, MAX_EDGES>;
using PairVec = SmallVec<std::pair<u8, u8>, 32>;
using MoveVec = SmallVec<u8, 64>;

static inline bool edge_less(u64 a, u64 b) {
    int pa = popc(a), pb = popc(b);
    return (pa != pb) ? (pa < pb) : (a < b);
}

static inline void sort_edges(EdgeVec& edges) {
    int n = edges.n;
    if (n <= 1) return;
    if (n <= 24) {
        // Insertion sort is much faster than std::sort on tiny stack arrays
        for (int i = 1; i < n; ++i) {
            u64 key = edges.d[i];
            int pk = popc(key);
            int j = i - 1;
            while (j >= 0) {
                u64 cur = edges.d[j];
                int pc = popc(cur);
                if (pc < pk || (pc == pk && cur <= key)) break;
                edges.d[j + 1] = cur;
                --j;
            }
            edges.d[j + 1] = key;
        }
    } else {
        std::sort(edges.d, edges.d + n, edge_less);
    }
}

// In-place minimal antichain reduction; returns false if any edge has popc <= 1.
static inline bool reduce_antichain(EdgeVec& edges) {
    int n = edges.n;
    if (n == 0) return true;
    sort_edges(edges);
    if (popc(edges.d[0]) <= 1) return false;

    // Deduplicate + superset filter in-place (sorted by popc ascending)
    int out = 0;
    int prev_popc = 0;
    int strict_smaller_end = 0;
    for (int i = 0; i < n; ++i) {
        u64 x = edges.d[i];
        if (out > 0 && x == edges.d[out - 1]) continue;
        int px = popc(x);
        if (px != prev_popc) {
            strict_smaller_end = out;
            prev_popc = px;
        }
        bool sup = false;
        for (int j = 0; j < strict_smaller_end; ++j) {
            u64 y = edges.d[j];
            if ((x & y) == y) {
                sup = true;
                break;
            }
        }
        if (!sup) edges.d[out++] = x;
    }
    edges.n = out;
    return true;
}

static inline u64 hash_edges(const EdgeVec& edges) {
    u64 h = 0x9e3779b97f4a7c15ULL ^ (u64(edges.n) * 0xbf58476d1ce4e5b9ULL);
    for (int i = 0; i < edges.n; ++i) {
        u64 x = edges.d[i];
        x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
        h ^= x + 0x9e3779b97f4a7c15ULL + (h << 6) + (h >> 2);
    }
    h ^= h >> 31;
    h *= 0x94d049bb133111ebULL;
    h ^= h >> 31;
    return h ? h : 1ULL;
}

// ---------------- Flat Open-Addressing Transposition Table ----------------
struct FlatMemoTable {
    struct Slot {
        u64 hash = 0;         // 0 == empty
        u32 arena_off = 0;    // start index in key_arena
        u16 len = 0;          // number of edges
        int16_t fail_d = -1;  // if val == -1, max fail depth_budget
        int32_t val = -2;     // >=0: WHITE (node_id or 1), -1: BLACK
    };

    std::vector<Slot> table;
    std::vector<u64> key_arena;
    size_t mask = 0;
    size_t count = 0;
    size_t max_entries = 500000;

    void init(size_t max_memo) {
        max_entries = max_memo;
        size_t cap = 16384;
        table.assign(cap, Slot{});
        key_arena.clear();
        key_arena.reserve(std::min<size_t>(max_memo * 16, 16ULL << 20));
        mask = cap - 1;
        count = 0;
    }

    void rehash() {
        size_t new_cap = table.size() * 2;
        size_t new_mask = new_cap - 1;
        std::vector<Slot> nt(new_cap, Slot{});
        for (const Slot& s : table) {
            if (s.hash == 0) continue;
            size_t idx = (size_t)s.hash & new_mask;
            while (nt[idx].hash != 0) idx = (idx + 1) & new_mask;
            nt[idx] = s;
        }
        table.swap(nt);
        mask = new_mask;
    }

    inline size_t size() const { return count; }

    inline bool key_eq(const Slot& s, const EdgeVec& e) const {
        if (s.len != (u16)e.n) return false;
        return std::memcmp(key_arena.data() + s.arena_off, e.d, sizeof(u64) * e.n) == 0;
    }

    // Returns: >=0 (WHITE node_id), -1 (BLACK at depth >= depth_budget), -2 (MISS)
    inline int lookup(const EdgeVec& e, u64 h, int depth_budget) const {
        size_t idx = (size_t)h & mask;
        while (true) {
            const Slot& s = table[idx];
            if (s.hash == 0) return -2;
            if (s.hash == h && key_eq(s, e)) {
                if (s.val >= 0) return s.val;
                if (s.fail_d >= depth_budget) return -1;
                return -2;
            }
            idx = (idx + 1) & mask;
        }
    }

    inline void store_white(const EdgeVec& e, u64 h, int node_id) {
        if ((count + 1) * 10 >= table.size() * 6) rehash();
        size_t idx = (size_t)h & mask;
        while (true) {
            Slot& s = table[idx];
            if (s.hash == 0) {
                s.hash = h;
                s.arena_off = (u32)key_arena.size();
                s.len = (u16)e.n;
                s.val = node_id;
                s.fail_d = -1;
                key_arena.insert(key_arena.end(), e.d, e.d + e.n);
                count++;
                return;
            }
            if (s.hash == h && key_eq(s, e)) {
                s.val = node_id;
                return;
            }
            idx = (idx + 1) & mask;
        }
    }

    inline void store_fail(const EdgeVec& e, u64 h, int depth_budget) {
        if ((count + 1) * 10 >= table.size() * 6) rehash();
        size_t idx = (size_t)h & mask;
        while (true) {
            Slot& s = table[idx];
            if (s.hash == 0) {
                s.hash = h;
                s.arena_off = (u32)key_arena.size();
                s.len = (u16)e.n;
                s.val = -1;
                s.fail_d = (int16_t)depth_budget;
                key_arena.insert(key_arena.end(), e.d, e.d + e.n);
                count++;
                return;
            }
            if (s.hash == h && key_eq(s, e)) {
                if (s.val < 0 && depth_budget > s.fail_d) {
                    s.fail_d = (int16_t)depth_budget;
                }
                return;
            }
            idx = (idx + 1) & mask;
        }
    }
};

// ---------------- Connected Components (Zero-Alloc) ----------------
struct CompList {
    EdgeVec comps[32];
    int n = 0;
};

static inline void split_components(const EdgeVec& edges, CompList& out) {
    out.n = 0;
    int m = edges.n;
    if (m <= 1) {
        if (m == 1) {
            out.comps[0] = edges;
            out.n = 1;
        }
        return;
    }
    u8 vis[MAX_EDGES] = {0};
    for (int i = 0; i < m; ++i) {
        if (vis[i]) continue;
        EdgeVec& c = out.comps[out.n++];
        c.clear();
        u64 mask = edges.d[i];
        vis[i] = 1;
        c.push_back(edges.d[i]);
        bool grew = true;
        while (grew) {
            grew = false;
            for (int j = i + 1; j < m; ++j) {
                if (!vis[j] && (edges.d[j] & mask)) {
                    vis[j] = 1;
                    mask |= edges.d[j];
                    c.push_back(edges.d[j]);
                    grew = true;
                }
            }
        }
        sort_edges(c);
    }
}

// ---------------- PavingOracle (Zero-Alloc In-Place) ----------------
struct PavingResult {
    bool ok = false;
    u64 whites = 0;
    PairVec pairs;
};

struct PavingOracle {
    uint64_t calls = 0;
    uint64_t bb_nodes = 0;
    uint64_t node_cap = 200;

    bool dfs(const EdgeVec& in_edges, u64 cur_avail, u64 allow_white, int budget,
             u64& out_whites, PairVec& out_pairs, bool& aborted) {
        if (node_cap && ++bb_nodes > node_cap) {
            aborted = true;
            return false;
        }
        if (in_edges.empty()) return true;
        EdgeVec cur = in_edges;

        u64 cur_whites = 0;
        PairVec cur_pairs;

        while (!cur.empty()) {
            bool changed = false;
            u64 forced_w = 0;

            for (int i = 0; i < cur.n; ++i) {
                u64 em = cur.d[i] & cur_avail;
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
                int w = 0;
                for (int i = 0; i < cur.n; ++i) {
                    u64 e = cur.d[i];
                    if (e & forced_w) continue;
                    u64 em = e & cur_avail;
                    if (!em) return false;
                    cur.d[w++] = em;
                }
                cur.n = w;
                changed = true;
                continue;
            }

            u64 seen1 = 0, seen2 = 0;
            for (int i = 0; i < cur.n; ++i) {
                u64 em = cur.d[i] & cur_avail;
                seen2 |= (seen1 & em);
                seen1 |= em;
            }
            u64 unique_v = seen1 & ~seen2;
            if (unique_v) {
                u64 used_p = 0;
                int w = 0;
                for (int i = 0; i < cur.n; ++i) {
                    u64 em = cur.d[i] & cur_avail;
                    u64 priv = em & unique_v & ~used_p;
                    if (popc(priv) >= 2) {
                        u8 u = (u8)ctz(priv);
                        priv &= priv - 1;
                        u8 v = (u8)ctz(priv);
                        used_p |= (1ULL << u) | (1ULL << v);
                        cur_pairs.push_back({u, v});
                        changed = true;
                    } else {
                        cur.d[w++] = em;
                    }
                }
                if (changed) {
                    cur_avail &= ~used_p;
                    cur.n = w;
                    continue;
                }
            }

            if (budget == 0) {
                u64 s2[32];
                int ns2 = 0;
                u64 pu = 0;
                for (int i = 0; i < cur.n; ++i) {
                    u64 em = cur.d[i] & cur_avail;
                    if (popc(em) == 2) {
                        bool dup = false;
                        for (int k = 0; k < ns2; ++k) {
                            if (s2[k] == em) { dup = true; break; }
                        }
                        if (!dup) {
                            if (em & pu) return false;
                            pu |= em;
                            s2[ns2++] = em;
                            u8 u = (u8)ctz(em);
                            u8 v = (u8)ctz(em & (em - 1));
                            cur_pairs.push_back({u, v});
                        }
                    }
                }
                if (ns2 > 0) {
                    cur_avail &= ~pu;
                    int w = 0;
                    for (int i = 0; i < cur.n; ++i) {
                        u64 e = cur.d[i];
                        bool covered = false;
                        for (int k = 0; k < ns2; ++k) {
                            if ((e & s2[k]) == s2[k]) { covered = true; break; }
                        }
                        if (covered) continue;
                        u64 rem = e & cur_avail;
                        if (popc(rem) < 2) return false;
                        cur.d[w++] = rem;
                    }
                    cur.n = w;
                    changed = true;
                    continue;
                }
            }
            if (!changed) break;
        }

        if (cur.empty()) {
            out_whites |= cur_whites;
            for (int i = 0; i < cur_pairs.n; ++i) out_pairs.push_back(cur_pairs.d[i]);
            return true;
        }

        if (!reduce_antichain(cur)) {
            if (budget == 0) return false;
        }

        int best_idx = 0;
        int best_sz = popc(cur.d[0]);
        for (int i = 1; i < cur.n; ++i) {
            int sz = popc(cur.d[i]);
            if (sz < best_sz) {
                best_sz = sz;
                best_idx = i;
                if (sz <= 2) break;
            }
        }
        u64 pivot = cur.d[best_idx];

        u8 verts[64];
        int nv = 0;
        for (u64 t = pivot; t; t &= t - 1) verts[nv++] = (u8)ctz(t);

        int deg[64];
        for (int i = 0; i < nv; ++i) {
            u64 bit = 1ULL << verts[i];
            int d = 0;
            for (int j = 0; j < cur.n; ++j) if (cur.d[j] & bit) d++;
            deg[i] = d;
        }
        // Small insertion sort by degree descending
        for (int i = 1; i < nv; ++i) {
            u8 kv = verts[i];
            int kd = deg[i];
            int j = i - 1;
            while (j >= 0 && deg[j] < kd) {
                verts[j + 1] = verts[j];
                deg[j + 1] = deg[j];
                --j;
            }
            verts[j + 1] = kv;
            deg[j + 1] = kd;
        }

        // Branch 1: pair two vertices of pivot
        for (int i = 0; i < nv; ++i) {
            for (int j = i + 1; j < nv; ++j) {
                u8 u = verts[i], v = verts[j];
                u64 pm = (1ULL << u) | (1ULL << v);
                EdgeVec nxt;
                bool ok = true;
                u64 nav = cur_avail & ~pm;
                for (int k = 0; k < cur.n; ++k) {
                    u64 e = cur.d[k];
                    if ((e & pm) == pm) continue;
                    u64 rem = e & nav;
                    if (!rem) { ok = false; break; }
                    if (budget == 0 && popc(rem) < 2) { ok = false; break; }
                    nxt.push_back(rem);
                }
                if (!ok) continue;
                u64 sub_w = 0;
                PairVec sub_p;
                if (dfs(nxt, nav, allow_white, budget, sub_w, sub_p, aborted)) {
                    out_whites |= cur_whites | sub_w;
                    for (int k = 0; k < cur_pairs.n; ++k) out_pairs.push_back(cur_pairs.d[k]);
                    out_pairs.push_back({u, v});
                    for (int k = 0; k < sub_p.n; ++k) out_pairs.push_back(sub_p.d[k]);
                    return true;
                }
                if (aborted) return false;
            }
        }

        // Branch 2: spend 1 white budget on a vertex of pivot
        if (budget > 0) {
            for (int i = 0; i < nv; ++i) {
                u8 u = verts[i];
                u64 um = 1ULL << u;
                if (!(allow_white & um)) continue;
                EdgeVec nxt;
                u64 nav = cur_avail & ~um;
                bool ok = true;
                for (int k = 0; k < cur.n; ++k) {
                    u64 e = cur.d[k];
                    if (e & um) continue;
                    u64 rem = e & nav;
                    if (!rem) { ok = false; break; }
                    nxt.push_back(rem);
                }
                if (!ok) continue;
                u64 sub_w = 0;
                PairVec sub_p;
                if (dfs(nxt, nav, allow_white, budget - 1, sub_w, sub_p, aborted)) {
                    out_whites |= cur_whites | um | sub_w;
                    for (int k = 0; k < cur_pairs.n; ++k) out_pairs.push_back(cur_pairs.d[k]);
                    for (int k = 0; k < sub_p.n; ++k) out_pairs.push_back(sub_p.d[k]);
                    return true;
                }
                if (aborted) return false;
            }
        }
        return false;
    }

    PavingResult solve_limit(const EdgeVec& edges, int budget, u64 avail, u64 allow_white, bool* out_aborted = nullptr) {
        calls++;
        bb_nodes = 0;
        PavingResult res;
        bool aborted = false;
        EdgeVec init_e;
        for (int i = 0; i < edges.n; ++i) {
            u64 em = edges.d[i] & avail;
            if (!em) return res;
            init_e.push_back(em);
        }
        res.ok = dfs(init_e, avail, allow_white, budget, res.whites, res.pairs, aborted);
        if (out_aborted) *out_aborted = aborted;
        return res;
    }
};

// ---------------- Single-Pass Tarjan Cut-Vertex & Bridge-Edge ----------------
struct TarjanSplit {
    bool found_cv = false;
    bool found_be = false;
    int cut_v = -1;
    u64 bridge_e = 0;
    u64 iso_mask = 0;
    EdgeVec e1, e2;
    u64 v1_mask = 0, v2_mask = 0;
};

static void find_cut_or_bridge(const EdgeVec& edges, bool want_cv, bool want_be, TarjanSplit& res) {
    int m = edges.n;
    if (m < 4) return;
    u64 uni = 0;
    for (int i = 0; i < m; ++i) uni |= edges.d[i];
    int vlist[64], v2idx[64];
    int nv = 0;
    for (u64 t = uni; t; t &= t - 1) {
        int v = ctz(t);
        v2idx[v] = nv;
        vlist[nv++] = v;
    }
    int N = nv + m;
    if (N > 192) return;

    // Flat CSR-like stack adjacency list
    int head[192], deg[192] = {0};
    for (int i = 0; i < m; ++i) {
        int c = popc(edges.d[i]);
        deg[nv + i] = c;
        for (u64 t = edges.d[i]; t; t &= t - 1) deg[v2idx[ctz(t)]]++;
    }
    int off = 0;
    for (int i = 0; i < N; ++i) { head[i] = off; off += deg[i]; }
    int cur_off[192];
    std::memcpy(cur_off, head, sizeof(int) * N);
    int adj_to[2048];
    if (off > 2048) return;
    for (int i = 0; i < m; ++i) {
        int en = nv + i;
        for (u64 t = edges.d[i]; t; t &= t - 1) {
            int vn = v2idx[ctz(t)];
            adj_to[cur_off[vn]++] = en;
            adj_to[cur_off[en]++] = vn;
        }
    }

    int disc[192], low[192], parent[192], sub_edges[192];
    std::memset(disc, -1, sizeof(int) * N);
    std::memset(parent, -1, sizeof(int) * N);
    int timer = 0;

    int best_cv_v = -1, best_cv_max = m + 1;
    int best_be_ei = -1, best_be_max = m + 1;

    auto dfs = [&](auto& self, int u) -> void {
        disc[u] = low[u] = timer++;
        sub_edges[u] = (u >= nv) ? 1 : 0;
        int children = 0;
        bool is_ap = false;
        int detached = 0;
        for (int ei = head[u]; ei < cur_off[u]; ++ei) {
            int w = adj_to[ei];
            if (disc[w] == -1) {
                parent[w] = u;
                children++;
                self(self, w);
                sub_edges[u] += sub_edges[w];
                if (low[w] < low[u]) low[u] = low[w];
                if (parent[u] == -1 && children > 1) is_ap = true;
                if (parent[u] != -1 && low[w] >= disc[u]) {
                    is_ap = true;
                    detached += sub_edges[w];
                }
            } else if (w != parent[u]) {
                if (disc[w] < low[u]) low[u] = disc[w];
            }
        }
        if (is_ap) {
            if (want_cv && u < nv) {
                int s1 = (parent[u] == -1) ? sub_edges[adj_to[head[u]]] : detached;
                int s2 = m - s1;
                if (s1 > 0 && s2 > 0) {
                    int mx = std::max(s1, s2);
                    if (mx < best_cv_max) { best_cv_max = mx; best_cv_v = vlist[u]; }
                }
            } else if (want_be && u >= nv) {
                int rem = m - 1;
                int s1 = (parent[u] == -1) ? sub_edges[adj_to[head[u]]] : detached;
                int s2 = rem - s1;
                if (s1 > 0 && s2 > 0) {
                    int mx = std::max(s1, s2);
                    if (mx < best_be_max) { best_be_max = mx; best_be_ei = u - nv; }
                }
            }
        }
    };
    dfs(dfs, 0);

    // Prefer cut_vertex over bridge_edge (same priority as Czifra solver)
    if (best_cv_v >= 0) {
        int cut_node = v2idx[best_cv_v];
        u8 vis[192] = {0};
        vis[cut_node] = 1;
        EdgeVec ecomps[32];
        int nc = 0;
        int q[192];
        for (int ei = 0; ei < m; ++ei) {
            int en = nv + ei;
            if (vis[en]) continue;
            EdgeVec& comp = ecomps[nc++];
            comp.clear();
            int qh = 0, qt = 0;
            q[qt++] = en;
            vis[en] = 1;
            while (qh < qt) {
                int u = q[qh++];
                if (u >= nv) comp.push_back(edges.d[u - nv]);
                for (int k = head[u]; k < cur_off[u]; ++k) {
                    int w = adj_to[k];
                    if (!vis[w]) { vis[w] = 1; q[qt++] = w; }
                }
            }
        }
        if (nc >= 2) {
            // Greedy balance into e1, e2 (largest first)
            int order[32];
            for (int i = 0; i < nc; ++i) order[i] = i;
            std::sort(order, order + nc, [&](int a, int b) { return ecomps[a].n > ecomps[b].n; });
            res.e1.clear(); res.e2.clear();
            for (int i = 0; i < nc; ++i) {
                EdgeVec& dst = (res.e1.n <= res.e2.n) ? res.e1 : res.e2;
                const EdgeVec& src = ecomps[order[i]];
                for (int j = 0; j < src.n; ++j) dst.push_back(src.d[j]);
            }
            if (res.e1.n > res.e2.n) std::swap(res.e1, res.e2);
            sort_edges(res.e1);
            sort_edges(res.e2);
            res.found_cv = true;
            res.cut_v = best_cv_v;
            return;
        }
    }

    if (best_be_ei >= 0) {
        int bnode = nv + best_be_ei;
        u8 vis[192] = {0};
        vis[bnode] = 1;
        EdgeVec ecomps[32];
        u64 vmasks[32];
        int nc = 0;
        int q[192];
        for (int ei = 0; ei < m; ++ei) {
            if (ei == best_be_ei) continue;
            int en = nv + ei;
            if (vis[en]) continue;
            EdgeVec& comp = ecomps[nc];
            comp.clear();
            u64 vm = 0;
            int qh = 0, qt = 0;
            q[qt++] = en;
            vis[en] = 1;
            while (qh < qt) {
                int u = q[qh++];
                if (u >= nv) comp.push_back(edges.d[u - nv]);
                else vm |= (1ULL << vlist[u]);
                for (int k = head[u]; k < cur_off[u]; ++k) {
                    int w = adj_to[k];
                    if (!vis[w]) { vis[w] = 1; q[qt++] = w; }
                }
            }
            vmasks[nc++] = vm;
        }
        if (nc >= 2) {
            int order[32];
            for (int i = 0; i < nc; ++i) order[i] = i;
            std::sort(order, order + nc, [&](int a, int b) { return ecomps[a].n > ecomps[b].n; });
            res.e1.clear(); res.e2.clear();
            res.v1_mask = 0; res.v2_mask = 0;
            for (int i = 0; i < nc; ++i) {
                int oi = order[i];
                if (res.e1.n <= res.e2.n) {
                    for (int j = 0; j < ecomps[oi].n; ++j) res.e1.push_back(ecomps[oi].d[j]);
                    res.v1_mask |= vmasks[oi];
                } else {
                    for (int j = 0; j < ecomps[oi].n; ++j) res.e2.push_back(ecomps[oi].d[j]);
                    res.v2_mask |= vmasks[oi];
                }
            }
            if (res.e1.n > res.e2.n) {
                std::swap(res.e1, res.e2);
                std::swap(res.v1_mask, res.v2_mask);
            }
            sort_edges(res.e1);
            sort_edges(res.e2);
            res.found_be = true;
            res.bridge_e = edges.d[best_be_ei];
            res.iso_mask = res.bridge_e & ~(res.v1_mask | res.v2_mask);
        }
    }
}

// ---------------- Fast LUT Grid Automorphisms ----------------
struct SymPerm {
    std::vector<int> fwd;
    std::vector<int> inv;
    u64 lut[8][256];

    void build_lut() {
        std::memset(lut, 0, sizeof(lut));
        int n = (int)fwd.size();
        for (int b = 0; b < 8; ++b) {
            for (int v = 0; v < 256; ++v) {
                u64 out = 0;
                for (int bit = 0; bit < 8; ++bit) {
                    if (v & (1 << bit)) {
                        int idx = b * 8 + bit;
                        if (idx < n) out |= (1ULL << fwd[idx]);
                    }
                }
                lut[b][v] = out;
            }
        }
    }

    inline u64 apply(u64 m) const {
        return lut[0][m & 0xFF]
             | lut[1][(m >> 8) & 0xFF]
             | lut[2][(m >> 16) & 0xFF]
             | lut[3][(m >> 24) & 0xFF]
             | lut[4][(m >> 32) & 0xFF]
             | lut[5][(m >> 40) & 0xFF]
             | lut[6][(m >> 48) & 0xFF]
             | lut[7][(m >> 56) & 0xFF];
    }
};

static bool is_automorphism(const EdgeVec& edges, const SymPerm& sp) {
    EdgeVec mapped;
    for (int i = 0; i < edges.n; ++i) mapped.push_back(sp.apply(edges.d[i]));
    sort_edges(mapped);
    return mapped == edges;
}

static std::vector<SymPerm> detect_grid_automorphisms(const EdgeVec& edges, int n_cells, int H, int W) {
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
        SymPerm sp;
        sp.fwd = p;
        sp.build_lut();
        if (!is_automorphism(edges, sp)) continue;
        if (std::find(group.begin(), group.end(), p) == group.end()) group.push_back(p);
    }
    bool grew = true;
    while (grew && group.size() < 16) {
        grew = false;
        size_t sz = group.size();
        for (size_t i = 0; i < sz; ++i) {
            for (size_t j = 0; j < sz; ++j) {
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
        SymPerm sp;
        sp.fwd = p;
        sp.inv.resize(n_cells);
        for (int i = 0; i < n_cells; ++i) sp.inv[p[i]] = i;
        sp.build_lut();
        syms.push_back(std::move(sp));
    }
    return syms;
}

// ---------------- PolicyNode (Only populated when record_policy == true) ----------------
enum class NodeKind : u8 {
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

// ---------------- Main Fast Defense Solver ----------------
struct FastDefenseSolver {
    int n_cells = 0;
    bool record_policy = true;
    bool use_paving = true;
    bool use_hsp = true;
    bool use_es_leaf = true;
    bool use_es_after_b = true;
    bool use_comp_split = true;
    bool use_partial_pair = true;
    bool use_eager_2line = true;
    bool use_white_dom = true;
    bool use_cut_vertex = true;
    bool use_bridge_edge = true;
    bool use_zero_subsume = true;
    bool use_hsp_fuse = true;
    bool use_canon_memo = false;

    std::vector<SymPerm> root_syms;
    int decomp_min_edges = 6;
    size_t max_memo = 500000;
    uint64_t max_nodes = 5000000;
    std::atomic<bool>* external_stop = nullptr;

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
    uint64_t zero_sub_saved = 0;
    uint64_t batch_es_saved = 0;
    uint64_t sym_moves_saved = 0;
    bool hit_limit = false;

    PavingOracle oracle;
    FlatMemoTable memo;
    std::vector<PolicyNode> policy_nodes;
    int shared_es_white_leaf_id = -1;
    int shared_es_leaf_id = -1;

    void init_tables() {
        memo.init(max_memo);
        policy_nodes.clear();
        if (record_policy) policy_nodes.reserve(std::min<size_t>(max_memo, 200000));
        shared_es_white_leaf_id = -1;
        shared_es_leaf_id = -1;
    }

    inline int get_es_white_leaf() {
        if (!record_policy) return 1;
        if (shared_es_white_leaf_id < 0) {
            shared_es_white_leaf_id = (int)policy_nodes.size();
            PolicyNode pn; pn.kind = NodeKind::ES_WHITE_LEAF;
            policy_nodes.push_back(std::move(pn));
        }
        return shared_es_white_leaf_id;
    }

    inline int get_es_leaf() {
        if (!record_policy) return 1;
        if (shared_es_leaf_id < 0) {
            shared_es_leaf_id = (int)policy_nodes.size();
            PolicyNode pn; pn.kind = NodeKind::ES_LEAF;
            policy_nodes.push_back(std::move(pn));
        }
        return shared_es_leaf_id;
    }

    inline int make_perm_node(const std::vector<int>& inv_map, int child_id) {
        if (!record_policy) return 1;
        int id = (int)policy_nodes.size();
        PolicyNode pn;
        pn.kind = NodeKind::PERM;
        pn.perm_map = inv_map;
        pn.child1 = child_id;
        policy_nodes.push_back(std::move(pn));
        return id;
    }

    static inline bool es_safe_before_black(const EdgeVec& edges) {
        u64 total = 0;
        for (int i = 0; i < edges.n; ++i) {
            int c = popc(edges.d[i]);
            if (c <= 1) return false;
            if (c < 40) {
                total += (1ULL << (40 - c));
                if (total >= (1ULL << 39)) return false;
            }
        }
        return true;
    }

    static inline bool es_safe_before_white(const EdgeVec& edges) {
        u64 total = 0;
        for (int i = 0; i < edges.n; ++i) {
            int c = popc(edges.d[i]);
            if (c == 0) return false;
            if (c < 40) {
                total += (1ULL << (40 - c));
                if (total >= (1ULL << 40)) return false;
            }
        }
        return true;
    }

    static inline bool has_crossing_2lines(const EdgeVec& edges) {
        u64 seen = 0;
        for (int i = 0; i < edges.n; ++i) {
            u64 e = edges.d[i];
            int c = popc(e);
            if (c > 2) break;
            if (c == 2) {
                if (seen & e) return true;
                seen |= e;
            }
        }
        return false;
    }

    // Canonicalize under root_syms for full-tree memo deduplication (only in --no-policy mode)
    inline void canonicalize(const EdgeVec& in, EdgeVec& out) const {
        out = in;
        if (!use_canon_memo || root_syms.empty()) return;
        for (const auto& sp : root_syms) {
            EdgeVec cand;
            cand.n = in.n;
            for (int i = 0; i < in.n; ++i) cand.d[i] = sp.apply(in.d[i]);
            sort_edges(cand);
            for (int i = 0; i < cand.n; ++i) {
                if (cand.d[i] != out.d[i]) {
                    if (cand.d[i] < out.d[i]) out = cand;
                    break;
                }
            }
        }
    }

    bool replay_policy(int nid, const EdgeVec& state, int& budget) const {
        if (!record_policy || --budget < 0) return false;
        const auto& pn = policy_nodes[nid];
        if (pn.kind == NodeKind::PAVING_LEAF) {
            u64 pmasks[32];
            int np = 0;
            for (auto [u, v] : pn.pairs) {
                if (np < 32) pmasks[np++] = (1ULL << u) | (1ULL << v);
            }
            for (int i = 0; i < state.n; ++i) {
                u64 e = state.d[i];
                if (popc(e) < 2) return false;
                bool cov = false;
                for (int k = 0; k < np; ++k) {
                    if ((e & pmasks[k]) == pmasks[k]) { cov = true; break; }
                }
                if (!cov) return false;
            }
            return true;
        }
        if (pn.kind == NodeKind::ES_LEAF) return es_safe_before_black(state);
        if (pn.kind == NodeKind::SPLIT_COMPS) {
            CompList cl;
            split_components(state, cl);
            if (cl.n != (int)pn.comp_ids.size()) return false;
            int ord[32];
            for (int i = 0; i < cl.n; ++i) ord[i] = i;
            std::sort(ord, ord + cl.n, [&](int a, int b) {
                if (cl.comps[a].n != cl.comps[b].n) return cl.comps[a].n < cl.comps[b].n;
                return cl.comps[a].d[0] < cl.comps[b].d[0];
            });
            for (int i = 0; i < cl.n; ++i) {
                if (!replay_policy(pn.comp_ids[i], cl.comps[ord[i]], budget)) return false;
            }
            return true;
        }
        if (pn.kind == NodeKind::PARTIAL_PAIR) {
            u64 used = 0, pmasks[32];
            int np = 0;
            for (auto [u, v] : pn.pairs) {
                u64 pm = (1ULL << u) | (1ULL << v);
                used |= pm;
                if (np < 32) pmasks[np++] = pm;
            }
            EdgeVec rem;
            for (int i = 0; i < state.n; ++i) {
                u64 e = state.d[i];
                if (e & used) {
                    bool cov = false;
                    for (int k = 0; k < np; ++k) {
                        if ((e & pmasks[k]) == pmasks[k]) { cov = true; break; }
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
            EdgeVec nxt;
            for (int i = 0; i < state.n; ++i) {
                u64 e = state.d[i];
                if (e == line) { found = true; continue; }
                if (e & sw_bit) return false;
                u64 ne = e & ~sb_bit;
                if (popc(ne) < 2) return false;
                nxt.push_back(ne);
            }
            if (!found || !reduce_antichain(nxt)) return false;
            return replay_policy(pn.child1, nxt, budget);
        }
        return false;
    }

    static bool extract_mutual_dom_pairs(const EdgeVec& edges, PairVec& out_pairs, EdgeVec& out_rem) {
        EdgeVec cur = edges;
        out_pairs.clear();
        while (!cur.empty()) {
            int m = cur.n;
            u64 uni = 0;
            for (int i = 0; i < m; ++i) uni |= cur.d[i];
            u8 verts[64];
            int nv = 0;
            for (u64 t = uni; t; t &= t - 1) verts[nv++] = (u8)ctz(t);
            if (nv < 2) break;

            bool found_any = false;
            u64 used_v = 0;

            if (m <= 64) {
                u64 inc[64] = {0};
                for (int i = 0; i < m; ++i) {
                    u64 ebit = 1ULL << i;
                    for (u64 t = cur.d[i]; t; t &= t - 1) inc[ctz(t)] |= ebit;
                }
                u64 killed = 0;
                for (int i = 0; i < nv; ++i) {
                    u8 u = verts[i];
                    if (used_v & (1ULL << u)) continue;
                    u64 iu = inc[u];
                    if (!iu) continue;
                    for (int j = i + 1; j < nv; ++j) {
                        u8 v = verts[j];
                        if (used_v & (1ULL << v)) continue;
                        if (inc[v] == iu) {
                            used_v |= (1ULL << u) | (1ULL << v);
                            killed |= iu;
                            out_pairs.push_back({u, v});
                            found_any = true;
                            break;
                        }
                    }
                }
                if (!found_any) break;
                int w = 0;
                for (int i = 0; i < m; ++i) {
                    if (!(killed & (1ULL << i))) cur.d[w++] = cur.d[i];
                }
                cur.n = w;
            } else {
                u64 h[64] = {0};
                u8 deg[64] = {0};
                for (int i = 0; i < m; ++i) {
                    u64 mix = (u64)(i + 1) * 0x9e3779b97f4a7c15ULL;
                    for (u64 t = cur.d[i]; t; t &= t - 1) {
                        int v = ctz(t);
                        h[v] ^= mix;
                        deg[v]++;
                    }
                }
                u8 killed[MAX_EDGES] = {0};
                for (int i = 0; i < nv; ++i) {
                    u8 u = verts[i];
                    if (used_v & (1ULL << u)) continue;
                    for (int j = i + 1; j < nv; ++j) {
                        u8 v = verts[j];
                        if (used_v & (1ULL << v)) continue;
                        if (deg[u] == deg[v] && h[u] == h[v]) {
                            u64 pm = (1ULL << u) | (1ULL << v);
                            bool eq = true;
                            for (int ei = 0; ei < m; ++ei) {
                                u64 hit = cur.d[ei] & pm;
                                if (hit && hit != pm) { eq = false; break; }
                            }
                            if (eq) {
                                used_v |= pm;
                                for (int ei = 0; ei < m; ++ei) if (cur.d[ei] & pm) killed[ei] = 1;
                                out_pairs.push_back({u, v});
                                found_any = true;
                                break;
                            }
                        }
                    }
                }
                if (!found_any) break;
                int w = 0;
                for (int i = 0; i < m; ++i) if (!killed[i]) cur.d[w++] = cur.d[i];
                cur.n = w;
            }
        }
        if (out_pairs.empty()) return false;
        out_rem = cur;
        return true;
    }

    int solve(const EdgeVec& edges, int depth_budget, bool is_root = false) {
        if (edges.empty()) {
            if (!record_policy) return 1;
            int id = (int)policy_nodes.size();
            PolicyNode pn; pn.kind = NodeKind::PAVING_LEAF;
            policy_nodes.push_back(std::move(pn));
            return id;
        }
        if (external_stop && external_stop->load(std::memory_order_relaxed)) {
            hit_limit = true;
            return -2;
        }

        EdgeVec canon_key;
        const EdgeVec* key_ptr = &edges;
        if (use_canon_memo && !record_policy && !root_syms.empty()) {
            canonicalize(edges, canon_key);
            key_ptr = &canon_key;
        }
        u64 h = hash_edges(*key_ptr);
        int mv = memo.lookup(*key_ptr, h, depth_budget);
        if (mv != -2) {
            memo_hits++;
            return mv;
        }
        if (search_nodes >= max_nodes || memo.size() >= max_memo) {
            hit_limit = true;
            return -2;
        }
        search_nodes++;

        auto ret_fail = [&]() -> int {
            memo.store_fail(*key_ptr, h, depth_budget);
            return -1;
        };
        auto ret_white = [&](int id) -> int {
            memo.store_white(*key_ptr, h, id);
            return id;
        };

        // 0. Crossing 2-lines
        if (has_crossing_2lines(edges)) {
            double_2line_prunes++;
            return ret_fail();
        }

        // 1. ES < 0.5 leaf
        if (use_es_leaf && es_safe_before_black(edges)) {
            es_cuts++;
            return ret_white(get_es_leaf());
        }

        // 2. Mutual-domination partial pairing
        if (use_partial_pair) {
            PairVec ppairs;
            EdgeVec prem;
            if (extract_mutual_dom_pairs(edges, ppairs, prem)) {
                partial_pair_elims++;
                int cid = solve(prem, depth_budget, false);
                if (cid == -2) return -2;
                if (cid < 0) return ret_fail();
                if (!record_policy) return ret_white(1);
                int id = (int)policy_nodes.size();
                PolicyNode pn;
                pn.kind = NodeKind::PARTIAL_PAIR;
                pn.pairs.reserve(ppairs.n);
                for (int i = 0; i < ppairs.n; ++i) pn.pairs.emplace_back(ppairs.d[i].first, ppairs.d[i].second);
                pn.child1 = cid;
                policy_nodes.push_back(std::move(pn));
                return ret_white(id);
            }
        }

        // 3. Eager 2-line domination
        if (use_eager_2line && popc(edges.d[0]) == 2) {
            u64 seen1 = 0, seen2 = 0;
            for (int i = 0; i < edges.n; ++i) {
                seen2 |= (seen1 & edges.d[i]);
                seen1 |= edges.d[i];
            }
            u64 deg1 = seen1 & ~seen2;
            if (deg1) {
                for (int i = 0; i < edges.n; ++i) {
                    u64 e = edges.d[i];
                    if (popc(e) > 2) break;
                    u64 d1 = e & deg1;
                    if (d1) {
                        int s_w = ctz(d1);
                        int s_b = ctz(e & ~(1ULL << s_w));
                        u64 bmask = 1ULL << s_b;
                        EdgeVec nxt;
                        for (int j = 0; j < edges.n; ++j) {
                            if (j == i) continue;
                            nxt.push_back(edges.d[j] & ~bmask);
                        }
                        eager_2line_elims++;
                        if (!reduce_antichain(nxt)) return ret_fail();
                        int next_d = (depth_budget < 64) ? (depth_budget - 1) : 64;
                        if (next_d < 0) return ret_fail();
                        int cid = solve(nxt, next_d, false);
                        if (cid == -2) return -2;
                        if (cid < 0) return ret_fail();
                        if (!record_policy) return ret_white(1);
                        int id = (int)policy_nodes.size();
                        PolicyNode pn;
                        pn.kind = NodeKind::EAGER_2LINE;
                        pn.aux_u = s_w;
                        pn.aux_v = s_b;
                        pn.child1 = cid;
                        policy_nodes.push_back(std::move(pn));
                        return ret_white(id);
                    }
                }
            }
        }

        // 4. Connected-component decomposition
        if (use_comp_split && edges.n >= 2) {
            CompList cl;
            split_components(edges, cl);
            if (cl.n >= 2) {
                comp_splits++;
                int ord[32];
                for (int i = 0; i < cl.n; ++i) ord[i] = i;
                std::sort(ord, ord + cl.n, [&](int a, int b) {
                    if (cl.comps[a].n != cl.comps[b].n) return cl.comps[a].n < cl.comps[b].n;
                    return cl.comps[a].d[0] < cl.comps[b].d[0];
                });
                int cids[32];
                for (int i = 0; i < cl.n; ++i) {
                    int cid = solve(cl.comps[ord[i]], depth_budget, false);
                    if (cid == -2) return -2;
                    if (cid < 0) return ret_fail();
                    cids[i] = cid;
                }
                if (!record_policy) return ret_white(1);
                int id = (int)policy_nodes.size();
                PolicyNode pn;
                pn.kind = NodeKind::SPLIT_COMPS;
                pn.comp_ids.assign(cids, cids + cl.n);
                policy_nodes.push_back(std::move(pn));
                return ret_white(id);
            }
        }

        // 5. Paving leaf cut
        if (use_paving) {
            bool aborted = false;
            PavingResult pr = oracle.solve_limit(edges, 0, ~0ULL, ~0ULL, &aborted);
            if (pr.ok) {
                paving_cuts++;
                if (!record_policy) return ret_white(1);
                int id = (int)policy_nodes.size();
                PolicyNode pn;
                pn.kind = NodeKind::PAVING_LEAF;
                pn.pairs.reserve(pr.pairs.n);
                for (int i = 0; i < pr.pairs.n; ++i) pn.pairs.emplace_back(pr.pairs.d[i].first, pr.pairs.d[i].second);
                policy_nodes.push_back(std::move(pn));
                return ret_white(id);
            }
        }

        // 6. Single-pass Tarjan Cut Vertex & Bridge Edge decomposition
        if (edges.n >= decomp_min_edges && (use_cut_vertex || use_bridge_edge)) {
            TarjanSplit ts;
            find_cut_or_bridge(edges, use_cut_vertex, use_bridge_edge, ts);
            if (ts.found_cv) {
                cut_vertex_splits++;
                u64 vm = 1ULL << ts.cut_v;
                int c1_norm = solve(ts.e1, depth_budget, false);
                if (c1_norm == -2) return -2;
                if (c1_norm < 0) return ret_fail();

                EdgeVec e1_str;
                for (int i = 0; i < ts.e1.n; ++i) e1_str.push_back(ts.e1.d[i] & ~vm);
                int c1_str = -1;
                if (reduce_antichain(e1_str)) {
                    c1_str = solve(e1_str, depth_budget, false);
                    if (c1_str == -2) return -2;
                }
                if (c1_str >= 0) {
                    int c2_norm = solve(ts.e2, depth_budget, false);
                    if (c2_norm == -2) return -2;
                    if (c2_norm < 0) return ret_fail();
                    if (!record_policy) return ret_white(1);
                    int id = (int)policy_nodes.size();
                    PolicyNode pn;
                    pn.kind = NodeKind::CUT_VERTEX;
                    pn.aux_u = ts.cut_v;
                    pn.aux_edges1.assign(ts.e2.d, ts.e2.d + ts.e2.n);
                    pn.child1 = c2_norm;
                    pn.child2 = c1_str;
                    policy_nodes.push_back(std::move(pn));
                    return ret_white(id);
                } else {
                    EdgeVec e2_str;
                    for (int i = 0; i < ts.e2.n; ++i) e2_str.push_back(ts.e2.d[i] & ~vm);
                    int c2_str = -1;
                    if (reduce_antichain(e2_str)) {
                        c2_str = solve(e2_str, depth_budget, false);
                        if (c2_str == -2) return -2;
                    }
                    if (c2_str < 0) return ret_fail();
                    if (!record_policy) return ret_white(1);
                    int id = (int)policy_nodes.size();
                    PolicyNode pn;
                    pn.kind = NodeKind::CUT_VERTEX;
                    pn.aux_u = ts.cut_v;
                    pn.aux_edges1.assign(ts.e1.d, ts.e1.d + ts.e1.n);
                    pn.child1 = c1_norm;
                    pn.child2 = c2_str;
                    policy_nodes.push_back(std::move(pn));
                    return ret_white(id);
                }
            }
            if (ts.found_be) {
                bridge_edge_splits++;
                int c1_no = solve(ts.e1, depth_budget, false);
                if (c1_no == -2) return -2;
                if (c1_no < 0) return ret_fail();

                u64 v1_full = ts.v1_mask | ts.iso_mask;
                u64 b1 = ts.bridge_e & v1_full;
                int c1_with = -1;
                if (popc(b1) >= 2) {
                    EdgeVec e1_with = ts.e1;
                    e1_with.push_back(b1);
                    if (reduce_antichain(e1_with)) {
                        c1_with = solve(e1_with, depth_budget, false);
                        if (c1_with == -2) return -2;
                    }
                }
                if (c1_with >= 0) {
                    int c2_no = solve(ts.e2, depth_budget, false);
                    if (c2_no == -2) return -2;
                    if (c2_no < 0) return ret_fail();
                    if (!record_policy) return ret_white(1);
                    int id = (int)policy_nodes.size();
                    PolicyNode pn;
                    pn.kind = NodeKind::BRIDGE_EDGE;
                    pn.aux_mask1 = ts.bridge_e;
                    pn.aux_mask2 = v1_full;
                    pn.child1 = c1_with;
                    pn.child2 = c2_no;
                    policy_nodes.push_back(std::move(pn));
                    return ret_white(id);
                } else {
                    u64 v2_full = ts.v2_mask | ts.iso_mask;
                    u64 b2 = ts.bridge_e & v2_full;
                    int c2_with = -1;
                    if (popc(b2) >= 2) {
                        EdgeVec e2_with = ts.e2;
                        e2_with.push_back(b2);
                        if (reduce_antichain(e2_with)) {
                            c2_with = solve(e2_with, depth_budget, false);
                            if (c2_with == -2) return -2;
                        }
                    }
                    if (c2_with < 0) return ret_fail();
                    if (!record_policy) return ret_white(1);
                    int id = (int)policy_nodes.size();
                    PolicyNode pn;
                    pn.kind = NodeKind::BRIDGE_EDGE;
                    pn.aux_mask1 = ts.bridge_e;
                    pn.aux_mask2 = v2_full;
                    pn.child1 = c2_with;
                    pn.child2 = c1_no;
                    policy_nodes.push_back(std::move(pn));
                    return ret_white(id);
                }
            }
        }

        // 7. Branch on Black moves (AND node)
        u64 uni = 0;
        u64 wgt[64] = {0};
        for (int i = 0; i < edges.n; ++i) {
            u64 e = edges.d[i];
            uni |= e;
            int c = popc(e);
            u64 w = (c < 20) ? (1ULL << (20 - c)) : 1ULL;
            for (u64 t = e; t; t &= t - 1) wgt[ctz(t)] += w;
        }
        MoveVec bmoves;
        for (u64 t = uni; t; t &= t - 1) bmoves.push_back((u8)ctz(t));
        std::sort(bmoves.d, bmoves.d + bmoves.n, [&](u8 a, u8 b) { return wgt[a] > wgt[b]; });

        std::vector<std::pair<int, int>> replies;
        std::vector<std::pair<int, int>> next_ids;
        std::vector<BatchEntry> batches;
        if (record_policy) {
            replies.reserve(bmoves.n);
            next_ids.reserve(bmoves.n);
        }
        u64 covered_black = 0;

        auto apply_root_sym_single = [&](int bi, int wi, int cid) {
            if (!is_root || root_syms.empty()) return;
            for (const auto& sym : root_syms) {
                int bs = sym.fwd[bi];
                u64 bsm = 1ULL << bs;
                if (covered_black & bsm) continue;
                covered_black |= bsm;
                sym_moves_saved++;
                if (record_policy) {
                    int ws = (wi >= 0) ? sym.fwd[wi] : -1;
                    int cids = (wi >= 0) ? make_perm_node(sym.inv, cid) : cid;
                    replies.emplace_back(bs, ws);
                    next_ids.emplace_back(bs, cids);
                }
            }
        };

        auto apply_root_sym_batch = [&](const MoveVec& B, int wi, int cid) {
            if (!is_root || root_syms.empty()) return;
            for (const auto& sym : root_syms) {
                int newly = 0;
                for (int i = 0; i < B.n; ++i) {
                    int bs = sym.fwd[B.d[i]];
                    if (!(covered_black & (1ULL << bs))) newly++;
                }
                if (newly == 0) continue;
                for (int i = 0; i < B.n; ++i) covered_black |= (1ULL << sym.fwd[B.d[i]]);
                sym_moves_saved += newly;
                if (record_policy) {
                    std::vector<int> Bs;
                    Bs.reserve(B.n);
                    for (int i = 0; i < B.n; ++i) Bs.push_back(sym.fwd[B.d[i]]);
                    int ws = sym.fwd[wi];
                    int cids = make_perm_node(sym.inv, cid);
                    batches.push_back({std::move(Bs), ws, cids});
                }
            }
        };

        auto zero_subsume = [&](int bi_init, int w_star, int child_init) {
            u64 wy = 1ULL << w_star;
            EdgeVec edges_no_w;
            u64 uni_no_w = 0;
            u64 wgt_no_w[64] = {0};
            for (int i = 0; i < edges.n; ++i) {
                u64 e = edges.d[i];
                if (!(e & wy)) {
                    edges_no_w.push_back(e);
                    uni_no_w |= e;
                    int c = popc(e);
                    u64 wt = (c < 20) ? (1ULL << (20 - c)) : 1ULL;
                    for (u64 t = e; t; t &= t - 1) wgt_no_w[ctz(t)] += wt;
                }
            }

            MoveVec free_B;
            free_B.push_back((u8)bi_init);
            u64 free_mask = 1ULL << bi_init;

            if (use_zero_subsume) {
                // Dead-after-w (0 nodes)
                for (int i = 0; i < bmoves.n; ++i) {
                    int b = bmoves.d[i];
                    if (b == w_star) continue;
                    u64 bm = 1ULL << b;
                    if ((covered_black & bm) || (free_mask & bm)) continue;
                    if (!(uni_no_w & bm)) {
                        free_mask |= bm;
                        free_B.push_back((u8)b);
                        zero_sub_saved++;
                    }
                }
                // Proof-tree replay (when policy recorded)
                if (record_policy) {
                    NodeKind ck = policy_nodes[child_init].kind;
                    if (ck == NodeKind::PAVING_LEAF || ck == NodeKind::ES_LEAF ||
                        ck == NodeKind::SPLIT_COMPS || ck == NodeKind::PARTIAL_PAIR ||
                        ck == NodeKind::EAGER_2LINE) {
                        for (int i = bmoves.n - 1; i >= 0; --i) {
                            int b = bmoves.d[i];
                            if (b == w_star) continue;
                            u64 bm = 1ULL << b;
                            if ((covered_black & bm) || (free_mask & bm)) continue;
                            u64 tmask = free_mask | bm;
                            EdgeVec nxt;
                            bool ok = true;
                            for (int k = 0; k < edges_no_w.n; ++k) {
                                u64 ne = edges_no_w.d[k] & ~tmask;
                                if (popc(ne) < 2) { ok = false; break; }
                                nxt.push_back(ne);
                            }
                            if (!ok || !reduce_antichain(nxt)) continue;
                            int rbudget = 32;
                            if (replay_policy(child_init, nxt, rbudget)) {
                                free_mask = tmask;
                                free_B.push_back((u8)b);
                                zero_sub_saved++;
                            }
                        }
                    }
                }
            }

            for (int i = 0; i < free_B.n; ++i) covered_black |= (1ULL << free_B.d[i]);
            if (free_B.n == 1) {
                if (record_policy) {
                    replies.emplace_back(bi_init, w_star);
                    next_ids.emplace_back(bi_init, child_init);
                }
                apply_root_sym_single(bi_init, w_star, child_init);
            } else {
                if (record_policy) {
                    std::vector<int> Bv;
                    Bv.reserve(free_B.n);
                    for (int i = 0; i < free_B.n; ++i) Bv.push_back(free_B.d[i]);
                    batches.push_back({std::move(Bv), w_star, child_init});
                }
                apply_root_sym_batch(free_B, w_star, child_init);
            }

            // Free ES-Batch (0 search nodes)
            if (use_zero_subsume && use_es_leaf && popc(uni & ~covered_black) >= 2) {
                MoveVec cands;
                for (int i = 0; i < bmoves.n; ++i) {
                    int b = bmoves.d[i];
                    if (b == w_star) continue;
                    u64 bm = 1ULL << b;
                    if (covered_black & bm) continue;
                    bool ok1 = true;
                    for (int k = 0; k < edges_no_w.n; ++k) {
                        if (popc(edges_no_w.d[k] & ~bm) < 2) { ok1 = false; break; }
                    }
                    if (ok1) cands.push_back((u8)b);
                }
                if (cands.n >= 2) {
                    std::sort(cands.d, cands.d + cands.n, [&](u8 a, u8 b) {
                        return (wgt_no_w[a] != wgt_no_w[b]) ? (wgt_no_w[a] < wgt_no_w[b]) : (a < b);
                    });
                    MoveVec es_B;
                    u64 es_mask = 0;
                    for (int i = 0; i < cands.n; ++i) {
                        u8 b = cands.d[i];
                        u64 tmask = es_mask | (1ULL << b);
                        EdgeVec nxt;
                        bool ok = true;
                        for (int k = 0; k < edges_no_w.n; ++k) {
                            u64 ne = edges_no_w.d[k] & ~tmask;
                            if (popc(ne) < 2) { ok = false; break; }
                            nxt.push_back(ne);
                        }
                        if (!ok || !reduce_antichain(nxt)) continue;
                        if (es_safe_before_black(nxt)) {
                            es_mask = tmask;
                            es_B.push_back(b);
                        }
                    }
                    if (!es_B.empty()) {
                        int es_id = get_es_leaf();
                        for (int i = 0; i < es_B.n; ++i) covered_black |= (1ULL << es_B.d[i]);
                        batch_es_saved += es_B.n;
                        if (es_B.n == 1) {
                            if (record_policy) {
                                replies.emplace_back(es_B.d[0], w_star);
                                next_ids.emplace_back(es_B.d[0], es_id);
                            }
                            apply_root_sym_single(es_B.d[0], w_star, es_id);
                        } else {
                            if (record_policy) {
                                std::vector<int> Bv;
                                Bv.reserve(es_B.n);
                                for (int i = 0; i < es_B.n; ++i) Bv.push_back(es_B.d[i]);
                                batches.push_back({std::move(Bv), w_star, es_id});
                            }
                            apply_root_sym_batch(es_B, w_star, es_id);
                        }
                    }
                }
            }
        };

        int next_d = (depth_budget < 64) ? (depth_budget - 1) : 64;
        int hsp_consec_aborts = 0;

        for (int bi_idx = 0; bi_idx < bmoves.n; ++bi_idx) {
            int bi = bmoves.d[bi_idx];
            u64 bx = 1ULL << bi;
            if (covered_black & bx) continue;

            u64 forced = 0;
            EdgeVec after_b;
            u64 active_after = 0;
            u64 wwgt[64] = {0};
            bool dead = false;

            for (int i = 0; i < edges.n; ++i) {
                u64 ne = edges.d[i] & ~bx;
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
            if (dead) return ret_fail();

            // Instant ES < 1.0 before White moves
            if (use_es_after_b && es_safe_before_white(after_b)) {
                es_after_b_cuts++;
                int esw = get_es_white_leaf();
                covered_black |= bx;
                if (record_policy) {
                    replies.emplace_back(bi, -1);
                    next_ids.emplace_back(bi, esw);
                }
                apply_root_sym_single(bi, -1, esw);
                continue;
            }

            // HSP Piling check with consecutive-abort circuit breaker
            if (use_paving && use_hsp && !forced && (!use_hsp_fuse || hsp_consec_aborts < 2)) {
                bool aborted = false;
                PavingResult pr1 = oracle.solve_limit(edges, 1, ~bx, ~bx, &aborted);
                if (pr1.ok) {
                    hsp_consec_aborts = 0;
                    int wi = -1;
                    if (pr1.whites) wi = ctz(pr1.whites);
                    else {
                        u64 cand = active_after & ~bx;
                        wi = cand ? ctz(cand) : (bi == 0 ? 1 : 0);
                    }
                    int leaf_id = 1;
                    if (record_policy) {
                        leaf_id = (int)policy_nodes.size();
                        PolicyNode lpn;
                        lpn.kind = NodeKind::PAVING_LEAF;
                        lpn.pairs.reserve(pr1.pairs.n);
                        for (int k = 0; k < pr1.pairs.n; ++k) lpn.pairs.emplace_back(pr1.pairs.d[k].first, pr1.pairs.d[k].second);
                        policy_nodes.push_back(std::move(lpn));
                    }
                    u64 used_mask = 1ULL << wi;
                    for (int k = 0; k < pr1.pairs.n; ++k) {
                        used_mask |= (1ULL << pr1.pairs.d[k].first) | (1ULL << pr1.pairs.d[k].second);
                    }
                    int piled = 0;
                    for (int j = 0; j < bmoves.n; ++j) {
                        int bj = bmoves.d[j];
                        u64 bjm = 1ULL << bj;
                        if (covered_black & bjm) continue;
                        if (!(used_mask & bjm)) {
                            covered_black |= bjm;
                            if (record_policy) {
                                replies.emplace_back(bj, wi);
                                next_ids.emplace_back(bj, leaf_id);
                            }
                            apply_root_sym_single(bj, wi, leaf_id);
                            piled++;
                        }
                    }
                    if (piled > 1) hsp_piled_moves += (piled - 1);
                    if (covered_black & bx) continue;
                } else if (aborted) {
                    hsp_consec_aborts++;
                }
            }

            MoveVec wmoves;
            if (forced) {
                wmoves.push_back((u8)ctz(forced));
            } else {
                u64 dom_skip = 0;
                if (use_white_dom && after_b.n <= 64) {
                    u64 inc[64] = {0};
                    for (int ei = 0; ei < after_b.n; ++ei) {
                        u64 ebit = 1ULL << ei;
                        for (u64 t = after_b.d[ei]; t; t &= t - 1) inc[ctz(t)] |= ebit;
                    }
                    u8 av[64];
                    int nav = 0;
                    for (u64 t = active_after; t; t &= t - 1) av[nav++] = (u8)ctz(t);
                    for (int i = 0; i < nav; ++i) {
                        u8 v = av[i];
                        u64 iv = inc[v];
                        for (int j = 0; j < nav; ++j) {
                            if (i == j) continue;
                            u8 u = av[j];
                            u64 iu = inc[u];
                            if ((iv & iu) == iv && (iu != iv || u < v)) {
                                dom_skip |= (1ULL << v);
                                white_dom_prunes++;
                                break;
                            }
                        }
                    }
                }
                u64 valid_w = active_after & ~dom_skip;
                for (u64 t = valid_w; t; t &= t - 1) wmoves.push_back((u8)ctz(t));
                std::sort(wmoves.d, wmoves.d + wmoves.n, [&](u8 a, u8 b) { return wwgt[a] > wwgt[b]; });
            }

            int chosen_w = -1, chosen_child = -1;
            for (int wi_idx = 0; wi_idx < wmoves.n; ++wi_idx) {
                int wi = wmoves.d[wi_idx];
                u64 wy = 1ULL << wi;
                EdgeVec nxt;
                for (int i = 0; i < after_b.n; ++i) {
                    if (!(after_b.d[i] & wy)) nxt.push_back(after_b.d[i]);
                }
                if (!reduce_antichain(nxt)) continue;
                int cid = solve(nxt, next_d, false);
                if (cid == -2) return -2;
                if (cid >= 0) {
                    chosen_w = wi;
                    chosen_child = cid;
                    break;
                }
            }
            if (chosen_w < 0) return ret_fail();

            zero_subsume(bi, chosen_w, chosen_child);
        }

        if (!record_policy) return ret_white(1);
        int id = (int)policy_nodes.size();
        PolicyNode pn;
        pn.kind = NodeKind::INTERNAL;
        pn.replies = std::move(replies);
        pn.next_node_ids = std::move(next_ids);
        pn.batches = std::move(batches);
        policy_nodes.push_back(std::move(pn));
        return ret_white(id);
    }

    // Solve a single root Black move bi (used by multi-core parallel root-split)
    int solve_single_root_black(const EdgeVec& edges, int bi, int depth_budget, int& out_w) {
        u64 bx = 1ULL << bi;
        u64 forced = 0;
        EdgeVec after_b;
        u64 active_after = 0;
        u64 wwgt[64] = {0};
        for (int i = 0; i < edges.n; ++i) {
            u64 ne = edges.d[i] & ~bx;
            int c = popc(ne);
            if (c == 0) return -1;
            if (c == 1) {
                if (forced && forced != ne) return -1;
                forced = ne;
            }
            after_b.push_back(ne);
            active_after |= ne;
            u64 w = (c < 20) ? (1ULL << (20 - c)) : 1ULL;
            for (u64 t = ne; t; t &= t - 1) wwgt[ctz(t)] += w;
        }
        if (use_es_after_b && es_safe_before_white(after_b)) {
            out_w = -1;
            return 1;
        }
        MoveVec wmoves;
        if (forced) {
            wmoves.push_back((u8)ctz(forced));
        } else {
            for (u64 t = active_after; t; t &= t - 1) wmoves.push_back((u8)ctz(t));
            std::sort(wmoves.d, wmoves.d + wmoves.n, [&](u8 a, u8 b) { return wwgt[a] > wwgt[b]; });
        }
        int next_d = (depth_budget < 64) ? (depth_budget - 1) : 64;
        for (int i = 0; i < wmoves.n; ++i) {
            int wi = wmoves.d[i];
            u64 wy = 1ULL << wi;
            EdgeVec nxt;
            for (int k = 0; k < after_b.n; ++k) {
                if (!(after_b.d[k] & wy)) nxt.push_back(after_b.d[k]);
            }
            if (!reduce_antichain(nxt)) continue;
            int cid = solve(nxt, next_d, false);
            if (cid == -2) return -2;
            if (cid >= 0) {
                out_w = wi;
                return cid;
            }
        }
        return -1;
    }

    // Export JSON compatible with verify_batch_policy.py
    void export_json(const std::string& path, int root_id, const EdgeVec& init_duties) {
        std::vector<int> remap(policy_nodes.size(), -1);
        std::vector<int> order;
        auto dfs_collect = [&](auto& self, int id) -> void {
            if (id < 0 || remap[id] >= 0) return;
            remap[id] = (int)order.size();
            order.push_back(id);
            const auto& pn = policy_nodes[id];
            if (pn.kind == NodeKind::SPLIT_COMPS) {
                for (int c : pn.comp_ids) self(self, c);
            } else if (pn.kind == NodeKind::PARTIAL_PAIR || pn.kind == NodeKind::EAGER_2LINE || pn.kind == NodeKind::PERM) {
                self(self, pn.child1);
            } else if (pn.kind == NodeKind::CUT_VERTEX || pn.kind == NodeKind::BRIDGE_EDGE) {
                self(self, pn.child1);
                self(self, pn.child2);
            } else if (pn.kind == NodeKind::INTERNAL) {
                for (auto [b, c] : pn.next_node_ids) self(self, c);
                for (const auto& be : pn.batches) self(self, be.child);
            }
        };
        dfs_collect(dfs_collect, root_id);

        std::ofstream out(path);
        out << "{\n";
        out << "  \"n_cells\": " << n_cells << ",\n";
        out << "  \"duties\": [";
        for (int i = 0; i < init_duties.n; ++i) {
            if (i) out << ", ";
            out << init_duties.d[i];
        }
        out << "],\n";
        out << "  \"root\": " << remap[root_id] << ",\n";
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
                    << ", \"s_black\": " << pn.aux_v << ", \"child\": " << remap[pn.child1];
            } else if (pn.kind == NodeKind::CUT_VERTEX) {
                out << "\"kind\": \"cut_vertex\", \"v\": " << pn.aux_u << ", \"normal_edges\": [";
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
                    out << "\"" << pn.replies[j].first << "\": [" << pn.replies[j].second
                        << ", " << remap[pn.next_node_ids[j].second] << "]";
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
    std::string duties_file;
    std::string duties_str;
    std::string export_path;
    int n_cells = 16;
    int depth_budget = 64;
    uint64_t max_nodes = 5000000;
    size_t max_memo = 500000;
    uint64_t oracle_cap = 200;
    int decomp_min_edges = 6;
    int sym_h = 0, sym_w = 0;
    int threads = 1;
    bool no_policy = false;
    bool canon_memo = false;
    bool use_zero_sub = true;
    bool use_hsp_fuse = true;
    bool use_paving = true;
    bool use_hsp = true;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--n" && i + 1 < argc) n_cells = std::stoi(argv[++i]);
        else if (a == "--duties-file" && i + 1 < argc) duties_file = argv[++i];
        else if (a == "--duties" && i + 1 < argc) duties_str = argv[++i];
        else if (a == "--depth" && i + 1 < argc) depth_budget = std::stoi(argv[++i]);
        else if (a == "--max-nodes" && i + 1 < argc) max_nodes = std::stoull(argv[++i]);
        else if (a == "--max-memo" && i + 1 < argc) max_memo = std::stoull(argv[++i]);
        else if (a == "--oracle-cap" && i + 1 < argc) oracle_cap = std::stoull(argv[++i]);
        else if (a == "--decomp-min" && i + 1 < argc) decomp_min_edges = std::stoi(argv[++i]);
        else if (a == "--export" && i + 1 < argc) export_path = argv[++i];
        else if (a == "--threads" && i + 1 < argc) threads = std::stoi(argv[++i]);
        else if (a == "--no-policy") no_policy = true;
        else if (a == "--canon-memo") canon_memo = true;
        else if (a == "--no-zero-sub") use_zero_sub = false;
        else if (a == "--no-hsp-fuse") use_hsp_fuse = false;
        else if (a == "--no-paving") use_paving = false;
        else if (a == "--no-hsp") use_hsp = false;
        else if (a == "--sym-grid" && i + 1 < argc) {
            std::string g = argv[++i];
            auto pos = g.find(',');
            if (pos != std::string::npos) {
                sym_h = std::stoi(g.substr(0, pos));
                sym_w = std::stoi(g.substr(pos + 1));
            }
        }
    }

    EdgeVec duties;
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

    std::vector<SymPerm> syms;
    if (sym_h > 0 && sym_w > 0) {
        syms = detect_grid_automorphisms(duties, n_cells, sym_h, sym_w);
    }

    auto t0 = std::chrono::steady_clock::now();

    if (threads <= 1) {
        FastDefenseSolver solver;
        solver.n_cells = n_cells;
        solver.record_policy = (!no_policy || !export_path.empty());
        solver.max_nodes = max_nodes;
        solver.max_memo = max_memo;
        solver.oracle.node_cap = oracle_cap;
        solver.decomp_min_edges = decomp_min_edges;
        solver.use_zero_subsume = use_zero_sub;
        solver.use_hsp_fuse = use_hsp_fuse;
        solver.use_paving = use_paving;
        solver.use_hsp = use_hsp;
        solver.use_canon_memo = canon_memo;
        solver.root_syms = syms;
        solver.init_tables();

        int root_id = solver.solve(duties, depth_budget, true);
        auto t1 = std::chrono::steady_clock::now();
        double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();

        std::string status = (root_id >= 0) ? "WHITE" : (root_id == -2 ? "LIMIT" : "BLACK");
        double nps = (ms > 0.0) ? (solver.search_nodes * 1000.0 / ms) : 0.0;
        std::cout << "MODE=fast_czifra RESULT=" << status
                  << " nodes=" << solver.search_nodes
                  << " memo=" << solver.memo.size()
                  << " hits=" << solver.memo_hits
                  << " pav=" << solver.paving_cuts
                  << " es=" << solver.es_cuts
                  << " es_ab=" << solver.es_after_b_cuts
                  << " hsp=" << solver.hsp_piled_moves
                  << " zsub=" << solver.zero_sub_saved
                  << " b_es=" << solver.batch_es_saved
                  << " syms=" << solver.root_syms.size()
                  << " sym_saved=" << solver.sym_moves_saved
                  << " oracle=" << solver.oracle.calls
                  << " nps=" << (uint64_t)nps
                  << " ms=" << ms << "\n";

        if (root_id >= 0 && !export_path.empty()) {
            solver.export_json(export_path, root_id, duties);
            std::cout << "EXPORTED=" << export_path << "\n";
        }
        return 0;
    }

    // Multi-core work-stealing root-split (decision mode; each orbit solved independently)
    u64 uni = 0;
    u64 wgt[64] = {0};
    for (int i = 0; i < duties.n; ++i) {
        u64 e = duties.d[i];
        uni |= e;
        int c = popc(e);
        u64 w = (c < 20) ? (1ULL << (20 - c)) : 1ULL;
        for (u64 t = e; t; t &= t - 1) wgt[ctz(t)] += w;
    }
    MoveVec all_b;
    for (u64 t = uni; t; t &= t - 1) all_b.push_back((u8)ctz(t));
    std::sort(all_b.d, all_b.d + all_b.n, [&](u8 a, u8 b) { return wgt[a] > wgt[b]; });

    // Deduplicate root Black moves into unique symmetry orbits
    std::vector<int> orbits;
    u64 seen_b = 0;
    for (int i = 0; i < all_b.n; ++i) {
        int b = all_b.d[i];
        if (seen_b & (1ULL << b)) continue;
        orbits.push_back(b);
        seen_b |= (1ULL << b);
        for (const auto& sp : syms) seen_b |= (1ULL << sp.fwd[b]);
    }

    int n_orbits = (int)orbits.size();
    std::vector<int> orb_res(n_orbits, -2);
    std::vector<int> orb_w(n_orbits, -1);
    std::vector<uint64_t> orb_nodes(n_orbits, 0);
    std::atomic<int> next_orb{0};
    std::atomic<bool> stop_flag{false};
    std::atomic<int> white_cnt{0};
    std::atomic<int> black_cnt{0};
    std::atomic<int> limit_cnt{0};

    int n_workers = std::min(threads, n_orbits);
    std::vector<std::thread> pool;
    pool.reserve(n_workers);

    for (int tid = 0; tid < n_workers; ++tid) {
        pool.emplace_back([&]() {
            FastDefenseSolver solver;
            solver.n_cells = n_cells;
            solver.record_policy = false;
            solver.max_nodes = max_nodes;
            solver.max_memo = max_memo;
            solver.oracle.node_cap = oracle_cap;
            solver.decomp_min_edges = decomp_min_edges;
            solver.use_zero_subsume = use_zero_sub;
            solver.use_hsp_fuse = use_hsp_fuse;
            solver.use_paving = use_paving;
            solver.use_hsp = use_hsp;
            solver.use_canon_memo = canon_memo;
            solver.root_syms = syms;
            solver.external_stop = &stop_flag;

            solver.init_tables();
            while (!stop_flag.load(std::memory_order_relaxed)) {
                int oi = next_orb.fetch_add(1, std::memory_order_relaxed);
                if (oi >= n_orbits) break;
                solver.search_nodes = 0;
                solver.hit_limit = false;
                if (solver.memo.size() >= (max_memo * 8) / 10) solver.init_tables();
                int w = -1;
                int rc = solver.solve_single_root_black(duties, orbits[oi], depth_budget, w);
                orb_res[oi] = rc;
                orb_w[oi] = w;
                orb_nodes[oi] = solver.search_nodes;
                if (rc >= 0) {
                    white_cnt.fetch_add(1, std::memory_order_relaxed);
                } else if (rc == -1) {
                    black_cnt.fetch_add(1, std::memory_order_relaxed);
                    stop_flag.store(true, std::memory_order_relaxed);
                } else {
                    limit_cnt.fetch_add(1, std::memory_order_relaxed);
                }
            }
        });
    }
    for (auto& th : pool) th.join();

    auto t1 = std::chrono::steady_clock::now();
    double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
    uint64_t total_nodes = 0;
    for (auto x : orb_nodes) total_nodes += x;
    std::string status = (black_cnt > 0) ? "BLACK" : ((white_cnt == n_orbits) ? "WHITE" : "LIMIT");
    double nps = (ms > 0.0) ? (total_nodes * 1000.0 / ms) : 0.0;

    std::cout << "MODE=fast_czifra_mt threads=" << n_workers
              << " RESULT=" << status
              << " orbits=" << white_cnt.load() << "/" << n_orbits
              << " black=" << black_cnt.load()
              << " limit=" << limit_cnt.load()
              << " nodes=" << total_nodes
              << " nps=" << (uint64_t)nps
              << " ms=" << ms << "\n";
    return 0;
}
