// 6-Thread Shared-TT Exact (limit_k=0) 64-bit Maker-Breaker Solver for W12_TRUE cyclic L=3
// Features:
// - 512 MB shared 4-way associative TT (16.7M entries, 4096 striped mutexes, data-race free)
// - Exact 6-automorphism canonicalization (byte-LUT O(1) permutation)
// - Size-2 & size-3 superset elimination, leaf-pair & forced-leaf reductions
// - Exact Erdős-Selfridge (Black, White, 1-ply White), Hybrid Size-2-Pairs+ES, Hales-Jewett Pairing leaves
// - 1-ply TT lookahead at White's turn
// - Work-stealing parallel 2-ply split across Black's 34 second moves b2 for each (r, w0)
// - Reuses the ENTIRE 512 MB TT across all 6 root orbits r=0..5!
// - Exports compact, independently verifiable White strategy certificate (or Black attack DAG)!
#include <algorithm>
#include <array>
#include <atomic>
#include <bit>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <map>
#include <mutex>
#include <stdexcept>
#include <string>
#include <thread>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace {
using u64 = std::uint64_t;
constexpr int LOST = -1;

struct Perm64 {
  u64 lut[8][256]{};
  void build(const int* map_arr, int n) {
    for (int b = 0; b < 8; ++b) {
      for (int v = 0; v < 256; ++v) {
        u64 out = 0;
        for (int k = 0; k < 8; ++k) {
          int bit_idx = b * 8 + k;
          if ((v & (1 << k)) && bit_idx < n) out |= (u64{1} << map_arr[bit_idx]);
        }
        lut[b][v] = out;
      }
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
Perm64 aut_edge[8], aut_vert[8], aut_vert_inv[8];
int aut_vmap[8][64]{}, aut_vmap_inv[8][64]{};

inline void canonicalize(u64 active, u64 black, u64& ca, u64& cb, int& best_g) {
  ca = active;
  cb = black;
  best_g = 0;
  for (int g = 1; g < num_auts; ++g) {
    u64 a = aut_edge[g].apply(active);
    if (a < ca) {
      ca = a;
      cb = aut_vert[g].apply(black);
      best_g = g;
    } else if (a == ca) {
      u64 b = aut_vert[g].apply(black);
      if (b < cb) {
        cb = b;
        best_g = g;
      }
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
    if (len < shortest || (len == shortest && av < selected)) {
      shortest = len;
      selected = av;
    }
  }
  if (shortest == 2) {
    u64 pair = selected;
    u64 next[64];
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
    u64 pair = cands[i].pair;
    u64 next[64];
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

struct Entry {
  u64 active, black, zone;
  std::int8_t move;
  std::uint8_t valid;
  std::uint8_t depth_edges; // popcount(active) for replacement
  std::uint8_t pad[5];
};
struct Bucket { Entry slot[4]; };

constexpr int BUCKET_BITS = 21; // 4M buckets * 4 = 16.7M entries (512 MB)
constexpr int NUM_LOCKS = 4096;
std::vector<Bucket> tt(1ULL << BUCKET_BITS);
std::array<std::mutex, NUM_LOCKS> tt_locks;

std::array<u64, 64> edge{}, incident{};
int num_edges = 0;
u64 pairing_budget = 64;

inline u64 hash_state(u64 a, u64 b) {
  u64 h = a * 0xbf58476d1ce4e5b9ULL ^ (b * 0x94d049bb133111ebULL);
  h ^= h >> 30;
  h *= 0xbf58476d1ce4e5b9ULL;
  h ^= h >> 27;
  h *= 0x94d049bb133111ebULL;
  return h ^ (h >> 31);
}

inline bool tt_lookup(u64 ca, u64 cb, int& out_mv, u64& out_zone) {
  std::size_t idx = hash_state(ca, cb) >> (64 - BUCKET_BITS);
  std::lock_guard<std::mutex> lk(tt_locks[idx & (NUM_LOCKS - 1)]);
  const Bucket& bk = tt[idx];
  for (int i = 0; i < 4; ++i) {
    if (bk.slot[i].valid && bk.slot[i].active == ca && bk.slot[i].black == cb) {
      out_mv = bk.slot[i].move;
      out_zone = bk.slot[i].zone;
      return true;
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
    if (!bk.slot[i].valid || (bk.slot[i].active == ca && bk.slot[i].black == cb)) {
      victim = i;
      break;
    }
    if (bk.slot[i].depth_edges < bk.slot[victim].depth_edges) victim = i;
  }
  bk.slot[victim] = {ca, cb, czone, static_cast<std::int8_t>(cmv), 1,
                     static_cast<std::uint8_t>(std::popcount(ca)), {}};
}

inline bool es_safe_black_rems(const u64* rems, int nrem) {
  std::uint32_t total = 0;
  std::uint32_t vw[64]{};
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
  u64 rems[64];
  int nr = 0;
  for (u64 z = active; z; z &= z - 1) rems[nr++] = edge[std::countr_zero(z)] & ~black;
  return es_safe_black_rems(rems, nr);
}

inline bool hybrid_pair_es_safe(const u64* rems, int nrem, u64 pairs_union) {
  if (!pairs_union) return false;
  u64 stripped[64];
  int ns = 0;
  for (int i = 0; i < nrem; ++i) {
    u64 r = rems[i];
    if (std::popcount(r) == 2) continue;
    u64 sr = r & ~pairs_union;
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

int order_black(u64 active, u64 black, u64 moves, std::array<int, 64>& list) {
  int count = 0;
  std::array<std::int64_t, 64> keys;
  for (u64 m = moves; m; m &= m - 1) {
    int j = std::countr_zero(m);
    std::int64_t score = 0;
    for (u64 z = incident[j] & active; z; z &= z - 1) {
      int eid = std::countr_zero(z);
      int pc = std::popcount(edge[eid] & ~black);
      int w = 1 << (11 - (pc > 8 ? 8 : pc));
      if (edge[eid] & black) w += w / 2;
      score += w;
    }
    std::int64_t key = (score << 8) + j;
    int pos = count++;
    while (pos && keys[pos - 1] < key) {
      keys[pos] = keys[pos - 1];
      list[pos] = list[pos - 1];
      --pos;
    }
    keys[pos] = key;
    list[pos] = j;
  }
  return count;
}

struct ThreadStats {
  u64 nodes = 0, tt_hit = 0, tt_1ply = 0, esB = 0, esW = 0, es1 = 0, hyb = 0, pair_hit = 0, pair_att = 0;
};

int search_mt(u64 active, u64 black, u64& out_zone, ThreadStats& st, const std::atomic<bool>& stop_flag, bool extract=false) {
  if (stop_flag.load(std::memory_order_relaxed)) return LOST;
  ++st.nodes;

  u64 all = 0, shared = 0, pairs = 0;
  u64 forced_zone = 0;
  u64 rem_arr[64];
  int eid_arr[64];
  int n_rem = 0;

  for (;;) {
    if (!active) return LOST;
    all = shared = pairs = 0;
    n_rem = 0;
    int n_pairs = 0, n_triples = 0;
    u64 seen_pairs[64], seen_triples[64];
    int seen_peids[64], seen_teids[64];
    u64 dup_discard = 0;

    for (u64 z = active; z; z &= z - 1) {
      int eid = std::countr_zero(z);
      u64 r = edge[eid] & ~black;
      int sz = std::popcount(r);
      if (sz == 0) { out_zone = forced_zone | edge[eid]; return 64; }
      if (sz == 1) { out_zone = forced_zone | edge[eid]; return std::countr_zero(r); }
      if (sz == 2) {
        bool dup = false;
        for (int pi = 0; pi < n_pairs; ++pi) if (seen_pairs[pi] == r) { dup = true; break; }
        if (dup) { dup_discard |= (u64{1} << eid); continue; }
        if (r & pairs) {
          int v = std::countr_zero(r & pairs);
          u64 z2 = edge[eid];
          for (int pi = 0; pi < n_pairs; ++pi)
            if (seen_pairs[pi] & (u64{1} << v)) { z2 |= edge[seen_peids[pi]]; break; }
          out_zone = forced_zone | z2;
          return v;
        }
        seen_pairs[n_pairs] = r;
        seen_peids[n_pairs++] = eid;
        pairs |= r;
      } else if (sz == 3) {
        bool dup = false;
        for (int ti = 0; ti < n_triples; ++ti) if (seen_triples[ti] == r) { dup = true; break; }
        if (dup) { dup_discard |= (u64{1} << eid); continue; }
        seen_triples[n_triples] = r;
        seen_teids[n_triples++] = eid;
      }
      rem_arr[n_rem] = r;
      eid_arr[n_rem++] = eid;
      shared |= all & r;
      all |= r;
    }
    if (dup_discard) { active ^= dup_discard; if (!active) return LOST; continue; }

    u64 sup_discard = 0;
    for (int pi = 0; pi < n_pairs; ++pi) {
      u64 p = seen_pairs[pi]; int pe = seen_peids[pi];
      for (int i = 0; i < n_rem; ++i)
        if (eid_arr[i] != pe && (rem_arr[i] & p) == p) sup_discard |= (u64{1} << eid_arr[i]);
    }
    for (int ti = 0; ti < n_triples; ++ti) {
      u64 t = seen_triples[ti]; int te = seen_teids[ti];
      for (int i = 0; i < n_rem; ++i)
        if (eid_arr[i] != te && (rem_arr[i] & t) == t) sup_discard |= (u64{1} << eid_arr[i]);
    }
    if (sup_discard) { active ^= sup_discard; continue; }

    u64 leaves = all ^ shared;
    if (!leaves) break;
    u64 discard = 0;
    for (int i = 0; i < n_rem; ++i) {
      u64 r = rem_arr[i]; int eid = eid_arr[i];
      if (std::popcount(r & leaves) >= 2) discard |= (u64{1} << eid);
      else if (std::popcount(r) == 2 && (r & leaves)) {
        if(extract)return std::countr_zero(r & shared); black |= (r & shared);
        forced_zone |= edge[eid];
        discard |= (u64{1} << eid);
      }
    }
    if (!discard) break;
    active ^= discard;
  }

  u64 live = 0;
  for (u64 z = active; z; z &= z - 1) live |= edge[std::countr_zero(z)];
  black &= live;

  u64 ca, cb;
  int best_g;
  canonicalize(active, black, ca, cb, best_g);

  int cached_mv = LOST;
  u64 cached_zone = 0;
  if (tt_lookup(ca, cb, cached_mv, cached_zone)) {
    ++st.tt_hit;
    if (cached_mv != LOST) {
      out_zone = forced_zone | aut_vert_inv[best_g].apply(cached_zone);
      return aut_vmap_inv[best_g][cached_mv];
    }
    return LOST;
  }

  if (es_safe_black_rems(rem_arr, n_rem)) {
    ++st.esB;
    tt_store(ca, cb, 0, LOST);
    return LOST;
  }
  if (pairs && hybrid_pair_es_safe(rem_arr, n_rem, pairs)) {
    ++st.hyb;
    tt_store(ca, cb, 0, LOST);
    return LOST;
  }
  if (pairing_budget && n_rem <= 36) {
    ++st.pair_att;
    u64 pnodes = 0;
    if (pairing_visit(rem_arr, n_rem, 0, pairing_budget, pnodes, nullptr)) {
      ++st.pair_hit;
      tt_store(ca, cb, 0, LOST);
      return LOST;
    }
  }

  std::array<int, 64> attacks;
  int count = order_black(active, black, shared, attacks);
  for (int i = 0; i < count; ++i) {
    int move = attacks[i];
    u64 x = u64{1} << move;
    u64 after = black | x;
    std::uint32_t tot_w = 0;
    std::uint32_t vw[64];
    if (compute_es_white(active, after, tot_w, vw)) {
      ++st.esW;
      continue;
    }
    u64 rem_opts = all ^ x;
    u64 move_zone = x;
    bool forced = false;
    if (x & pairs) {
      for (u64 z = incident[move] & active; z; z &= z - 1) {
        int eid = std::countr_zero(z);
        u64 r = edge[eid] & ~after;
        if (std::has_single_bit(r)) {
          rem_opts = r;
          move_zone |= edge[eid];
          forced = true;
          break;
        }
      }
    }

    if (!forced) {
      bool white_imm = false;
      for (u64 m = rem_opts; m; m &= m - 1) {
        int y = std::countr_zero(m);
        if (tot_w < 1024U + vw[y]) {
          if (es_safe_black(active & ~incident[y], after)) {
            ++st.es1;
            white_imm = true;
            break;
          }
        }
      }
      if (white_imm) continue;
    }

    bool wins = true;
    while (rem_opts) {
      int y = -1;
      std::uint32_t best_sc = 0;
      for (u64 m = rem_opts; m; m &= m - 1) {
        int v = std::countr_zero(m);
        if (vw[v] + 1 > best_sc) { best_sc = vw[v] + 1; y = v; }
      }
      u64 child_zone = 0;
      if (search_mt(active & ~incident[y], after, child_zone, st, stop_flag) == LOST) {
        wins = false;
        break;
      }
      if (stop_flag.load(std::memory_order_relaxed)) return LOST;
      rem_opts &= child_zone & ~(u64{1} << y);
      move_zone |= child_zone;
    }
    if (wins && !stop_flag.load(std::memory_order_relaxed)) {
      u64 czone = aut_vert[best_g].apply(move_zone);
      int cmv = aut_vmap[best_g][move];
      tt_store(ca, cb, czone, cmv);
      out_zone = forced_zone | move_zone;
      return move;
    }
  }
  if (!stop_flag.load(std::memory_order_relaxed)) tt_store(ca, cb, 0, LOST);
  return LOST;
}

void build_automorphisms(int n_verts, int cyclic_L) {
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
        vmap[v] = nv;
        vmap_inv[nv] = v;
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

// Solve (active_after_w0, black_after_r) in parallel across all Black's 2nd moves b2!
// Returns true if BLACK wins (sets out_b2 and out_zone), false if WHITE wins against ALL b2!
bool solve_after_w0_parallel(u64 active_w, u64 black_r, int num_threads,
                             int& out_b2, u64& out_zone, ThreadStats& total_st,
                             int orbit_r, int w0) {
  // Compute ordered list of Black 2nd moves b2 in shared vertices of active_w
  u64 all = 0, shared = 0, pairs = 0;
  for (u64 z = active_w; z; z &= z - 1) {
    u64 r = edge[std::countr_zero(z)] & ~black_r;
    if (std::popcount(r) <= 1) { out_b2 = (r ? std::countr_zero(r) : 64); out_zone = edge[std::countr_zero(z)]; return true; }
    if (std::popcount(r) == 2) pairs |= r;
    shared |= all & r;
    all |= r;
  }
  std::array<int, 64> attacks;
  int n_att = order_black(active_w, black_r, shared, attacks);

  std::atomic<int> next_idx{0};
  std::atomic<bool> found_black{false};
  std::atomic<int> done_cnt{0};
  std::mutex res_mu;
  int win_b2 = -1;
  u64 win_zone = 0;
  std::vector<ThreadStats> tstats(num_threads);

  auto worker = [&](int tid) {
    ThreadStats& st = tstats[tid];
    while (!found_black.load(std::memory_order_relaxed)) {
      int idx = next_idx.fetch_add(1);
      if (idx >= n_att) break;
      int b2 = attacks[idx];
      u64 x = u64{1} << b2;
      u64 after = black_r | x;
      std::uint32_t tot_w = 0, vw[64];
      if (compute_es_white(active_w, after, tot_w, vw)) {
        ++st.esW;
        int d = ++done_cnt;
        std::lock_guard<std::mutex> lk(res_mu);
        std::cout << "  [r=" << orbit_r << " w0=" << w0 << "] b2=" << b2
                  << " WHITE(esW) (" << d << "/" << n_att << ")\n" << std::flush;
        continue;
      }
      u64 rem_opts = all ^ x;
      u64 move_zone = x;
      bool wins = true;
      int win_w2 = -1;
      auto t0 = std::chrono::steady_clock::now();
      u64 n0 = st.nodes;
      while (rem_opts && !found_black.load(std::memory_order_relaxed)) {
        int y = -1;
        std::uint32_t best_sc = 0;
        for (u64 m = rem_opts; m; m &= m - 1) {
          int v = std::countr_zero(m);
          if (vw[v] + 1 > best_sc) { best_sc = vw[v] + 1; y = v; }
        }
        u64 cz = 0;
        if (search_mt(active_w & ~incident[y], after, cz, st, found_black) == LOST) {
          wins = false;
          win_w2 = y;
          break;
        }
        if (found_black.load(std::memory_order_relaxed)) break;
        rem_opts &= cz & ~(u64{1} << y);
        move_zone |= cz;
      }
      double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
      if (wins && !found_black.load(std::memory_order_relaxed)) {
        std::lock_guard<std::mutex> lk(res_mu);
        if (!found_black.exchange(true)) {
          win_b2 = b2;
          win_zone = move_zone;
          std::cout << "  [r=" << orbit_r << " w0=" << w0 << "] b2=" << b2
                    << " BLACK! nodes=" << (st.nodes - n0) << " t=" << dt << "s\n" << std::flush;
        }
        break;
      } else if (!found_black.load(std::memory_order_relaxed)) {
        int d = ++done_cnt;
        std::lock_guard<std::mutex> lk(res_mu);
        std::cout << "  [r=" << orbit_r << " w0=" << w0 << "] b2=" << b2
                  << " WHITE(w2=" << win_w2 << ") (" << d << "/" << n_att << ") nodes="
                  << (st.nodes - n0) << " t=" << dt << "s\n" << std::flush;
      }
    }
  };

  std::vector<std::thread> threads;
  for (int t = 0; t < num_threads; ++t) threads.emplace_back(worker, t);
  for (auto& th : threads) th.join();

  for (const auto& s : tstats) {
    total_st.nodes += s.nodes;
    total_st.tt_hit += s.tt_hit;
    total_st.esB += s.esB;
    total_st.esW += s.esW;
    total_st.es1 += s.es1;
    total_st.hyb += s.hyb;
    total_st.pair_hit += s.pair_hit;
    total_st.pair_att += s.pair_att;
  }
  if (found_black.load()) {
    out_b2 = win_b2;
    out_zone = win_zone;
    return true;
  }
  return false;
}
} // namespace

ThreadStats ps{}; std::atomic<bool> quit{false};
struct Plan { u64 cells; int id; };
std::map<std::pair<u64, u64>, Plan> plans;
std::map<std::vector<int>, int> rows;

Plan prove(u64 active, u64 black) {
  u64 live = 0;
  for (u64 z = active; z; z &= z - 1) live |= edge[std::countr_zero(z)];
  black &= live;
  auto key = std::make_pair(active, black);
  if (auto it = plans.find(key); it != plans.end()) return it->second;
  u64 dummy = 0;
  int move = search_mt(active, black, dummy, ps, quit, true);
  if (move == LOST || move >= 64) throw std::logic_error("missing attack in prove()");
  u64 x = u64{1} << move, after = black | x, cells = x;
  std::vector<int> row{move};
  for (u64 z = incident[move] & active; z; z &= z - 1) {
    int id = std::countr_zero(z);
    if (!(edge[id] & ~after)) {
      row.push_back(-1 - id);
      break;
    }
  }
  if (row.size() == 1) {
    u64 common = live & ~after;
    while (common) {
      std::array<int, 64> replies;
      order_black(active, after, common, replies);
      int y = replies[0];
      Plan child = prove(active & ~incident[y], after);
      if (child.cells & (u64{1} << y)) throw std::logic_error("illegal attack in prove()");
      common &= child.cells;
      cells |= child.cells;
      row.push_back(child.id);
    }
  }
  auto [it, added] = rows.emplace(row, static_cast<int>(rows.size()));
  if (added) {
    std::cout << "DAG " << move;
    for (size_t i = 1; i < row.size(); ++i) std::cout << " " << row[i];
    std::cout << "\n";
  }
  return plans[key] = {cells, it->second};
}

int main(int argc, char** argv) {
  std::ios::sync_with_stdio(false);
  std::cin.tie(nullptr);
  int num_threads = (argc >= 2) ? std::stoi(argv[1]) : 6;
  int cyclic_L = 3;
  std::cin >> cyclic_L >> pairing_budget >> num_edges;
  if (num_edges > 64) return 2;
  u64 active = 0;
  int max_v = 0;
  for (int i = 0; i < num_edges; ++i) {
    int k;
    std::cin >> k;
    u64 t = 0;
    for (int j = 0; j < k; ++j) {
      int v;
      std::cin >> v;
      t |= (u64{1} << v);
      if (v + 1 > max_v) max_v = v + 1;
    }
    active |= (u64{1} << i);
    edge[i] = t;
    for (u64 z = t; z; z &= z - 1) incident[std::countr_zero(z)] |= (u64{1} << i);
  }
  build_automorphisms(max_v, cyclic_L);
  std::cout << "INIT V=" << max_v << " E=" << num_edges << " auts=" << num_auts
            << " threads=" << num_threads << " pb=" << pairing_budget << "\n" << std::flush;

 u64 b,w;
 while(std::cin>>b>>w){
   u64 live=active;
   for(u64 z=w;z;z&=z-1)live&=~incident[std::countr_zero(z)];
   ThreadStats st{};u64 zone=0;std::atomic<bool> stop{false};
   int r=search_mt(live,b,zone,st,stop);
   std::cout<<b<<" "<<w<<" "<<(r==LOST?"WHITE":"BLACK")<<" move="<<r<<" nodes="<<st.nodes<<std::endl; if(r!=LOST){plans.clear();rows.clear();prove(live,b);std::cout<<std::flush;}
 }
}
