#include <bits/stdc++.h>
using namespace std;

// Exact CSR Transfer-Matrix Automaton + Howard Max-Mean Cycle + Integer Potential Verifier
// for the UNIQUE 50/50 Mixed-Orientation T8 Tiling (4x4 blocks, 2 rings per block: typ=0 NE, typ=1 SE).
// Input via stdin:
//   H_blk  w_0 w_1 ... w_{2*H_blk - 1}   (where bit 2*j + t is ring (i, j, t))
//   Remaining lines: each line is a forbidden pattern "i,j,t i,j,t ..." (0-based, min_i=min_j=0)
// Optional CLI args: [P Q] to also run exact integer Bellman-Ford potential verification!

struct CEdge { int to; uint16_t weight; uint16_t mask; };

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    bool do_pot = (argc >= 3);
    long long P_pot = do_pot ? stoll(argv[1]) : 0;
    long long Q_pot = do_pot ? stoll(argv[2]) : 1;
    int MAX_STATES = 600000;

    int H_blk;
    if (!(cin >> H_blk)) return 1;
    int B_col = 2 * H_blk; // bits per column (e.g. H_blk=3 -> 6 bits, H_blk=4 -> 8 bits)
    vector<int> row_w(B_col);
    int sum_w = 0;
    for (int k = 0; k < B_col; ++k) { cin >> row_w[k]; sum_w += row_w[k]; }
    string line; getline(cin, line);

    vector<vector<tuple<int,int,int>>> shapes;
    while (getline(cin, line)) {
        stringstream ss(line); string tok; vector<tuple<int,int,int>> sh;
        while (ss >> tok) {
            int i, j, t;
            if (sscanf(tok.c_str(), "%d,%d,%d", &i, &j, &t) == 3) sh.push_back({i, j, t});
        }
        if (!sh.empty()) shapes.push_back(sh);
    }

    using u128 = unsigned __int128;
    set<u128> fresh_set;
    for (auto& g : shapes) {
        int max_j = 0, max_i = 0;
        for (auto [i, j, t] : g) { max_j = max(max_j, j); max_i = max(max_i, i); }
        if (max_j >= H_blk || (max_i + 1) * B_col > 128) continue;
        for (int r = 0; r <= H_blk - 1 - max_j; ++r) {
            u128 w = 0;
            for (auto [i, j, t] : g) w |= (u128(1) << (B_col * i + 2 * (j + r) + t));
            fresh_set.insert(w);
        }
    }
    set<u128> pending_set;
    for (u128 w : fresh_set) { while (w) { pending_set.insert(w); w >>= B_col; } }
    auto pc128 = [](u128 x){ return __builtin_popcountll((uint64_t)x) + __builtin_popcountll((uint64_t)(x >> 64)); };
    vector<u128> order(pending_set.begin(), pending_set.end());
    sort(order.begin(), order.end(), [&](u128 a, u128 b){
        int pa = pc128(a), pb = pc128(b); return pa != pb ? pa < pb : a < b;
    });

    int Np = order.size(), NW = (Np + 63) / 64;
    cerr << "MixedT8 H_blk=" << H_blk << " (" << B_col << " ring-rows) shapes=" << shapes.size()
         << " fresh=" << fresh_set.size() << " pending=" << Np << " NW=" << NW << "\n";

    auto set_bit = [&](uint64_t* bs, int idx){ bs[idx >> 6] |= (1ULL << (idx & 63)); };
    map<u128, int> w2i; for (int i = 0; i < Np; ++i) w2i[order[i]] = i;
    int full_col = (1 << B_col) - 1;

    vector<uint64_t> allow((1 << B_col) * NW, 0);
    for (int m = 0; m < (1 << B_col); ++m) {
        int zb = full_col ^ m;
        for (int i = 0; i < Np; ++i)
            if (((uint64_t)order[i] & zb) == 0) set_bit(&allow[m * NW], i);
    }
    vector<uint64_t> closing(NW, 0);
    for (int i = 0; i < Np; ++i) if (order[i] <= (u128)full_col) set_bit(closing.data(), i);
    vector<int> shift_idx(Np, -1);
    for (int i = 0; i < Np; ++i) { u128 s = order[i] >> B_col; if (s) shift_idx[i] = w2i[s]; }
    vector<uint64_t> supersets(Np * NW, 0);
    for (int i = 0; i < Np; ++i)
        for (int j = 0; j < Np; ++j)
            if ((order[j] & order[i]) == order[i]) set_bit(&supersets[i * NW], j);
    vector<uint64_t> base(NW, 0);
    for (u128 w : fresh_set) set_bit(base.data(), w2i[w]);

    vector<uint16_t> col_w(1 << B_col, 0);
    for (int m = 0; m < (1 << B_col); ++m)
        for (int k = 0; k < B_col; ++k) if (m >> k & 1) col_w[m] += row_w[k];

    vector<uint64_t> state_pool;
    auto hash_bs = [&](const uint64_t* p) -> uint64_t {
        uint64_t h = 14695981039346656037ULL;
        for (int w = 0; w < NW; ++w) { h ^= p[w]; h *= 1099511628211ULL; }
        return h;
    };
    size_t ht_cap = 1 << 16;
    vector<int> ht_id(ht_cap, -1); vector<uint64_t> ht_hash(ht_cap, 0);
    int NS = 0;
    auto get_or_insert = [&](const uint64_t* bs) -> int {
        uint64_t h = hash_bs(bs);
        if ((size_t)NS * 10 >= ht_cap * 7) {
            size_t nc = ht_cap * 2; vector<int> nid(nc, -1); vector<uint64_t> nh(nc, 0);
            size_t mask = nc - 1;
            for (size_t i = 0; i < ht_cap; ++i) if (ht_id[i] != -1) {
                size_t pos = ht_hash[i] & mask;
                while (nid[pos] != -1) pos = (pos + 1) & mask;
                nid[pos] = ht_id[i]; nh[pos] = ht_hash[i];
            }
            ht_cap = nc; ht_id.swap(nid); ht_hash.swap(nh);
        }
        size_t mask = ht_cap - 1, pos = h & mask;
        while (ht_id[pos] != -1) {
            if (ht_hash[pos] == h && memcmp(&state_pool[(size_t)ht_id[pos] * NW], bs, NW * sizeof(uint64_t)) == 0)
                return ht_id[pos];
            pos = (pos + 1) & mask;
        }
        int id = NS++;
        state_pool.insert(state_pool.end(), bs, bs + NW);
        ht_id[pos] = id; ht_hash[pos] = h;
        return id;
    };

    vector<uint64_t> tmp_y(NW), tmp_out(NW), tmp_u(NW);
    auto advance = [&](const uint64_t* carried, uint64_t* out) {
        memcpy(tmp_y.data(), base.data(), NW * sizeof(uint64_t));
        for (int w = 0; w < NW; ++w) {
            uint64_t bits = carried[w];
            while (bits) {
                int b = __builtin_ctzll(bits); bits &= bits - 1;
                int si = shift_idx[(w << 6) + b]; if (si >= 0) set_bit(tmp_y.data(), si);
            }
        }
        memset(out, 0, NW * sizeof(uint64_t));
        for (int w = 0; w < NW; ++w) {
            while (tmp_y[w]) {
                int b = __builtin_ctzll(tmp_y[w]); int idx = (w << 6) + b;
                set_bit(out, idx);
                const uint64_t* sup = &supersets[(size_t)idx * NW];
                for (int k = w; k < NW; ++k) tmp_y[k] &= ~sup[k];
            }
        }
    };

    vector<uint64_t> zero_bs(NW, 0);
    advance(zero_bs.data(), tmp_out.data());
    get_or_insert(tmp_out.data());

    vector<uint32_t> head; head.push_back(0);
    vector<CEdge> edges;
    long long total_arcs = 0;
    vector<pair<int, pair<uint16_t, uint16_t>>> local_e;

    for (int s = 0; s < NS; ++s) {
        if (NS > MAX_STATES) { cerr << "Exceeded MAX_STATES\n"; return 2; }
        local_e.clear();
        for (int m = 0; m < (1 << B_col); ++m) {
            const uint64_t* cur = &state_pool[(size_t)s * NW];
            const uint64_t* al = &allow[(size_t)m * NW];
            bool dead = false;
            for (int w = 0; w < NW; ++w) {
                tmp_u[w] = cur[w] & al[w];
                if (tmp_u[w] & closing[w]) { dead = true; break; }
            }
            if (dead) continue;
            advance(tmp_u.data(), tmp_out.data());
            int to = get_or_insert(tmp_out.data());
            ++total_arcs;
            local_e.push_back({to, {col_w[m], (uint16_t)m}});
        }
        sort(local_e.begin(), local_e.end(), [](const auto& a, const auto& b){
            return a.first != b.first ? a.first < b.first : a.second.first > b.second.first;
        });
        for (size_t i = 0; i < local_e.size(); ++i)
            if (i == 0 || local_e[i].first != local_e[i - 1].first)
                edges.push_back({local_e[i].first, local_e[i].second.first, local_e[i].second.second});
        head.push_back(edges.size());
    }
    { vector<uint64_t>().swap(state_pool); vector<int>().swap(ht_id); vector<uint64_t>().swap(ht_hash); }
    cerr << "Compressed states: " << NS << ", total_arcs: " << total_arcs << ", unique_edges: " << edges.size() << "\n";

    if (do_pot) {
        vector<long long> phi(NS, 0);
        int iters = 0;
        for (int k = 0; k < NS; ++k) {
            bool changed = false;
            for (int a = NS - 1; a >= 0; --a) {
                long long best = phi[a];
                for (uint32_t i = head[a]; i < head[a + 1]; ++i) {
                    long long cand = Q_pot * edges[i].weight - P_pot + phi[edges[i].to];
                    if (cand > best) best = cand;
                }
                if (best > phi[a]) { phi[a] = best; changed = true; }
            }
            ++iters; if (!changed) break;
        }
        bool ok = true;
        for (int a = 0; a < NS && ok; ++a)
            for (uint32_t i = head[a]; i < head[a + 1]; ++i)
                if (Q_pot * edges[i].weight - P_pot + phi[edges[i].to] > phi[a]) ok = false;
        long long mn = *min_element(phi.begin(), phi.end()), mx = *max_element(phi.begin(), phi.end());
        cout << "POTENTIAL_CHECK=" << (ok ? "PASS" : "FAIL") << " states=" << NS << " arcs=" << total_arcs
             << " iters=" << iters << " min_phi=" << mn << " max_phi=" << mx << " phi0=" << phi[0] << "\n";
        return ok ? 0 : 1;
    }

    // Howard's Policy Iteration
    vector<int> pi(NS, -1);
    for (int u = 0; u < NS; ++u) {
        int bi = -1, bw = -1;
        for (uint32_t i = head[u]; i < head[u + 1]; ++i)
            if ((int)edges[i].weight > bw) { bw = edges[i].weight; bi = i; }
        pi[u] = bi;
    }
    long long best_P = 0, best_Q = 1; vector<int> best_masks;
    vector<double> val(NS, 0.0), comp_mean(NS, 0.0); vector<int> vis(NS, 0); int vis_stamp = 0;
    for (int iter = 0; iter < 500; ++iter) {
        ++vis_stamp; double eta = -1e18; long long cur_P = 0, cur_Q = 1; vector<int> cyc_masks;
        for (int start = 0; start < NS; ++start) {
            if (vis[start] == vis_stamp || pi[start] == -1) continue;
            int u = start; vector<int> path;
            while (vis[u] < vis_stamp) {
                vis[u] = vis_stamp + 1; path.push_back(u); u = edges[pi[u]].to;
                if (vis[u] == vis_stamp + 1) {
                    long long sum = 0; int len = 0, idx = path.size() - 1;
                    vector<int> cn, cm;
                    while (true) {
                        int x = path[idx]; sum += edges[pi[x]].weight;
                        cn.push_back(x); cm.push_back(edges[pi[x]].mask); ++len;
                        if (x == u) break; --idx;
                    }
                    reverse(cn.begin(), cn.end()); reverse(cm.begin(), cm.end());
                    double m = (double)sum / len;
                    if (m > eta + 1e-12) { eta = m; cur_P = sum; cur_Q = len; cyc_masks = cm; }
                    val[u] = 0.0; comp_mean[u] = m;
                    for (int k = len - 1; k >= 1; --k) { int x = cn[k]; val[x] = edges[pi[x]].weight - m + val[edges[pi[x]].to]; comp_mean[x] = m; }
                    for (int k = idx - 1; k >= 0; --k) { int x = path[k]; comp_mean[x] = m; val[x] = edges[pi[x]].weight - m + val[edges[pi[x]].to]; }
                    for (int x : path) vis[x] = vis_stamp;
                    break;
                } else if (vis[u] == vis_stamp) {
                    double m = comp_mean[u];
                    for (int k = (int)path.size() - 1; k >= 0; --k) { int x = path[k]; comp_mean[x] = m; val[x] = edges[pi[x]].weight - m + val[edges[pi[x]].to]; vis[x] = vis_stamp; }
                    break;
                }
            }
        }
        best_P = cur_P; best_Q = cur_Q; best_masks = cyc_masks;
        bool improved = false; const double EPS = 1e-9;
        for (int u = 0; u < NS; ++u) {
            for (uint32_t i = head[u]; i < head[u + 1]; ++i) {
                int v = edges[i].to;
                if (comp_mean[v] > comp_mean[u] + EPS) { pi[u] = i; comp_mean[u] = comp_mean[v]; val[u] = edges[i].weight - comp_mean[v] + val[v]; improved = true; }
                else if (fabs(comp_mean[v] - comp_mean[u]) <= EPS) {
                    double nv = edges[i].weight - comp_mean[u] + val[v];
                    if (nv > val[u] + EPS) { pi[u] = i; val[u] = nv; improved = true; }
                }
            }
        }
        if (!improved) { cerr << "Howard converged in " << (iter + 1) << " iterations!\n"; break; }
    }
    long long den = best_Q * sum_w, g = std::gcd(best_P, den);
    cout << "MAX_MARKED_DENSITY = " << (best_P / g) << "/" << (den / g) << " (" << fixed << setprecision(6) << (double)best_P / den << ")\n";
    cout << "MIN_DEFECT_DENSITY = " << ((den - best_P) / g) << "/" << (den / g) << " (" << fixed << setprecision(6) << (double)(den - best_P) / den << ")\n";
    cout << "CYCLE_PERIOD = " << best_Q << " (sum_weight=" << best_P << "/" << best_Q << " per col, sum_w=" << sum_w << ")\n";
    cout << "EXTREMAL_CYCLE_MASKS:"; for (int m : best_masks) cout << " " << m; cout << "\n";
    return 0;
}
