#include <bits/stdc++.h>
using namespace std;

// Memory-efficient CSR Exact Integer Potential Verifier for H=7 (and any H)!
// CLI: verify_pot_csr P Q [MAX_STATES] < input.txt
// Proves: Q * weight(m) - P + phi[after] <= phi[before] on EVERY labeled transition!

struct CEdge { int to; uint16_t weight; };

int main(int argc, char** argv) {
    if (argc < 3) { cerr << "Usage: verify_pot_csr P Q [MAX_STATES]\n"; return 1; }
    long long P = stoll(argv[1]), Q = stoll(argv[2]);
    int MAX_STATES = argc > 3 ? stoi(argv[3]) : 900000;

    int H; if (!(cin >> H)) return 1;
    vector<int> row_w(H); int sum_w = 0;
    for (int j = 0; j < H; ++j) { cin >> row_w[j]; sum_w += row_w[j]; }
    string line; getline(cin, line);

    vector<vector<pair<int,int>>> shapes;
    while (getline(cin, line)) {
        stringstream ss(line); string tok; vector<pair<int,int>> sh;
        while (ss >> tok) {
            auto c = tok.find(','); if (c == string::npos) continue;
            sh.push_back({stoi(tok.substr(0, c)), stoi(tok.substr(c + 1))});
        }
        if (!sh.empty()) shapes.push_back(sh);
    }

    using u128 = unsigned __int128;
    set<u128> fresh_set;
    for (auto& g : shapes) {
        int max_j = 0, max_i = 0;
        for (auto [i, j] : g) { max_j = max(max_j, j); max_i = max(max_i, i); }
        if (max_j >= H || (max_i + 1) * H > 128) continue;
        for (int r = 0; r <= H - 1 - max_j; ++r) {
            u128 w = 0;
            for (auto [i, j] : g) w |= (u128(1) << (H * i + j + r));
            fresh_set.insert(w);
        }
    }
    set<u128> pending_set;
    for (u128 w : fresh_set) { while (w) { pending_set.insert(w); w >>= H; } }
    auto pc128 = [](u128 x){ return __builtin_popcountll((uint64_t)x) + __builtin_popcountll((uint64_t)(x >> 64)); };
    vector<u128> order(pending_set.begin(), pending_set.end());
    sort(order.begin(), order.end(), [&](u128 a, u128 b){
        int pa = pc128(a), pb = pc128(b); return pa != pb ? pa < pb : a < b;
    });

    int Np = order.size(), NW = (Np + 63) / 64;
    auto set_bit = [&](uint64_t* bs, int idx){ bs[idx >> 6] |= (1ULL << (idx & 63)); };
    map<u128, int> w2i; for (int i = 0; i < Np; ++i) w2i[order[i]] = i;
    int full_col = (1 << H) - 1;

    vector<uint64_t> allow((1 << H) * NW, 0);
    for (int m = 0; m < (1 << H); ++m) {
        int zb = full_col ^ m;
        for (int i = 0; i < Np; ++i)
            if (((uint64_t)order[i] & zb) == 0) set_bit(&allow[m * NW], i);
    }
    vector<uint64_t> closing(NW, 0);
    for (int i = 0; i < Np; ++i) if (order[i] <= (u128)full_col) set_bit(closing.data(), i);
    vector<int> shift_idx(Np, -1);
    for (int i = 0; i < Np; ++i) { u128 s = order[i] >> H; if (s) shift_idx[i] = w2i[s]; }
    vector<uint64_t> supersets(Np * NW, 0);
    for (int i = 0; i < Np; ++i)
        for (int j = 0; j < Np; ++j)
            if ((order[j] & order[i]) == order[i]) set_bit(&supersets[i * NW], j);
    vector<uint64_t> base(NW, 0);
    for (u128 w : fresh_set) set_bit(base.data(), w2i[w]);
    vector<uint16_t> col_w(1 << H, 0);
    for (int m = 0; m < (1 << H); ++m)
        for (int j = 0; j < H; ++j) if (m >> j & 1) col_w[m] += row_w[j];

    vector<uint64_t> state_pool;
    state_pool.reserve((size_t)min(MAX_STATES, 300000) * NW);
    auto hash_bs = [&](const uint64_t* p) -> uint64_t {
        uint64_t h = 14695981039346656037ULL;
        for (int w = 0; w < NW; ++w) { h ^= p[w]; h *= 1099511628211ULL; }
        return h;
    };
    size_t ht_cap = 1 << 18;
    vector<int> ht_id(ht_cap, -1);
    vector<uint64_t> ht_hash(ht_cap, 0);
    int NS = 0;

    auto get_or_insert = [&](const uint64_t* bs) -> int {
        uint64_t h = hash_bs(bs);
        if ((size_t)NS * 10 >= ht_cap * 7) {
            size_t new_cap = ht_cap * 2;
            vector<int> nid(new_cap, -1); vector<uint64_t> nh(new_cap, 0);
            size_t mask = new_cap - 1;
            for (size_t i = 0; i < ht_cap; ++i) if (ht_id[i] != -1) {
                size_t pos = ht_hash[i] & mask;
                while (nid[pos] != -1) pos = (pos + 1) & mask;
                nid[pos] = ht_id[i]; nh[pos] = ht_hash[i];
            }
            ht_cap = new_cap; ht_id.swap(nid); ht_hash.swap(nh);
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
    vector<CEdge> edges; edges.reserve(5000000);
    long long total_arcs = 0;
    vector<pair<int, uint16_t>> local_e; local_e.reserve(1 << H);

    for (int s = 0; s < NS; ++s) {
        if (NS > MAX_STATES) { cerr << "Exceeded MAX_STATES\n"; return 2; }
        local_e.clear();
        for (int m = 0; m < (1 << H); ++m) {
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
            local_e.push_back({to, col_w[m]});
        }
        sort(local_e.begin(), local_e.end(), [](const auto& a, const auto& b){
            return a.first != b.first ? a.first < b.first : a.second > b.second;
        });
        for (size_t i = 0; i < local_e.size(); ++i)
            if (i == 0 || local_e[i].first != local_e[i - 1].first)
                edges.push_back({local_e[i].first, local_e[i].second});
        head.push_back(edges.size());
    }

    { vector<uint64_t>().swap(state_pool); vector<int>().swap(ht_id); vector<uint64_t>().swap(ht_hash); }

    vector<long long> phi(NS, 0);
    int iters = 0;
    for (int k = 0; k < NS; ++k) {
        bool changed = false;
        for (int a = NS - 1; a >= 0; --a) {
            long long best = phi[a];
            for (uint32_t i = head[a]; i < head[a + 1]; ++i) {
                long long cand = Q * edges[i].weight - P + phi[edges[i].to];
                if (cand > best) best = cand;
            }
            if (best > phi[a]) { phi[a] = best; changed = true; }
        }
        ++iters;
        if (!changed) break;
    }

    // Exhaustive independent check on EVERY single edge!
    bool ok = true;
    for (int a = 0; a < NS && ok; ++a) {
        for (uint32_t i = head[a]; i < head[a + 1]; ++i) {
            if (Q * edges[i].weight - P + phi[edges[i].to] > phi[a]) { ok = false; break; }
        }
    }
    long long mn = *min_element(phi.begin(), phi.end());
    long long mx = *max_element(phi.begin(), phi.end());
    map<long long, int> mult;
    for (long long v : phi) mult[v]++;
    cout << "POTENTIAL_CHECK=" << (ok ? "PASS" : "FAIL")
         << " H=" << H << " states=" << NS << " arcs=" << total_arcs
         << " iters=" << iters << " min_phi=" << mn << " max_phi=" << mx << " phi0=" << phi[0] << "\n";
    cout << "POTENTIAL_MULTIPLICITIES:";
    for (auto [v, c] : mult) cout << " (" << v << "," << c << ")";
    cout << "\n";
    long long def_num = Q * sum_w - P;
    long long g = std::gcd(def_num, Q * sum_w);
    cout << "FINITE_BOX_BOUND: " << (Q * sum_w) << " * (D + M_eff) >= (h - " << (H - 1) << ") * ("
         << def_num << " * n - " << phi[0] << ")\n";
    cout << "ASYMPTOTIC_DEFECT_LOWER_BOUND: " << (def_num / g) << "/" << (Q * sum_w / g)
         << " (" << fixed << setprecision(6) << (double)def_num / (Q * sum_w) << ")\n";
    return ok ? 0 : 1;
}
