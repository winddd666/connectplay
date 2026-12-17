// Track 32: High-Speed Single-Threaded 128-bit VCT Attacker for H_4^* & H_4 (N <= 128)
// Features:
// 1. Full 128-bit bitboard (__uint128_t), supports N <= 128 via hex duties file or CLI
// 2. True VCT: size-1 forcing moves do NOT decrement prep (only vcf_depth)
// 3. Sound Relevant-Zone defense pruning + Fail-Fast White ordering + Killer move
// 4. Fixed ~160 MiB bounded negative-pruning TT (safe under ulimit -v 2 GiB)
// 5. H_4^*-aware threat heuristics (4-block intersection + V-line north-south synergy)
// 6. Optional --init-b / --init-w, --first-moves, --focus-mask / --focus-plies, --top-k
// 7. Zero-trust JSON proof tree export with exact 128-bit hex duties
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

using u64 = uint64_t;
using u128 = unsigned __int128;

static inline u128 bit128(int c) { return (u128)1 << c; }

static inline int popc128(u128 x) {
    u64 lo = (u64)x;
    u64 hi = (u64)(x >> 64);
    return __builtin_popcountll(lo) + __builtin_popcountll(hi);
}

static inline int ctz128(u128 x) {
    u64 lo = (u64)x;
    if (lo != 0) return __builtin_ctzll(lo);
    return 64 + __builtin_ctzll((u64)(x >> 64));
}

static inline bool more_than_one(u128 x) {
    return x != 0 && (x & (x - 1)) != 0;
}

static u128 parse_hex128(const std::string& s) {
    size_t i = 0;
    while (i < s.size() && (s[i] == ' ' || s[i] == '\t' || s[i] == '\r' || s[i] == '\n')) ++i;
    if (i + 1 < s.size() && s[i] == '0' && (s[i + 1] == 'x' || s[i + 1] == 'X')) i += 2;
    u128 val = 0;
    for (; i < s.size(); ++i) {
        char ch = s[i];
        int d = -1;
        if (ch >= '0' && ch <= '9') d = ch - '0';
        else if (ch >= 'a' && ch <= 'f') d = 10 + (ch - 'a');
        else if (ch >= 'A' && ch <= 'F') d = 10 + (ch - 'A');
        else break;
        val = (val << 4) | (u128)d;
    }
    return val;
}

static std::string to_hex128(u128 x) {
    if (x == 0) return "0x0";
    static const char* hex = "0123456789abcdef";
    std::string s;
    while (x) {
        s.push_back(hex[(int)(x & 15)]);
        x >>= 4;
    }
    std::reverse(s.begin(), s.end());
    return "0x" + s;
}

static inline u64 mix64(u64 x) {
    x ^= x >> 30;
    x *= 0xbf58476d1ce4e5b9ULL;
    x ^= x >> 27;
    x *= 0x94d049bb133111ebULL;
    x ^= x >> 31;
    return x;
}

static inline size_t hash_state(u128 b, u128 w) {
    u64 h = mix64((u64)b ^ 0x9e3779b97f4a7c15ULL);
    h ^= mix64((u64)(b >> 64) + 0x517cc1b727220a95ULL);
    h ^= mix64((u64)w + 0x2545f4914f6cdd1dULL);
    h ^= mix64((u64)(w >> 64) + 0x94d049bb133111ebULL);
    return (size_t)h;
}

struct ProofNode {
    int move = -1;
    bool immediate_win = false;
    int forced_reply = -1;
    std::unique_ptr<ProofNode> forced_child;
    std::vector<std::pair<int, std::unique_ptr<ProofNode>>> replies;
    std::unique_ptr<ProofNode> default_child;
    u128 used_cells = 0;
};

struct FailEntry {
    u64 b_lo = 0;
    u64 b_hi = 0;
    u64 w_lo = 0;
    u64 w_hi = 0;
    uint8_t prep = 0;
    uint8_t vcf_depth = 0;
    uint8_t focus_plies = 0;
    uint8_t valid = 0;
    uint32_t pad = 0;
};
static_assert(sizeof(FailEntry) == 40, "FailEntry must be 40 bytes");

// 2^22 entries * 40 bytes = 160 MiB (well within 2 GiB ulimit -v)
static constexpr size_t TT_SIZE = (1ULL << 22);
static constexpr size_t TT_MASK = TT_SIZE - 1;

struct Attacker {
    int N = 32;
    int W = 4;
    int H = 8;
    u128 full_mask = 0;
    u128 init_b = 0;
    u128 init_w = 0;
    u128 focus_mask = 0;
    int init_focus_plies = 0;
    int top_k_black = 0; // 0 = unlimited (exact within candidate set)
    bool report_root = false;

    std::vector<u128> lines;
    std::vector<uint8_t> line_len;
    std::vector<std::vector<int>> cell_lines;
    std::vector<int> cell_center_bonus;
    std::vector<int> first_moves;
    std::vector<FailEntry> tt;
    int killer_w[32];

    u64 nodes = 0;
    u64 tt_hits = 0;
    u64 max_nodes = 50000000ULL;
    bool aborted = false;

    Attacker() : tt(TT_SIZE) {
        std::memset(killer_w, -1, sizeof(killer_w));
    }

    void clear_tt() {
        std::memset(tt.data(), 0, tt.size() * sizeof(FailEntry));
        std::memset(killer_w, -1, sizeof(killer_w));
        tt_hits = 0;
    }

    void init_duties(int n, int w, const std::vector<u128>& duties) {
        N = n;
        W = (w > 0) ? w : 4;
        H = (N + W - 1) / W;
        if (N <= 0 || N > 128) {
            fprintf(stderr, "Error: N=%d out of range [1..128]\n", N);
            exit(1);
        }
        full_mask = (N == 128) ? ~(u128)0 : (bit128(N) - 1);
        lines = duties;
        std::sort(lines.begin(), lines.end());
        lines.erase(std::unique(lines.begin(), lines.end()), lines.end());
        line_len.resize(lines.size());
        cell_lines.assign(N, {});
        for (int i = 0; i < (int)lines.size(); ++i) {
            u128 m = lines[i];
            line_len[i] = (uint8_t)popc128(m);
            while (m) {
                int c = ctz128(m);
                m &= m - 1;
                cell_lines[c].push_back(i);
            }
        }
        cell_center_bonus.assign(N, 0);
        double cy = (H - 1) * 0.5;
        double cx = (W - 1) * 0.5;
        for (int c = 0; c < N; ++c) {
            int y = c / W;
            int x = c % W;
            double dy = std::abs(y - cy);
            double dx = std::abs(x - cx);
            // Small center bias as tie-breaker
            int bonus = (int)(12.0 - dy * 1.0 - dx * 2.0);
            if (bonus < 0) bonus = 0;
            cell_center_bonus[c] = bonus;
        }
        nodes = 0;
        aborted = false;
    }

    inline bool tt_lookup_fail(u128 b, u128 w, int prep, int vcf_depth, int focus_plies) {
        const FailEntry& e = tt[hash_state(b, w) & TT_MASK];
        if (e.valid &&
            e.b_lo == (u64)b && e.b_hi == (u64)(b >> 64) &&
            e.w_lo == (u64)w && e.w_hi == (u64)(w >> 64) &&
            e.prep >= prep && e.vcf_depth >= vcf_depth &&
            e.focus_plies <= focus_plies) {
            tt_hits++;
            return true;
        }
        return false;
    }

    inline void tt_store_fail(u128 b, u128 w, int prep, int vcf_depth, int focus_plies) {
        FailEntry& e = tt[hash_state(b, w) & TT_MASK];
        bool same = e.valid &&
                    e.b_lo == (u64)b && e.b_hi == (u64)(b >> 64) &&
                    e.w_lo == (u64)w && e.w_hi == (u64)(w >> 64);
        if (!same || prep > e.prep ||
            (prep == e.prep && vcf_depth > e.vcf_depth) ||
            (prep == e.prep && vcf_depth == e.vcf_depth && focus_plies < e.focus_plies)) {
            e.b_lo = (u64)b;
            e.b_hi = (u64)(b >> 64);
            e.w_lo = (u64)w;
            e.w_hi = (u64)(w >> 64);
            e.prep = (uint8_t)prep;
            e.vcf_depth = (uint8_t)vcf_depth;
            e.focus_plies = (uint8_t)focus_plies;
            e.valid = 1;
        }
    }

    std::unique_ptr<ProofNode> vcf(u128 b, u128 w, int depth) {
        if (++nodes > max_nodes) { aborted = true; return nullptr; }
        if (tt_lookup_fail(b, w, 0, depth, 0)) return nullptr;

        u128 empty = full_mask ^ (b | w);
        u128 threat_cells = 0;
        u128 multi_threat_cells = 0;

        for (size_t i = 0; i < lines.size(); ++i) {
            u128 lm = lines[i];
            if (lm & w) continue;
            u128 rem = lm & empty;
            int pc = popc128(rem);
            if (pc == 0) {
                auto nd = std::make_unique<ProofNode>();
                nd->immediate_win = true;
                nd->used_cells = lm;
                return nd;
            }
            if (pc == 1) {
                int c = ctz128(rem);
                auto nd = std::make_unique<ProofNode>();
                nd->move = c;
                nd->immediate_win = true;
                nd->used_cells = lm;
                return nd;
            }
            if (pc == 2) {
                multi_threat_cells |= (threat_cells & rem);
                threat_cells |= rem;
            }
        }
        if (depth <= 1 || threat_cells == 0) {
            tt_store_fail(b, w, 0, depth, 0);
            return nullptr;
        }

        // Order multi-threat cells first (potential instant double-threat wins!)
        u128 passes[2] = { multi_threat_cells, threat_cells & ~multi_threat_cells };
        for (int p = 0; p < 2; ++p) {
            u128 e = passes[p];
            while (e) {
                int c = ctz128(e);
                e &= e - 1;
                u128 nb = b | bit128(c);
                u128 nempty = empty ^ bit128(c);
                u128 forced = 0;
                u128 win_lines_union = 0;
                for (int li : cell_lines[c]) {
                    u128 lm = lines[li];
                    if (lm & w) continue;
                    u128 rem = lm & nempty;
                    int pc = popc128(rem);
                    if (pc == 0) {
                        auto nd = std::make_unique<ProofNode>();
                        nd->move = c;
                        nd->immediate_win = true;
                        nd->used_cells = lm;
                        return nd;
                    }
                    if (pc == 1) {
                        forced |= rem;
                        win_lines_union |= lm;
                    }
                }
                if (more_than_one(forced)) {
                    auto nd = std::make_unique<ProofNode>();
                    nd->move = c;
                    nd->immediate_win = true;
                    nd->used_cells = win_lines_union;
                    return nd;
                }
                if (forced) {
                    int f = ctz128(forced);
                    auto child = vcf(nb, w | forced, depth - 1);
                    if (child) {
                        auto nd = std::make_unique<ProofNode>();
                        nd->move = c;
                        nd->forced_reply = f;
                        nd->used_cells = child->used_cells | win_lines_union | bit128(c) | bit128(f);
                        nd->forced_child = std::move(child);
                        return nd;
                    }
                    if (aborted) return nullptr;
                }
            }
        }
        tt_store_fail(b, w, 0, depth, 0);
        return nullptr;
    }

    std::unique_ptr<ProofNode> attack_black(u128 b, u128 w, int prep, int vcf_depth, int focus_plies, int ply) {
        if (++nodes > max_nodes) { aborted = true; return nullptr; }
        if (tt_lookup_fail(b, w, prep, vcf_depth, focus_plies)) return nullptr;

        auto v = vcf(b, w, vcf_depth);
        if (v) return v;
        if (aborted || prep <= 0) return nullptr;

        u128 empty = full_mask ^ (b | w);
        u128 cand_mask = 0;
        bool is_root = (b == init_b && w == init_w);

        if (is_root && !first_moves.empty()) {
            for (int fm : first_moves) cand_mask |= bit128(fm);
            cand_mask &= empty;
        } else if (b == 0) {
            cand_mask = empty;
        } else {
            for (size_t i = 0; i < lines.size(); ++i) {
                u128 lm = lines[i];
                if (lm & w) continue;
                u128 rem = lm & empty;
                if ((lm & b) != 0) {
                    cand_mask |= rem;
                } else if (popc128(rem) <= 3) {
                    cand_mask |= rem;
                }
            }
        }

        if (focus_plies > 0 && focus_mask != 0) {
            u128 focused = cand_mask & focus_mask;
            // Always also allow immediate 1-threat creating cells (pc==2 lines) outside focus
            for (size_t i = 0; i < lines.size(); ++i) {
                u128 lm = lines[i];
                if (lm & w) continue;
                u128 rem = lm & empty;
                if (popc128(rem) <= 2) focused |= rem;
            }
            if (focused != 0) cand_mask = focused;
        }

        struct C { int sc; int c; };
        C cands[128];
        int nc = 0;
        u128 e = cand_mask;
        while (e) {
            int c = ctz128(e);
            e &= e - 1;
            int sc = cell_center_bonus[c];
            int active_4b = 0;
            int active_v7 = 0;
            for (int li : cell_lines[c]) {
                u128 lm = lines[li];
                if (lm & w) continue;
                int r = popc128(lm & empty);
                int len = line_len[li];
                if (r == 2) {
                    sc += 420;
                    if (len <= 4) active_4b++;
                    else active_v7++;
                } else if (r == 3) {
                    sc += (len <= 4) ? 65 : 75;
                    if (len <= 4) active_4b++;
                    else active_v7++;
                } else if (r == 4) {
                    sc += (len <= 4) ? 10 : 28;
                    if (len > 4) active_v7++;
                } else if (r == 5) {
                    sc += 12;
                    if (len > 4) active_v7++;
                } else if (r == 6) {
                    sc += 5;
                    if (len > 4) active_v7++;
                } else {
                    sc += 1;
                }
            }
            // Synergy bonus: intersecting active 4-blocks + V7 line (north-south bridge)
            if (active_4b >= 2) sc += 30 * (active_4b - 1);
            if (active_4b >= 1 && active_v7 >= 1) sc += 25;
            cands[nc++] = {sc, c};
        }
        std::sort(cands, cands + nc, [](const C& a, const C& b) { return a.sc > b.sc; });

        int limit = nc;
        if (!is_root && top_k_black > 0 && nc > top_k_black) {
            limit = top_k_black;
        }

        int next_focus = (focus_plies > 0) ? (focus_plies - 1) : 0;

        for (int i = 0; i < limit; ++i) {
            int c = cands[i].c;
            u128 nb = b | bit128(c);
            u128 nempty = empty ^ bit128(c);

            u128 forced = 0;
            u128 win_lines_union = 0;
            for (int li : cell_lines[c]) {
                u128 lm = lines[li];
                if (lm & w) continue;
                u128 rem = lm & nempty;
                int pc = popc128(rem);
                if (pc == 0) {
                    auto nd = std::make_unique<ProofNode>();
                    nd->move = c;
                    nd->immediate_win = true;
                    nd->used_cells = lm;
                    return nd;
                }
                if (pc == 1) {
                    forced |= rem;
                    win_lines_union |= lm;
                }
            }
            if (more_than_one(forced)) {
                auto nd = std::make_unique<ProofNode>();
                nd->move = c;
                nd->immediate_win = true;
                nd->used_cells = win_lines_union;
                return nd;
            }
            if (forced) {
                if (vcf_depth <= 1) continue;
                int f = ctz128(forced);
                // TRUE VCT: forcing move does NOT decrement prep or focus_plies!
                auto child = attack_black(nb, w | forced, prep, vcf_depth - 1, focus_plies, ply + 1);
                if (child) {
                    auto nd = std::make_unique<ProofNode>();
                    nd->move = c;
                    nd->forced_reply = f;
                    nd->used_cells = child->used_cells | win_lines_union | bit128(c) | bit128(f);
                    nd->forced_child = std::move(child);
                    return nd;
                }
                if (aborted) return nullptr;
                continue;
            }

            // Non-forcing move: sound relevant-zone defense
            auto def_child = attack_black(nb, w, prep - 1, vcf_depth, next_focus, ply + 1);
            if (!def_child) {
                if (aborted) return nullptr;
                if (is_root && report_root) {
                    printf("    [root b0=%d (%d,%d)] failed even on White PASS\n", c, c % W, c / W);
                    fflush(stdout);
                }
                continue;
            }

            u128 rel = def_child->used_cells & nempty;
            C wcands[128];
            int nwc = 0;
            u128 re = rel;
            int kw = (ply < 32) ? killer_w[ply] : -1;
            while (re) {
                int wc = ctz128(re);
                re &= re - 1;
                int sc = (wc == kw) ? 100000 : 0;
                for (int li : cell_lines[wc]) {
                    u128 lm = lines[li];
                    if (lm & w) continue;
                    int r = popc128(lm & nempty);
                    if (r == 2) sc += 400;
                    else if (r == 3) sc += 55;
                    else if (r == 4) sc += 12;
                    else sc += 2;
                }
                wcands[nwc++] = {sc, wc};
            }
            std::sort(wcands, wcands + nwc, [](const C& a, const C& b) { return a.sc > b.sc; });

            bool all_beaten = true;
            int refuter = -1;
            int beaten_cnt = 0;
            std::vector<std::pair<int, std::unique_ptr<ProofNode>>> reps;
            u128 total_used = def_child->used_cells | bit128(c);
            for (int j = 0; j < nwc; ++j) {
                int wc = wcands[j].c;
                auto rc = attack_black(nb, w | bit128(wc), prep - 1, vcf_depth, next_focus, ply + 1);
                if (!rc) {
                    all_beaten = false;
                    refuter = wc;
                    if (ply < 32) killer_w[ply] = wc;
                    break;
                }
                beaten_cnt++;
                total_used |= rc->used_cells | bit128(wc);
                reps.push_back({wc, std::move(rc)});
            }
            if (aborted) return nullptr;
            if (all_beaten) {
                auto nd = std::make_unique<ProofNode>();
                nd->move = c;
                nd->replies = std::move(reps);
                nd->default_child = std::move(def_child);
                nd->used_cells = total_used;
                return nd;
            } else if (is_root && report_root) {
                printf("    [root b0=%d (%d,%d)] rel=%d beaten=%d refuted_by w0=%d (%d,%d)\n",
                       c, c % W, c / W, nwc, beaten_cnt, refuter, refuter % W, refuter / W);
                fflush(stdout);
            }
        }
        // Only store in TT if we didn't truncate Black's candidate list at this node
        if (is_root || top_k_black == 0 || nc <= top_k_black) {
            tt_store_fail(b, w, prep, vcf_depth, focus_plies);
        }
        return nullptr;
    }
};

void write_node_json(std::ostream& os, const ProofNode* nd) {
    os << "{\"move\":" << nd->move;
    if (nd->immediate_win) {
        os << ",\"win\":true}";
        return;
    }
    if (nd->forced_reply >= 0) {
        os << ",\"forced\":" << nd->forced_reply << ",\"child\":";
        write_node_json(os, nd->forced_child.get());
        os << "}";
        return;
    }
    os << ",\"replies\":{";
    for (size_t i = 0; i < nd->replies.size(); ++i) {
        if (i > 0) os << ",";
        os << "\"" << nd->replies[i].first << "\":";
        write_node_json(os, nd->replies[i].second.get());
    }
    os << "},\"default\":";
    write_node_json(os, nd->default_child.get());
    os << "}";
}

int main(int argc, char** argv) {
    int custom_n = 0, custom_w = 4, min_prep = 1, max_prep = 4, vcf_depth = 12;
    int focus_plies = 0, top_k = 0;
    bool report_root = false;
    u64 max_nodes = 40000000ULL;
    u128 init_b = 0, init_w = 0, focus_mask = 0;
    std::string duties_str = "", duties_file = "", first_str = "", export_path = "";

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--n" && i + 1 < argc) custom_n = std::stoi(argv[++i]);
        else if (a == "--w" && i + 1 < argc) custom_w = std::stoi(argv[++i]);
        else if (a == "--duties" && i + 1 < argc) duties_str = argv[++i];
        else if (a == "--duties-file" && i + 1 < argc) duties_file = argv[++i];
        else if (a == "--first-moves" && i + 1 < argc) first_str = argv[++i];
        else if (a == "--init-b" && i + 1 < argc) init_b = parse_hex128(argv[++i]);
        else if (a == "--init-w" && i + 1 < argc) init_w = parse_hex128(argv[++i]);
        else if (a == "--focus-mask" && i + 1 < argc) focus_mask = parse_hex128(argv[++i]);
        else if (a == "--focus-plies" && i + 1 < argc) focus_plies = std::stoi(argv[++i]);
        else if (a == "--top-k" && i + 1 < argc) top_k = std::stoi(argv[++i]);
        else if (a == "--min-prep" && i + 1 < argc) min_prep = std::stoi(argv[++i]);
        else if (a == "--max-prep" && i + 1 < argc) max_prep = std::stoi(argv[++i]);
        else if (a == "--vcf-depth" && i + 1 < argc) vcf_depth = std::stoi(argv[++i]);
        else if (a == "--max-nodes" && i + 1 < argc) max_nodes = std::stoull(argv[++i]);
        else if (a == "--export" && i + 1 < argc) export_path = argv[++i];
        else if (a == "--report-root") report_root = true;
    }

    std::vector<u128> duties;
    if (!duties_file.empty()) {
        std::ifstream ifs(duties_file);
        if (!ifs) {
            fprintf(stderr, "Error: cannot open duties file %s\n", duties_file.c_str());
            return 2;
        }
        std::string line;
        while (std::getline(ifs, line)) {
            u128 m = parse_hex128(line);
            if (m != 0) duties.push_back(m);
        }
    } else if (!duties_str.empty()) {
        size_t pos = 0;
        while (pos < duties_str.size()) {
            size_t comma = duties_str.find(',', pos);
            if (comma == std::string::npos) comma = duties_str.size();
            u128 m = parse_hex128(duties_str.substr(pos, comma - pos));
            if (m != 0) duties.push_back(m);
            pos = comma + 1;
        }
    }

    Attacker A;
    A.init_duties(custom_n, custom_w, duties);
    A.init_b = init_b;
    A.init_w = init_w;
    A.focus_mask = focus_mask;
    A.init_focus_plies = focus_plies;
    A.top_k_black = top_k;
    A.report_root = report_root;
    A.max_nodes = max_nodes;

    if (!first_str.empty()) {
        size_t p = 0;
        while (p < first_str.size()) {
            size_t cm = first_str.find(',', p);
            if (cm == std::string::npos) cm = first_str.size();
            A.first_moves.push_back(std::stoi(first_str.substr(p, cm - p)));
            p = cm + 1;
        }
    }

    printf("Config: N=%d (%dx%d) |lines|=%zu first=%zu focus_plies=%d top_k=%d init_b=%s init_w=%s\n",
           A.N, A.W, A.H, A.lines.size(), A.first_moves.size(), focus_plies, top_k,
           to_hex128(init_b).c_str(), to_hex128(init_w).c_str());
    fflush(stdout);

    for (int prep = min_prep; prep <= max_prep; ++prep) {
        A.nodes = 0;
        A.aborted = false;
        A.clear_tt();
        auto t0 = std::chrono::steady_clock::now();
        auto tree = A.attack_black(init_b, init_w, prep, vcf_depth, focus_plies, 0);
        double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        printf("  prep=%d vcf=%d -> %-11s (nodes=%llu, tt_hits=%llu, %.3fs)\n",
               prep, vcf_depth,
               A.aborted ? "ABORTED" : (tree ? "BLACK_WINS!" : "no_win"),
               (unsigned long long)A.nodes, (unsigned long long)A.tt_hits, dt);
        fflush(stdout);
        if (tree) {
            if (!export_path.empty()) {
                std::ofstream ofs(export_path);
                ofs << "{\"N\":" << A.N << ",\"W\":" << A.W << ",\"H\":" << A.H
                    << ",\"init_b\":\"" << to_hex128(init_b)
                    << "\",\"init_w\":\"" << to_hex128(init_w)
                    << "\",\"duties_hex\":[";
                for (size_t i = 0; i < A.lines.size(); ++i) {
                    if (i > 0) ofs << ",";
                    ofs << "\"" << to_hex128(A.lines[i]) << "\"";
                }
                ofs << "],\"tree\":";
                write_node_json(ofs, tree.get());
                ofs << "}\n";
                ofs.close();
                printf("  EXPORTED_BLACK_TREE=%s\n", export_path.c_str());
            }
            return 0;
        }
        if (A.aborted) break;
    }
    return 0;
}
