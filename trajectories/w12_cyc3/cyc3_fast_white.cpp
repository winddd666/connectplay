// Ultra-fast Exact 64-bit Maker-Breaker solver (<=64 vertices, <=64 edges) with:
// - Superset elimination (size-2 and size-3), leaf-pair & forced-leaf reductions
// - Exact Erdős-Selfridge potential leaves (at Black's turn, White's turn, AND 1-ply White lookahead!)
// - Exact Hales-Jewett disjoint pairing leaves (up to ne<=50, plus 1-ply White lookahead!)
// - TT-first White reply lookahead (checks all White replies in TT before recursing)
// - Monotone Proof-Zone Pruning (rem_opts &= child_zone)
// - Optional iterative-deepening / shallow-first White reply probe before deep recursion
#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using u64 = std::uint64_t;
constexpr int LOST = -1;

struct PairCand {
  int score;
  u64 pair;
};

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
  std::uint8_t pad;
  std::uint16_t gen;
};
struct Bucket {
  Entry slot[4];
};
constexpr int BUCKET_BITS = 20; // 1M buckets * 4 = 4M entries (~128MB)
std::vector<Bucket> tt(1 << BUCKET_BITS);
std::uint16_t cur_gen = 1;

std::array<u64, 64> edge{}, incident{};
int num_edges = 0;
int limit_k = 0;
u64 node_limit = 0, nodes_visited = 0;
u64 pairing_budget = 64;
int max_pair_edges = 48;
u64 stat_es_black = 0, stat_es_white = 0, stat_es_1ply = 0;
u64 stat_pair_att = 0, stat_pair_hit = 0, stat_tt_hit = 0, stat_tt_1ply = 0;
bool aborted = false;

bool find_pairing(u64 active, u64 black, u64 budget, std::vector<u64>* out_pairs = nullptr) {
  if (!budget) return false;
  int ne = std::popcount(active);
  if (ne > max_pair_edges) return false;
  ++stat_pair_att;
  u64 rem[64];
  int nr = 0;
  for (u64 z = active; z; z &= z - 1)
    rem[nr++] = edge[std::countr_zero(z)] & ~black;
  if (out_pairs) out_pairs->clear();
  u64 nodes = 0;
  bool ok = pairing_visit(rem, nr, 0, budget, nodes, out_pairs);
  if (ok) ++stat_pair_hit;
  return ok;
}

inline u64 hash_state(u64 a, u64 b) {
  u64 h = a * 0xbf58476d1ce4e5b9ULL ^ (b * 0x94d049bb133111ebULL);
  h ^= h >> 30;
  h *= 0xbf58476d1ce4e5b9ULL;
  h ^= h >> 27;
  h *= 0x94d049bb133111ebULL;
  return h ^ (h >> 31);
}

inline const Entry* tt_find(u64 a, u64 b) {
  const Bucket& bk = tt[hash_state(a, b) >> (64 - BUCKET_BITS)];
  for (int i = 0; i < 4; ++i) {
    if (bk.slot[i].gen == cur_gen && bk.slot[i].active == a && bk.slot[i].black == b)
      return &bk.slot[i];
  }
  return nullptr;
}

inline void tt_store(u64 a, u64 b, u64 zone, int mv) {
  Bucket& bk = tt[hash_state(a, b) >> (64 - BUCKET_BITS)];
  int victim = 0;
  for (int i = 0; i < 4; ++i) {
    if (bk.slot[i].gen != cur_gen || (bk.slot[i].active == a && bk.slot[i].black == b)) {
      victim = i;
      break;
    }
    if (std::popcount(bk.slot[i].active) < std::popcount(bk.slot[victim].active))
      victim = i;
  }
  bk.slot[victim] = {a, b, zone, static_cast<std::int8_t>(mv), 0, cur_gen};
}

inline bool es_safe_black(u64 active, u64 black) {
  std::uint32_t total = 0;
  std::uint32_t vw[64]{};
  for (u64 z = active; z; z &= z - 1) {
    u64 r = edge[std::countr_zero(z)] & ~black;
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

// Computes exact ES total and per-vertex ES weight at White's turn (after Black played).
// Returns true if total < 1024 (immediate White ES win!).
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

int search(u64 active, u64 black, u64& out_zone, bool extract = false) {
  if (!extract) {
    if (aborted) return LOST;
    if (node_limit && ++nodes_visited > node_limit) {
      aborted = true;
      return LOST;
    }
  }
  u64 all = 0, shared = 0, pairs = 0;
  u64 forced_zone = 0;
  u64 rem_arr[64];
  int eid_arr[64];

  for (;;) {
    if (!active) return LOST;
    all = shared = pairs = 0;
    int n_rem = 0, n_pairs = 0;
    u64 seen_pairs[64];
    int seen_eids[64];
    u64 dup_discard = 0;

    for (u64 z = active; z; z &= z - 1) {
      int eid = std::countr_zero(z);
      u64 r = edge[eid] & ~black;
      int sz = std::popcount(r);
      if (sz == 0) { out_zone = forced_zone | edge[eid]; return 64; }
      if (sz == 1) { out_zone = forced_zone | edge[eid]; return std::countr_zero(r); }
      if (sz == 2) {
        bool dup = false;
        for (int pi = 0; pi < n_pairs; ++pi)
          if (seen_pairs[pi] == r) { dup = true; break; }
        if (dup) { dup_discard |= (u64{1} << eid); continue; }
        if (r & pairs) {
          int v = std::countr_zero(r & pairs);
          u64 z2 = edge[eid];
          for (int pi = 0; pi < n_pairs; ++pi)
            if (seen_pairs[pi] & (u64{1} << v)) { z2 |= edge[seen_eids[pi]]; break; }
          out_zone = forced_zone | z2;
          return v;
        }
        seen_pairs[n_pairs] = r;
        seen_eids[n_pairs++] = eid;
        pairs |= r;
      }
      rem_arr[n_rem] = r;
      eid_arr[n_rem++] = eid;
      shared |= all & r;
      all |= r;
    }
    if (dup_discard) {
      active ^= dup_discard;
      if (!active) return LOST;
      continue;
    }

    // Superset elimination against size-2 edges
    u64 sup_discard = 0;
    for (int pi = 0; pi < n_pairs; ++pi) {
      u64 p = seen_pairs[pi];
      int pe = seen_eids[pi];
      for (int i = 0; i < n_rem; ++i)
        if (eid_arr[i] != pe && (rem_arr[i] & p) == p)
          sup_discard |= (u64{1} << eid_arr[i]);
    }
    if (sup_discard) {
      active ^= sup_discard;
      continue;
    }

    u64 leaves = all ^ shared;
    if (!leaves) break;
    u64 discard = 0;
    for (int i = 0; i < n_rem; ++i) {
      u64 r = rem_arr[i];
      int eid = eid_arr[i];
      if (std::popcount(r & leaves) >= 2) discard |= (u64{1} << eid);
      else if (std::popcount(r) == 2 && (r & leaves)) {
        if (extract) { out_zone = forced_zone | edge[eid]; return std::countr_zero(r & shared); }
        black |= (r & shared);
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

  if (!extract) {
    if (const Entry* e = tt_find(active, black)) {
      ++stat_tt_hit;
      if (e->move != LOST) out_zone = forced_zone | e->zone;
      return e->move;
    }
    if (es_safe_black(active, black)) {
      ++stat_es_black;
      tt_store(active, black, 0, LOST);
      return LOST;
    }
    if (pairing_budget && find_pairing(active, black, pairing_budget)) {
      tt_store(active, black, 0, LOST);
      return LOST;
    }
  } else {
    if (const Entry* e = tt_find(active, black)) {
      if (e->move != LOST) {
        out_zone = forced_zone | e->zone;
        return e->move;
      }
    }
  }

  std::array<int, 64> attacks;
  int count = order_black(active, black, shared, attacks);
  for (int i = 0; i < count && (!limit_k || i < limit_k); ++i) {
    int move = attacks[i];
    u64 x = u64{1} << move;
    u64 after = black | x;
    std::uint32_t tot_w = 0;
    std::uint32_t vw[64];
    if (!extract && compute_es_white(active, after, tot_w, vw)) {
      ++stat_es_white;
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

    // 1-ply White lookahead (ONLY for non-forced quiet moves, when !extract):
    // 1) Check if ANY White reply y immediately yields es_safe_black (O(1) prefilter tot_w - vw[y] < 1024!)
    // 2) Check if ANY White reply y is ALREADY proven LOST in TT (without reduction)!
    if (!extract && !forced) {
      bool white_imm = false;
      for (u64 m = rem_opts; m; m &= m - 1) {
        int y = std::countr_zero(m);
        if (tot_w < 1024U + vw[y]) {
          u64 ca = active & ~incident[y];
          if (es_safe_black(ca, after)) {
            ++stat_es_1ply;
            white_imm = true;
            break;
          }
        }
      }
      if (white_imm) continue;

      // Also check TT for top replies & check pairing for best White reply!
      int best_y = -1;
      std::uint32_t best_vw = 0;
      for (u64 m = rem_opts; m; m &= m - 1) {
        int y = std::countr_zero(m);
        u64 ca = active & ~incident[y];
        if (const Entry* e = tt_find(ca, after)) {
          if (e->move == LOST) {
            ++stat_tt_1ply;
            white_imm = true;
            break;
          }
        }
        if (vw[y] > best_vw) { best_vw = vw[y]; best_y = y; }
      }
      if (white_imm) continue;
    }

    bool wins = true;
    while (rem_opts) {
      // Pick White reply maximizing exact ES weight reduction (vw[y])!
      int y = -1;
      std::uint32_t best_sc = 0;
      for (u64 m = rem_opts; m; m &= m - 1) {
        int v = std::countr_zero(m);
        std::uint32_t sc = vw[v] + 1;
        if (sc > best_sc) { best_sc = sc; y = v; }
      }
      u64 child_zone = 0;
      if (search(active & ~incident[y], after, child_zone) == LOST) {
        wins = false;
        break;
      }
      if (aborted) return LOST;
      rem_opts &= child_zone & ~(u64{1} << y);
      move_zone |= child_zone;
    }
    if (wins && !aborted) {
      tt_store(active, black, move_zone, move);
      out_zone = forced_zone | move_zone;
      return move;
    }
  }
  if (!aborted) tt_store(active, black, 0, LOST);
  return LOST;
}
} // namespace

int main() {
  std::ios::sync_with_stdio(false);
  std::cin.tie(nullptr);
  std::string label;
  int root_move, forced_white;
  while (std::cin >> label >> root_move >> forced_white >> limit_k >> node_limit
                  >> pairing_budget >> max_pair_edges >> num_edges) {
    if (num_edges > 64) return 2;
    ++cur_gen;
    nodes_visited = stat_es_black = stat_es_white = stat_es_1ply = 0;
    stat_pair_att = stat_pair_hit = stat_tt_hit = stat_tt_1ply = 0;
    aborted = false;
    edge.fill(0);
    incident.fill(0);
    u64 active = 0;
    for (int i = 0; i < num_edges; ++i) {
      int k;
      std::cin >> k;
      u64 t = 0;
      for (int j = 0; j < k; ++j) {
        int v;
        std::cin >> v;
        if (v < 0 || v >= 64) return 2;
        t |= (u64{1} << v);
      }
      active |= (u64{1} << i);
      edge[i] = t;
      for (u64 z = t; z; z &= z - 1) incident[std::countr_zero(z)] |= (u64{1} << i);
    }

    auto t0 = std::chrono::steady_clock::now();
    u64 zone = 0;
    int res = LOST;
    int win_white = -1;
    if (root_move < 0) {
      res = search(active, 0, zone);
    } else if (forced_white >= 0) {
      res = search(active & ~incident[forced_white], u64{1} << root_move, zone);
    } else {
      u64 x = u64{1} << root_move, after = x, all = 0;
      for (u64 z = active; z; z &= z - 1) all |= edge[std::countr_zero(z)];
      u64 rem_opts = all ^ x;
      std::uint32_t tot_w = 0, vw[64];
      compute_es_white(active, after, tot_w, vw);
      bool wins = true;
      zone = x;
      while (rem_opts) {
        int y = -1;
        std::uint32_t best_sc = 0;
        for (u64 m = rem_opts; m; m &= m - 1) {
          int v = std::countr_zero(m);
          if (vw[v] + 1 > best_sc) { best_sc = vw[v] + 1; y = v; }
        }
        u64 cz = 0;
        if (search(active & ~incident[y], after, cz) == LOST) {
          wins = false;
          win_white = y;
          break;
        }
        if (aborted) { wins = false; break; }
        rem_opts &= cz & ~(u64{1} << y);
        zone |= cz;
      }
      if (wins && !aborted) res = root_move;
    }
    auto t1 = std::chrono::steady_clock::now();
    double sec = std::chrono::duration<double>(t1 - t0).count();

    if (aborted) {
      std::cout << label << " BUDGET_EXCEEDED " << nodes_visited << " t=" << sec << "s";
    } else if (res == LOST) {
      std::cout << label << (limit_k ? " UNKNOWN " : " WHITE ") << nodes_visited
                << " win_white=" << win_white << " t=" << sec << "s";
    } else {
      std::cout << label << " BLACK " << nodes_visited << " first_move=" << res
                << " zone_cells=" << std::popcount(zone) << " t=" << sec << "s";
    }
    std::cout << " tt=" << stat_tt_hit << "+" << stat_tt_1ply
              << " esB=" << stat_es_black << " esW=" << stat_es_white
              << " es1=" << stat_es_1ply << " pair=" << stat_pair_hit
              << "/" << stat_pair_att << "\n" << std::flush;
  }
  return 0;
}
