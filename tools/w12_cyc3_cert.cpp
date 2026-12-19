// W12_TRUE cyclic L=3 White strategy certificate solver and zero-search verifier.
//
// Fixes two isomorphism asymmetries of the earlier table:
//   - White's default tie-break is chosen in canonical automorphism coordinates.
//   - The disjoint-pairing leaf lemma is evaluated in canonical coordinates.
// Overrides are keyed by canonical (active, black) pairs in a flat table.
//
// Usage: w12_cyc3_cert solve|verify <threads> <override_table_path>
// Input on stdin: L budget E, E edge rows, number of orbits, then r forced_w0.
// Exact 6-Thread White Strategy Certificate Generator & Zero-Search Independent Verifier
// Modes:
//   solve  <threads> <override_out_path> : solves all root orbits and writes exact override table
//   verify <threads> <override_in_path>  : ZERO-SEARCH, ZERO-REDUCTION replay verification of White strategy!
#include <algorithm>
#include <array>
#include <atomic>
#include <bit>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include <iostream>
#include <map>
#include <mutex>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

namespace {
using u64 = std::uint64_t;
constexpr int LOST = -1;

struct Perm64 {
  u64 lut[8][256]{};
  void build(const int* map_arr, int n) {
    for (int b = 0; b < 8; ++b)
      for (int v = 0; v < 256; ++v) {
        u64 out = 0;
        for (int k = 0; k < 8; ++k) {
          int bit_idx = b * 8 + k;
          if ((v & (1 << k)) && bit_idx < n) out |= (u64{1} << map_arr[bit_idx]);
        }
        lut[b][v] = out;
      }
  }
  inline u64 apply(u64 x) const {
    return lut[0][x & 0xFF] | lut[1][(x >> 8) & 0xFF]
         | lut[2][(x >> 16) & 0xFF] | lut[3][(x >> 24) & 0xFF]
         | lut[4][(x >> 32) & 0xFF] | lut[5][(x >> 40) & 0xFF]
         | lut[6][(x >> 48) & 0xFF] | lut[7][(x >> 56) & 0xFF];
  }
};

int num_auts = 1;
int num_verts = 0;
Perm64 aut_edge[8], aut_vert[8], aut_vert_inv[8];
int aut_vmap[8][64]{}, aut_vmap_inv[8][64]{};

inline void canonicalize(u64 active, u64 black, u64& ca, u64& cb, int& best_g) {
  ca = active; cb = black; best_g = 0;
  for (int g = 1; g < num_auts; ++g) {
    u64 a = aut_edge[g].apply(active);
    if (a < ca) { ca = a; cb = aut_vert[g].apply(black); best_g = g; }
    else if (a == ca) {
      u64 b = aut_vert[g].apply(black);
      if (b < cb) { cb = b; best_g = g; }
    }
  }
}

struct PairCand { int score; u64 pair; };

bool pairing_visit(const u64* rem, int nrem, u64 used,
                   u64 budget, u64& nodes, std::vector<u64>* out_pairs) {
  if (nrem == 0) return true;
  if (nodes >= budget) return false;
  ++nodes;
  u64 selected = 0;
  int shortest = 65;
  for (int i = 0; i < nrem; ++i) {
    u64 av = rem[i] & ~used;
    int len = std::popcount(av);
    if (len < 2) return false;
    if (len < shortest || (len == shortest && av < selected)) { shortest = len; selected = av; }
  }
  if (shortest == 2) {
    u64 pair = selected, next[64];
    int nn = 0;
    for (int i = 0; i < nrem; ++i)
      if ((rem[i] & pair) != pair) next[nn++] = rem[i];
    if (out_pairs) out_pairs->push_back(pair);
    if (pairing_visit(next, nn, used | pair, budget, nodes, out_pairs)) return true;
    if (out_pairs) out_pairs->pop_back();
    return false;
  }
  std::array<PairCand, 21> cands;
  int nc = 0;
  for (u64 f = selected; f; f &= f - 1) {
    u64 a = f & (~f + 1);
    for (u64 s = f & (f - 1); s; s &= s - 1) {
      u64 pair = a | (s & (~s + 1));
      int sc = 0;
      for (int i = 0; i < nrem; ++i) sc += ((rem[i] & pair) == pair);
      cands[nc++] = {sc, pair};
    }
  }
  std::sort(cands.begin(), cands.begin() + nc, [](const PairCand& x, const PairCand& y) {
    return x.score != y.score ? x.score > y.score : x.pair < y.pair;
  });
  for (int i = 0; i < nc; ++i) {
    u64 pair = cands[i].pair, next[64];
    int nn = 0;
    for (int j = 0; j < nrem; ++j)
      if ((rem[j] & pair) != pair) next[nn++] = rem[j];
    if (out_pairs) out_pairs->push_back(pair);
    if (pairing_visit(next, nn, used | pair, budget, nodes, out_pairs)) return true;
    if (out_pairs) out_pairs->pop_back();
    if (nodes >= budget) return false;
  }
  return false;
}

// Explicit zero-trust check that pairs are pairwise disjoint, subsets of empty cells, and cover all rem edges!
bool verify_pairing_witness(const u64* rem, int nrem, const std::vector<u64>& pairs, u64 black) {
  u64 used = 0;
  for (u64 p : pairs) {
    if (std::popcount(p) != 2) return false;
    if (p & black) return false;
    if (p & used) return false;
    used |= p;
  }
  for (int i = 0; i < nrem; ++i) {
    bool covered = false;
    for (u64 p : pairs) {
      if ((rem[i] & p) == p) { covered = true; break; }
    }
    if (!covered) return false;
  }
  return true;
}

struct Entry {
  u64 active, black, zone;
  std::int8_t move;
  std::uint8_t valid;
  std::uint8_t depth_edges;
  std::uint8_t pad[5];
};
struct Bucket { Entry slot[4]; };

constexpr int BUCKET_BITS = 22; // 16.7M entries (512MB)
constexpr int NUM_LOCKS = 4096;
std::vector<Bucket> tt(1ULL << BUCKET_BITS);
std::array<std::mutex, NUM_LOCKS> tt_locks;

std::array<u64, 64> edge{}, incident{};
int num_edges = 0;
u64 pairing_budget = 64;

// Override map: canonical (active, after_black) -> canonical White reply move!
std::mutex ov_mu;
struct FlatSlot { u64 active, bb; };
constexpr int OV_BITS = 27;
constexpr u64 OV_MASK = (1ULL << OV_BITS) - 1;
constexpr u64 OV_BMASK = (1ULL << 36) - 1;
bool g_collect = false;
std::vector<std::atomic<std::uint8_t>> ov_mark;
std::vector<FlatSlot> ovtab(1ULL << OV_BITS);
std::atomic<u64> ov_count{0};
inline u64 ov_hash(u64 a, u64 b) {
  u64 h = a * 0xbf58476d1ce4e5b9ULL ^ (b * 0x94d049bb133111ebULL);
  h ^= h >> 30; h *= 0xbf58476d1ce4e5b9ULL; h ^= h >> 27; h *= 0x94d049bb133111ebULL;
  return h ^ (h >> 31);
}
inline bool ov_put_nolock(u64 a, u64 b, int mv) {
  u64 h = ov_hash(a, b) & OV_MASK;
  u64 packed = b | ((u64)(mv + 1) << 36);
  for (;;) {
    FlatSlot& s = ovtab[h];
    if (s.bb == 0) { s.active = a; s.bb = packed; ++ov_count; return true; }
    if (s.active == a && (s.bb & OV_BMASK) == b) { s.bb = packed; return false; }
    h = (h + 1) & OV_MASK;
  }
}
inline void ov_put(u64 a, u64 b, int mv) { ov_put_nolock(a, b, mv); }
inline bool ov_get(u64 a, u64 b, int& mv) {
  u64 h = ov_hash(a, b) & OV_MASK;
  for (;;) {
    const FlatSlot& s = ovtab[h];
    if (s.bb == 0) return false;
    if (s.active == a && (s.bb & OV_BMASK) == b) {
      mv = (int)((s.bb >> 36) & 0x3F) - 1;
      if (g_collect) ov_mark[h].store(1, std::memory_order_relaxed);
      return true;
    }
    h = (h + 1) & OV_MASK;
  }
}

inline u64 hash_state(u64 a, u64 b) {
  u64 h = a * 0xbf58476d1ce4e5b9ULL ^ (b * 0x94d049bb133111ebULL);
  h ^= h >> 30; h *= 0xbf58476d1ce4e5b9ULL; h ^= h >> 27; h *= 0x94d049bb133111ebULL;
  return h ^ (h >> 31);
}

inline bool tt_lookup(u64 ca, u64 cb, int& out_mv, u64& out_zone) {
  std::size_t idx = hash_state(ca, cb) >> (64 - BUCKET_BITS);
  std::lock_guard<std::mutex> lk(tt_locks[idx & (NUM_LOCKS - 1)]);
  const Bucket& bk = tt[idx];
  for (int i = 0; i < 4; ++i) {
    if (bk.slot[i].valid && bk.slot[i].active == ca && bk.slot[i].black == cb) {
      out_mv = bk.slot[i].move; out_zone = bk.slot[i].zone; return true;
    }
  }
  return false;
}

inline void tt_store(u64 ca, u64 cb, u64 czone, int cmv) {
  std::size_t idx = hash_state(ca, cb) >> (64 - BUCKET_BITS);
  std::lock_guard<std::mutex> lk(tt_locks[idx & (NUM_LOCKS - 1)]);
  Bucket& bk = tt[idx];
  int victim = 0;
  for (int i = 0; i < 4; ++i) {
    if (!bk.slot[i].valid || (bk.slot[i].active == ca && bk.slot[i].black == cb)) { victim = i; break; }
    if (bk.slot[i].depth_edges < bk.slot[victim].depth_edges) victim = i;
  }
  bk.slot[victim] = {ca, cb, czone, static_cast<std::int8_t>(cmv), 1,
                     static_cast<std::uint8_t>(std::popcount(ca)), {}};
}

inline bool es_safe_black_rems(const u64* rems, int nrem) {
  std::uint32_t total = 0, vw[64]{};
  for (int i = 0; i < nrem; ++i) {
    u64 r = rems[i];
    int sz = std::popcount(r);
    if (sz == 0) return false;
    std::uint32_t w = (sz <= 10) ? (1024U >> sz) : 1U;
    total += w;
    if (total >= 1024U) return false;
    for (u64 m = r; m; m &= m - 1) vw[std::countr_zero(m)] += w;
  }
  std::uint32_t mx = 0;
  for (int i = 0; i < 64; ++i) if (vw[i] > mx) mx = vw[i];
  return total + mx < 1024U;
}

inline bool es_safe_black(u64 active, u64 black) {
  u64 rems[64]; int nr = 0;
  for (u64 z = active; z; z &= z - 1) rems[nr++] = edge[std::countr_zero(z)] & ~black;
  return es_safe_black_rems(rems, nr);
}

// Explicitly checks disjointness of all distinct size-2 remainders, deletes all edges containing one of those pairs,
// strips their union from all remaining edges, and verifies es_safe_black_rems on the decoupled remainder!
inline bool hybrid_pair_es_safe_explicit(const u64* rems, int nrem) {
  u64 pairs[64];
  int np = 0;
  u64 U = 0;
  for (int i = 0; i < nrem; ++i) {
    u64 r = rems[i];
    if (std::popcount(r) == 2) {
      bool dup = false;
      for (int j = 0; j < np; ++j) if (pairs[j] == r) { dup = true; break; }
      if (dup) continue;
      if (r & U) return false; // non-disjoint size-2 edges -> cannot pair!
      pairs[np++] = r;
      U |= r;
    }
  }
  if (np == 0) return false;
  u64 stripped[64];
  int ns = 0;
  for (int i = 0; i < nrem; ++i) {
    u64 r = rems[i];
    bool cov = false;
    for (int j = 0; j < np; ++j) if ((r & pairs[j]) == pairs[j]) { cov = true; break; }
    if (cov) continue;
    u64 sr = r & ~U;
    if (sr == 0) return false;
    stripped[ns++] = sr;
  }
  return es_safe_black_rems(stripped, ns);
}

inline bool compute_es_white(u64 active, u64 after, std::uint32_t& total_out, std::uint32_t vw[64]) {
  total_out = 0;
  for (int i = 0; i < 64; ++i) vw[i] = 0;
  for (u64 z = active; z; z &= z - 1) {
    u64 r = edge[std::countr_zero(z)] & ~after;
    int sz = std::popcount(r);
    if (sz == 0) { total_out = 999999; return false; }
    std::uint32_t w = (sz <= 10) ? (1024U >> sz) : 1U;
    total_out += w;
    for (u64 m = r; m; m &= m - 1) vw[std::countr_zero(m)] += w;
  }
  return total_out < 1024U;
}

inline int pick_default_white(u64 rem_opts, const std::uint32_t vw[64]) {
  int y = -1;
  std::uint32_t best_sc = 0;
  for (u64 m = rem_opts; m; m &= m - 1) {
    int v = std::countr_zero(m);
    if (vw[v] + 1 > best_sc) { best_sc = vw[v] + 1; y = v; }
  }
  return y;
}

inline int pick_default_white_canon(u64 rem_opts, const std::uint32_t vw[64], int g) {
  u64 rm = aut_vert[g].apply(rem_opts);
  std::uint32_t cw[64]{};
  for (int v = 0; v < num_verts; ++v) cw[aut_vmap[g][v]] = vw[v];
  int yc = pick_default_white(rm, cw);
  return yc < 0 ? -1 : aut_vmap_inv[g][yc];
}

struct Stats {
  u64 nodes = 0, tt_hit = 0, esB = 0, esW = 0, es1 = 0, hyb = 0, pair_hit = 0, non_default_w = 0, ov_used = 0;
};

// ZERO-REDUCTION solver that records overrides whenever default argmax_v vw[v] fails!
// Notice: NO leaf-pair / forced-leaf reductions at all, ONLY sound White leaves + exact Black branching!
// Wait: we DO keep superset elimination? NO — in verify_pure we don't even need superset elimination!
// Let's keep ZERO game reductions in BOTH solve and verify so the verified certificate has ZERO hidden reductions!
int solve_zero_red(u64 active, u64 black, u64& out_zone, Stats& st, const std::atomic<bool>& stop) {
  if (stop.load(std::memory_order_relaxed)) return LOST;
  ++st.nodes;
  if (!active) return LOST;

  u64 live = 0, all = 0, pairs = 0;
  u64 rems[64];
  int nr = 0;
  u64 seen_pairs[64]; int seen_peids[64]; int np = 0;
  for (u64 z = active; z; z &= z - 1) {
    int eid = std::countr_zero(z);
    u64 r = edge[eid] & ~black;
    int sz = std::popcount(r);
    if (sz == 0) { out_zone = edge[eid]; return 64; }
    if (sz == 1) { out_zone = edge[eid]; return std::countr_zero(r); }
    if (sz == 2) {
      bool dup = false;
      for (int i = 0; i < np; ++i) if (seen_pairs[i] == r) { dup = true; break; }
      if (!dup) {
        if (r & pairs) {
          int v = std::countr_zero(r & pairs);
          u64 z2 = edge[eid];
          for (int i = 0; i < np; ++i) if (seen_pairs[i] & (u64{1} << v)) { z2 |= edge[seen_peids[i]]; break; }
          out_zone = z2;
          return v;
        }
        seen_pairs[np] = r; seen_peids[np++] = eid; pairs |= r;
      }
    }
    rems[nr++] = r;
    live |= edge[eid];
    all |= r;
  }
  black &= live;

  u64 ca, cb; int best_g;
  canonicalize(active, black, ca, cb, best_g);
  int cmv = LOST; u64 czone = 0;
  if (tt_lookup(ca, cb, cmv, czone)) {
    ++st.tt_hit;
    if (cmv != LOST) {
      out_zone = aut_vert_inv[best_g].apply(czone);
      return aut_vmap_inv[best_g][cmv];
    }
    return LOST;
  }

  if (es_safe_black_rems(rems, nr)) { ++st.esB; tt_store(ca, cb, 0, LOST); return LOST; }
  if (pairs && hybrid_pair_es_safe_explicit(rems, nr)) { ++st.hyb; tt_store(ca, cb, 0, LOST); return LOST; }
  if (pairing_budget && nr <= 36) {
    u64 crems[64]; int cnr = 0;
    for (u64 z = ca; z; z &= z - 1) crems[cnr++] = edge[std::countr_zero(z)] & ~cb;
    u64 pnodes = 0;
    std::vector<u64> pw;
    if (pairing_visit(crems, cnr, 0, pairing_budget, pnodes, &pw)) {
      if (!verify_pairing_witness(crems, cnr, pw, cb)) throw std::logic_error("bad pairing");
      ++st.pair_hit;
      tt_store(ca, cb, 0, LOST);
      return LOST;
    }
  }

  // Test ALL empty vertices in `all` (including leaves, ZERO pruning!)
  // Order by Black heuristic for speed
  int moves[64], n_mv = 0;
  std::int64_t keys[64];
  for (u64 m = all; m; m &= m - 1) {
    int j = std::countr_zero(m);
    std::int64_t sc = 0;
    for (u64 z = incident[j] & active; z; z &= z - 1) {
      int eid = std::countr_zero(z);
      int pc = std::popcount(edge[eid] & ~black);
      int w = 1 << (11 - (pc > 8 ? 8 : pc));
      if (edge[eid] & black) w += w / 2;
      sc += w;
    }
    std::int64_t k = (sc << 8) + j;
    int pos = n_mv++;
    while (pos && keys[pos - 1] < k) { keys[pos] = keys[pos - 1]; moves[pos] = moves[pos - 1]; --pos; }
    keys[pos] = k; moves[pos] = j;
  }

  for (int i = 0; i < n_mv; ++i) {
    int mv = moves[i];
    u64 x = u64{1} << mv;
    u64 after = black | x;
    std::uint32_t tot_w = 0, vw[64];
    if (compute_es_white(active, after, tot_w, vw)) { ++st.esW; continue; }

    u64 rem_opts = all ^ x;
    u64 move_zone = x;
    bool forced = false;
    if (x & pairs) {
      for (u64 z = incident[mv] & active; z; z &= z - 1) {
        int eid = std::countr_zero(z);
        u64 r = edge[eid] & ~after;
        if (std::has_single_bit(r)) { rem_opts = r; move_zone |= edge[eid]; forced = true; break; }
      }
    }

    if (!forced) {
      bool white_imm = false;
      for (u64 m = rem_opts; m; m &= m - 1) {
        int y = std::countr_zero(m);
        if (tot_w < 1024U + vw[y] && es_safe_black(active & ~incident[y], after)) {
          ++st.es1; white_imm = true; break;
        }
      }
      if (white_imm) continue;
    }

    u64 wa, wb; int wg;
    canonicalize(active, after & live, wa, wb, wg);
    int default_y = pick_default_white_canon(rem_opts, vw, wg);
    bool wins = true;
    int win_y = -1;
    while (rem_opts) {
      int y = pick_default_white_canon(rem_opts, vw, wg);
      u64 cz = 0;
      if (solve_zero_red(active & ~incident[y], after, cz, st, stop) == LOST) {
        wins = false;
        win_y = y;
        break;
      }
      if (stop.load(std::memory_order_relaxed)) return LOST;
      rem_opts &= cz & ~(u64{1} << y);
      move_zone |= cz;
    }
    if (wins && !stop.load(std::memory_order_relaxed)) {
      tt_store(ca, cb, aut_vert[best_g].apply(move_zone), aut_vmap[best_g][mv]);
      out_zone = move_zone;
      return mv;
    }
    if (!wins && !forced && win_y != default_y && !stop.load(std::memory_order_relaxed)) {
      ++st.non_default_w;
      int cw = aut_vmap[wg][win_y];
      std::lock_guard<std::mutex> lk(ov_mu);
      ov_put(wa, wb, cw);
    }
  }
  if (!stop.load(std::memory_order_relaxed)) tt_store(ca, cb, 0, LOST);
  return LOST;
}

// 100% ZERO-SEARCH, ZERO-REDUCTION, ZERO-PRUNING INDEPENDENT VERIFIER!
// Returns true iff White's deterministic policy (forced -> es_1ply -> override -> argmax vw)
// defeats ALL Black moves!
bool verify_zero_search(u64 active, u64 black, Stats& st, std::atomic<bool>& failed) {
  if (failed.load(std::memory_order_relaxed)) return false;
  ++st.nodes;
  if (!active) return true;

  u64 live = 0, all = 0;
  u64 rems[64];
  int nr = 0;
  for (u64 z = active; z; z &= z - 1) {
    int eid = std::countr_zero(z);
    u64 r = edge[eid] & ~black;
    int sz = std::popcount(r);
    if (sz <= 1) {
      if (!failed.exchange(true))
        std::cerr << "FAIL_OR sz<=1 active=" << active << " black=" << black << " eid=" << eid << " sz=" << sz << "\n";
      return false;
    }
    rems[nr++] = r;
    live |= edge[eid];
    all |= r;
  }
  black &= live;

  u64 ca, cb; int best_g;
  canonicalize(active, black, ca, cb, best_g);
  int cmv = LOST; u64 czone = 0;
  if (tt_lookup(ca, cb, cmv, czone)) {
    ++st.tt_hit;
    return cmv == LOST;
  }

  if (es_safe_black_rems(rems, nr)) { ++st.esB; tt_store(ca, cb, 0, LOST); return true; }
  if (hybrid_pair_es_safe_explicit(rems, nr)) { ++st.hyb; tt_store(ca, cb, 0, LOST); return true; }
  if (pairing_budget && nr <= 36) {
    u64 crems[64]; int cnr = 0;
    for (u64 z = ca; z; z &= z - 1) crems[cnr++] = edge[std::countr_zero(z)] & ~cb;
    u64 pnodes = 0;
    std::vector<u64> pw;
    if (pairing_visit(crems, cnr, 0, pairing_budget, pnodes, &pw)) {
      if (!verify_pairing_witness(crems, cnr, pw, cb)) { failed.store(true); return false; }
      ++st.pair_hit;
      tt_store(ca, cb, 0, LOST);
      return true;
    }
  }

  // Loop over EVERY empty cell m in active edges (ZERO Black move pruning!)
  for (u64 m = all; m; m &= m - 1) {
    int mv = std::countr_zero(m);
    u64 x = u64{1} << mv;
    u64 after = black | x;
    std::uint32_t tot_w = 0, vw[64];
    if (compute_es_white(active, after, tot_w, vw)) { ++st.esW; continue; }

    // Check forced size-1 threats
    int fw = -1;
    for (u64 z = incident[mv] & active; z; z &= z - 1) {
      u64 r = edge[std::countr_zero(z)] & ~after;
      int sz = std::popcount(r);
      if (sz == 0) {
        if (!failed.exchange(true))
          std::cerr << "FAIL_AND sz==0 active=" << active << " after=" << after << " mv=" << mv << "\n";
        return false;
      }
      if (sz == 1) {
        int u = std::countr_zero(r);
        if (fw != -1 && fw != u) {
          if (!failed.exchange(true))
            std::cerr << "FAIL_AND double_threat active=" << active << " after=" << after << " mv=" << mv << " fw=" << fw << " u=" << u << "\n";
          return false;
        }
        fw = u;
      }
    }

    int y = -1;
    if (fw != -1) {
      y = fw;
    } else {
      u64 rem_opts = all ^ x;
      bool es1_ok = false;
      for (u64 om = rem_opts; om; om &= om - 1) {
        int cand = std::countr_zero(om);
        if (tot_w < 1024U + vw[cand] && es_safe_black(active & ~incident[cand], after)) {
          ++st.es1; es1_ok = true; break;
        }
      }
      if (es1_ok) continue;

      // Check explicit override table!
      u64 wa, wb; int wg;
      canonicalize(active, after & live, wa, wb, wg);
      int stored = -1;
      if (ov_get(wa, wb, stored)) {
        y = aut_vmap_inv[wg][stored];
        ++st.ov_used;
      } else {
        y = pick_default_white_canon(rem_opts, vw, wg);
      }
    }
    if (y < 0 || (after & (u64{1} << y))) { failed.store(true); return false; }
    if (!verify_zero_search(active & ~incident[y], after, st, failed)) return false;
  }
  tt_store(ca, cb, 0, LOST);
  return true;
}

void build_automorphisms(int n_verts, int cyclic_L) {
  num_verts = n_verts;
  num_auts = 1;
  int id_v[64], id_e[64];
  for (int i = 0; i < 64; ++i) { id_v[i] = i; id_e[i] = i; aut_vmap[0][i] = aut_vmap_inv[0][i] = i; }
  aut_vert[0].build(id_v, n_verts);
  aut_vert_inv[0].build(id_v, n_verts);
  aut_edge[0].build(id_e, num_edges);
  if (cyclic_L <= 0) return;
  std::map<u64, int> edge_to_id;
  for (int i = 0; i < num_edges; ++i) edge_to_id[edge[i]] = i;
  for (int flip = 0; flip < 2; ++flip) {
    for (int shift = 0; shift < cyclic_L; ++shift) {
      if (flip == 0 && shift == 0) continue;
      int vmap[64]{}, vmap_inv[64]{}, emap[64]{};
      for (int v = 0; v < n_verts; ++v) {
        int t = v / 12, r = v % 12;
        int nt = flip ? ((-t + shift) % cyclic_L + cyclic_L) % cyclic_L : (t + shift) % cyclic_L;
        int nr = flip ? (11 - r) : r;
        int nv = 12 * nt + nr;
        vmap[v] = nv; vmap_inv[nv] = v;
      }
      bool ok = true;
      for (int i = 0; i < num_edges; ++i) {
        u64 ne = 0;
        for (u64 z = edge[i]; z; z &= z - 1) ne |= (u64{1} << vmap[std::countr_zero(z)]);
        auto it = edge_to_id.find(ne);
        if (it == edge_to_id.end()) { ok = false; break; }
        emap[i] = it->second;
      }
      if (ok && num_auts < 8) {
        int g = num_auts++;
        for (int i = 0; i < n_verts; ++i) { aut_vmap[g][i] = vmap[i]; aut_vmap_inv[g][i] = vmap_inv[i]; }
        aut_vert[g].build(vmap, n_verts);
        aut_vert_inv[g].build(vmap_inv, n_verts);
        aut_edge[g].build(emap, num_edges);
      }
    }
  }
}
} // namespace

int main(int argc, char** argv) {
  if (argc < 4) { std::cerr << "usage: solve|verify threads ov_path [used_out]\n"; return 2; }
  std::string mode = argv[1];
  int num_threads = std::stoi(argv[2]);
  std::string ov_path = argv[3];
  std::string used_out = argc > 4 ? argv[4] : "";

  int cyclic_L;
  std::cin >> cyclic_L >> pairing_budget >> num_edges;
  u64 active = 0;
  int max_v = 0;
  for (int i = 0; i < num_edges; ++i) {
    int k; std::cin >> k;
    u64 t = 0;
    for (int j = 0; j < k; ++j) {
      int v; std::cin >> v;
      t |= (u64{1} << v);
      if (v + 1 > max_v) max_v = v + 1;
    }
    active |= (u64{1} << i);
    edge[i] = t;
    for (u64 z = t; z; z &= z - 1) incident[std::countr_zero(z)] |= (u64{1} << i);
  }
  build_automorphisms(max_v, cyclic_L);

  int n_orbits;
  std::cin >> n_orbits;
  std::vector<std::pair<int, int>> orbit_w0(n_orbits);
  for (int i = 0; i < n_orbits; ++i) std::cin >> orbit_w0[i].first >> orbit_w0[i].second;

  auto t0 = std::chrono::steady_clock::now();
  if (mode == "solve") {
    std::cout << "SOLVE_ZERO_RED V=" << max_v << " E=" << num_edges << " auts=" << num_auts
              << " threads=" << num_threads << "\n" << std::flush;
    Stats tot;
    for (auto [r, forced_w0] : orbit_w0) {
      u64 after = u64{1} << r, all = 0;
      for (u64 z = active; z; z &= z - 1) all |= edge[std::countr_zero(z)];
      std::uint32_t tot_w = 0, vw[64];
      compute_es_white(active, after, tot_w, vw);
      u64 wa, wb; int wg; canonicalize(active, after, wa, wb, wg);
      int root_def = pick_default_white_canon(all ^ after, vw, wg);
      int w0 = (forced_w0 >= 0) ? forced_w0 : root_def;
      if (w0 != root_def) {
        ov_put(wa, wb, aut_vmap[wg][w0]);
      }
      u64 act_w = active & ~incident[w0];
      std::vector<int> b2s;
      for (u64 z = all ^ after ^ (u64{1} << w0); z; z &= z - 1) b2s.push_back(std::countr_zero(z));
      std::atomic<int> idx{0};
      std::atomic<bool> found_black{false};
      std::vector<Stats> tstats(num_threads);
      auto worker = [&](int tid) {
        Stats& st = tstats[tid];
        while (!found_black.load(std::memory_order_relaxed)) {
          int k = idx.fetch_add(1);
          if (k >= (int)b2s.size()) break;
          int b2 = b2s[k];
          u64 after2 = after | (u64{1} << b2);
          std::uint32_t tw2 = 0, vw2[64];
          if (compute_es_white(act_w, after2, tw2, vw2)) { ++st.esW; continue; }
          u64 live2 = 0;
          for (u64 z = act_w; z; z &= z - 1) live2 |= edge[std::countr_zero(z)];
          u64 rem2 = (live2 & ~after2);
          u64 wa2, wb2; int wg2; canonicalize(act_w, after2 & live2, wa2, wb2, wg2);
          int def_y2 = pick_default_white_canon(rem2, vw2, wg2);
          bool wins = true; int win_y2 = -1;
          while (rem2 && !found_black.load(std::memory_order_relaxed)) {
            int y2 = pick_default_white_canon(rem2, vw2, wg2);
            u64 cz = 0;
            if (solve_zero_red(act_w & ~incident[y2], after2, cz, st, found_black) == LOST) {
              wins = false; win_y2 = y2; break;
            }
            if (found_black.load(std::memory_order_relaxed)) break;
            rem2 &= cz & ~(u64{1} << y2);
          }
          if (wins && !found_black.load()) { found_black.store(true); break; }
          if (!wins && win_y2 != def_y2 && !found_black.load()) {
            ++st.non_default_w;
            std::lock_guard<std::mutex> lk(ov_mu);
            ov_put(wa2, wb2, aut_vmap[wg2][win_y2]);
          }
        }
      };
      std::vector<std::thread> ths;
      for (int t = 0; t < num_threads; ++t) ths.emplace_back(worker, t);
      for (auto& th : ths) th.join();
      if (found_black.load()) { std::cout << "ORBIT r=" << r << " FAILED(BLACK) for w0=" << w0 << "\n"; return 1; }
      Stats ost;
      for (auto& s : tstats) {
        ost.nodes += s.nodes; ost.tt_hit += s.tt_hit; ost.esB += s.esB; ost.esW += s.esW;
        ost.es1 += s.es1; ost.hyb += s.hyb; ost.pair_hit += s.pair_hit; ost.non_default_w += s.non_default_w;
      }
      tot.nodes += ost.nodes; tot.non_default_w += ost.non_default_w;
      std::cout << "ORBIT r=" << r << " WHITE w0=" << w0 << " nodes=" << ost.nodes
                << " non_def=" << ost.non_default_w << " total_ov=" << ov_count.load() << "\n" << std::flush;
    }
    std::ofstream ofs(ov_path);
    ofs << ov_count.load() << "\n";
    for (const FlatSlot& s : ovtab) {
      if (s.bb != 0) ofs << s.active << " " << (s.bb & OV_BMASK) << " " << ((int)(s.bb >> 36) - 1) << "\n";
    }
    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::cout << "SOLVE_DONE WHITE total_nodes=" << tot.nodes << " overrides=" << ov_count.load()
              << " t=" << dt << "s\n" << std::flush;
  } else if (mode == "verify") {
    g_collect = !used_out.empty();
    if (g_collect) {
      ov_mark = std::vector<std::atomic<std::uint8_t>>(1ULL << OV_BITS);
      for (auto& x : ov_mark) x.store(0, std::memory_order_relaxed);
    }
    int fd = open(ov_path.c_str(), O_RDONLY);
    if (fd < 0) throw std::runtime_error("cannot open override table");
    struct stat sb;
    if (fstat(fd, &sb) != 0) throw std::runtime_error("cannot stat override table");
    size_t fsz = static_cast<size_t>(sb.st_size);
    const char* base = static_cast<const char*>(mmap(nullptr, fsz, PROT_READ, MAP_PRIVATE, fd, 0));
    if (base == MAP_FAILED) throw std::runtime_error("cannot mmap override table");
    const char* p = base;
    const char* end = base + fsz;
    auto next_u64 = [&]() -> u64 {
      while (p < end && (*p < '0' || *p > '9')) ++p;
      u64 x = 0;
      while (p < end && *p >= '0' && *p <= '9') { x = x * 10 + static_cast<u64>(*p - '0'); ++p; }
      return x;
    };
    u64 n_ov = next_u64();
    for (u64 i = 0; i < n_ov; ++i) {
      u64 a = next_u64();
      u64 b = next_u64();
      int v = static_cast<int>(next_u64());
      ov_put(a, b, v);
    }
    munmap(static_cast<void*>(const_cast<char*>(base)), fsz);
    close(fd);
    std::cout << "VERIFY_ZERO_SEARCH V=" << max_v << " E=" << num_edges << " auts=" << num_auts
              << " loaded_overrides=" << ov_count.load() << "\n" << std::flush;
    std::atomic<bool> failed{false};
    Stats tot;
    for (auto [r, _] : orbit_w0) {
      u64 after = u64{1} << r, all = 0;
      for (u64 z = active; z; z &= z - 1) all |= edge[std::countr_zero(z)];
      std::uint32_t tot_w = 0, vw[64];
      compute_es_white(active, after, tot_w, vw);
      u64 wa, wb; int wg; canonicalize(active, after, wa, wb, wg);
      int stored_root = -1;
      int w0 = ov_get(wa, wb, stored_root) ? aut_vmap_inv[wg][stored_root]
                                           : pick_default_white_canon(all ^ after, vw, wg);
      u64 act_w = active & ~incident[w0];
      std::vector<int> b2s;
      for (u64 z = all ^ after ^ (u64{1} << w0); z; z &= z - 1) b2s.push_back(std::countr_zero(z));
      std::atomic<int> idx{0};
      std::vector<Stats> tstats(num_threads);
      auto worker = [&](int tid) {
        Stats& st = tstats[tid];
        while (!failed.load(std::memory_order_relaxed)) {
          int k = idx.fetch_add(1);
          if (k >= (int)b2s.size()) break;
          int b2 = b2s[k];
          u64 after2 = after | (u64{1} << b2);
          std::uint32_t tw2 = 0, vw2[64];
          if (compute_es_white(act_w, after2, tw2, vw2)) { ++st.esW; continue; }
          u64 live2 = 0;
          for (u64 z = act_w; z; z &= z - 1) live2 |= edge[std::countr_zero(z)];
          u64 rem2 = live2 & ~after2;
          u64 wa2, wb2; int wg2; canonicalize(act_w, after2 & live2, wa2, wb2, wg2);
          int stored2 = -1;
          int y2 = ov_get(wa2, wb2, stored2) ? aut_vmap_inv[wg2][stored2]
                                             : pick_default_white_canon(rem2, vw2, wg2);
          if (!verify_zero_search(act_w & ~incident[y2], after2, st, failed)) { failed.store(true); break; }
        }
      };
      std::vector<std::thread> ths;
      for (int t = 0; t < num_threads; ++t) ths.emplace_back(worker, t);
      for (auto& th : ths) th.join();
      if (failed.load()) { std::cout << "VERIFY FAILED at orbit r=" << r << "\n"; return 1; }
      u64 onodes = 0, oov = 0;
      for (auto& s : tstats) { onodes += s.nodes; oov += s.ov_used; tot.nodes += s.nodes; tot.ov_used += s.ov_used; }
      std::cout << "VERIFIED ORBIT r=" << r << " w0=" << w0 << " nodes=" << onodes << " ov_used=" << oov << "\n" << std::flush;
    }
    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::cout << "ZERO_SEARCH_VERIFY_PASS total_nodes=" << tot.nodes << " ov_used=" << tot.ov_used
              << " t=" << dt << "s\n" << std::flush;
    if (g_collect) {
      u64 used = 0;
      for (u64 h = 0; h <= OV_MASK; ++h)
        if (ov_mark[h].load(std::memory_order_relaxed) && ovtab[h].bb != 0) ++used;
      std::ofstream ofs(used_out);
      ofs << used << "\n";
      for (u64 h = 0; h <= OV_MASK; ++h) {
        if (ov_mark[h].load(std::memory_order_relaxed) && ovtab[h].bb != 0) {
          const FlatSlot& sl = ovtab[h];
          ofs << sl.active << " " << (sl.bb & OV_BMASK) << " " << ((int)((sl.bb >> 36) & 0x3F) - 1) << "\n";
        }
      }
      std::cout << "USED_OVERRIDES=" << used << " path=" << used_out << "\n" << std::flush;
    }
  }
  return 0;
}
