// Exact 64-bit Maker-Breaker solver with:
// - Optional cyclic L=3 6-automorphism TT canonicalization (byte-LUT O(1) permutation)
// - General size-2 & size-3 superset elimination + leaf-pair & forced-leaf reductions
// - Exact Erdős-Selfridge potential leaves (Black's turn, White's turn, 1-ply White lookahead)
// - Exact Hybrid Size-2-Pairs + Erdős-Selfridge safe leaf (O(E)!)
// - Exact bounded Hales-Jewett disjoint pairing leaves
// - Monotone Proof-Zone Pruning (rem_opts &= child_zone)
// - Progress reporting per top-level child when verbose=1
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

// Automorphism group (up to 8 elements), stored as byte lookup tables for O(1) bit permutation!
struct Perm64 {
  u64 lut[8][256]{};
  void build(const int* map_arr, int n) {
    for (int b = 0; b < 8; ++b) {
      for (int v = 0; v < 256; ++v) {
        u64 out = 0;
        for (int k = 0; k < 8; ++k) {
          int bit_idx = b * 8 + k;
          if ((v & (1 << k)) && bit_idx < n) {
            out |= (u64{1} << map_arr[bit_idx]);
          }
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

int num_auts = 1; // 1 = identity only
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
  std::uint8_t pad;
  std::uint16_t gen;
};
struct Bucket { Entry slot[4]; };
constexpr int BUCKET_BITS = 20; // 4M entries (~128MB)
std::vector<Bucket> tt(1 << BUCKET_BITS);
std::uint16_t cur_gen = 1;

std::array<u64, 64> edge{}, incident{};
int num_edges = 0;
int limit_k = 0;
u64 node_limit = 0, nodes_visited = 0;
u64 pairing_budget = 64;
u64 stat_es_black = 0, stat_es_white = 0, stat_es_1ply = 0, stat_hybrid = 0;
u64 stat_pair_att = 0, stat_pair_hit = 0, stat_tt_hit = 0, stat_tt_1ply = 0;
bool aborted = false;

bool find_pairing(u64 active, u64 black, u64 budget, std::vector<u64>* out_pairs = nullptr) {
  if (!budget) return false;
  int ne = std::popcount(active);
  if (ne > 36) return false;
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

inline const Entry* tt_find_raw(u64 ca, u64 cb) {
  const Bucket& bk = tt[hash_state(ca, cb) >> (64 - BUCKET_BITS)];
  for (int i = 0; i < 4; ++i) {
    if (bk.slot[i].gen == cur_gen && bk.slot[i].active == ca && bk.slot[i].black == cb)
      return &bk.slot[i];
  }
  return nullptr;
}

inline void tt_store_raw(u64 ca, u64 cb, u64 czone, int cmv) {
  Bucket& bk = tt[hash_state(ca, cb) >> (64 - BUCKET_BITS)];
  int victim = 0;
  for (int i = 0; i < 4; ++i) {
    if (bk.slot[i].gen != cur_gen || (bk.slot[i].active == ca && bk.slot[i].black == cb)) {
      victim = i;
      break;
    }
    if (std::popcount(bk.slot[i].active) < std::popcount(bk.slot[victim].active))
      victim = i;
  }
  bk.slot[victim] = {ca, cb, czone, static_cast<std::int8_t>(cmv), 0, cur_gen};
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

// Hybrid Exact Safe Leaf: pair all disjoint size-2 remainders U = union(pairs),
// delete all edges containing a size-2 pair, strip U from remaining edges,
// and check Erdős-Selfridge on the decoupled remainder!
inline bool hybrid_pair_es_safe(const u64* rems, int nrem, u64 pairs_union) {
  if (!pairs_union) return false;
  u64 stripped[64];
  int ns = 0;
  for (int i = 0; i < nrem; ++i) {
    u64 r = rems[i];
    if (std::popcount(r) == 2) continue; // covered by itself in pairs_union (all disjoint!)
    u64 sr = r & ~pairs_union;
    if (sr == 0) return false; // cannot guarantee without knowing if r contains a full pair
    // Note: if r contains one of the pairs, superset elimination ALREADY removed r!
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

int search(u64 active, u64 black, u64& out_zone) {
  if (aborted) return LOST;
  if (node_limit && ++nodes_visited > node_limit) {
    aborted = true;
    return LOST;
  }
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
        for (int pi = 0; pi < n_pairs; ++pi)
          if (seen_pairs[pi] == r) { dup = true; break; }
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
        for (int ti = 0; ti < n_triples; ++ti)
          if (seen_triples[ti] == r) { dup = true; break; }
        if (dup) { dup_discard |= (u64{1} << eid); continue; }
        seen_triples[n_triples] = r;
        seen_teids[n_triples++] = eid;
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

    // Superset elimination against size-2 and size-3 remainders!
    u64 sup_discard = 0;
    for (int pi = 0; pi < n_pairs; ++pi) {
      u64 p = seen_pairs[pi];
      int pe = seen_peids[pi];
      for (int i = 0; i < n_rem; ++i)
        if (eid_arr[i] != pe && (rem_arr[i] & p) == p)
          sup_discard |= (u64{1} << eid_arr[i]);
    }
    for (int ti = 0; ti < n_triples; ++ti) {
      u64 t = seen_triples[ti];
      int te = seen_teids[ti];
      for (int i = 0; i < n_rem; ++i)
        if (eid_arr[i] != te && (rem_arr[i] & t) == t)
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

  u64 ca, cb;
  int best_g;
  canonicalize(active, black, ca, cb, best_g);

  if (const Entry* e = tt_find_raw(ca, cb)) {
    ++stat_tt_hit;
    if (e->move != LOST) {
      out_zone = forced_zone | aut_vert_inv[best_g].apply(e->zone);
      return aut_vmap_inv[best_g][e->move];
    }
    return LOST;
  }

  if (es_safe_black_rems(rem_arr, n_rem)) {
    ++stat_es_black;
    tt_store_raw(ca, cb, 0, LOST);
    return LOST;
  }
  if (pairs && hybrid_pair_es_safe(rem_arr, n_rem, pairs)) {
    ++stat_hybrid;
    tt_store_raw(ca, cb, 0, LOST);
    return LOST;
  }
  if (pairing_budget && find_pairing(active, black, pairing_budget)) {
    tt_store_raw(ca, cb, 0, LOST);
    return LOST;
  }

  std::array<int, 64> attacks;
  int count = order_black(active, black, shared, attacks);
  for (int i = 0; i < count && (!limit_k || i < limit_k); ++i) {
    int move = attacks[i];
    u64 x = u64{1} << move;
    u64 after = black | x;
    std::uint32_t tot_w = 0;
    std::uint32_t vw[64];
    if (compute_es_white(active, after, tot_w, vw)) {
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

    if (!forced) {
      bool white_imm = false;
      for (u64 m = rem_opts; m; m &= m - 1) {
        int y = std::countr_zero(m);
        if (tot_w < 1024U + vw[y]) {
          if (es_safe_black(active & ~incident[y], after)) {
            ++stat_es_1ply;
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
      if (search(active & ~incident[y], after, child_zone) == LOST) {
        wins = false;
        break;
      }
      if (aborted) return LOST;
      rem_opts &= child_zone & ~(u64{1} << y);
      move_zone |= child_zone;
    }
    if (wins && !aborted) {
      u64 czone = aut_vert[best_g].apply(move_zone);
      int cmv = aut_vmap[best_g][move];
      tt_store_raw(ca, cb, czone, cmv);
      out_zone = forced_zone | move_zone;
      return move;
    }
  }
  if (!aborted) tt_store_raw(ca, cb, 0, LOST);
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

  int g = 0;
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
        g = num_auts++;
        for (int i = 0; i < n_verts; ++i) { aut_vmap[g][i] = vmap[i]; aut_vmap_inv[g][i] = vmap_inv[i]; }
        aut_vert[g].build(vmap, n_verts);
        aut_vert_inv[g].build(vmap_inv, n_verts);
        aut_edge[g].build(emap, num_edges);
      }
    }
  }
}
} // namespace

int main() {
  std::ios::sync_with_stdio(false);
  std::cin.tie(nullptr);
  std::string label;
  int root_move, forced_white, cyclic_L;
  while (std::cin >> label >> root_move >> forced_white >> cyclic_L >> limit_k
                  >> node_limit >> pairing_budget >> num_edges) {
    if (num_edges > 64) return 2;
    ++cur_gen;
    nodes_visited = stat_es_black = stat_es_white = stat_es_1ply = stat_hybrid = 0;
    stat_pair_att = stat_pair_hit = stat_tt_hit = stat_tt_1ply = 0;
    aborted = false;
    edge.fill(0);
    incident.fill(0);
    u64 active = 0;
    int max_v = 0;
    for (int i = 0; i < num_edges; ++i) {
      int k;
      std::cin >> k;
      u64 t = 0;
      for (int j = 0; j < k; ++j) {
        int v;
        std::cin >> v;
        if (v < 0 || v >= 64) return 2;
        t |= (u64{1} << v);
        if (v + 1 > max_v) max_v = v + 1;
      }
      active |= (u64{1} << i);
      edge[i] = t;
      for (u64 z = t; z; z &= z - 1) incident[std::countr_zero(z)] |= (u64{1} << i);
    }
    build_automorphisms(max_v, cyclic_L);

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
    std::cout << " auts=" << num_auts << " tt=" << stat_tt_hit
              << " esB=" << stat_es_black << " esW=" << stat_es_white
              << " es1=" << stat_es_1ply << " hyb=" << stat_hybrid
              << " pair=" << stat_pair_hit << "/" << stat_pair_att << "\n" << std::flush;
  }
  return 0;
}
